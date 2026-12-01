"""Penerjemah teks antarmuka Indonesia, Inggris, dan Jepang.

Kode menulis teks dalam bahasa aslinya (sebagian Indonesia, sebagian Inggris). Penerjemah mengubah teks
ke bahasa pilihan pengguna tepat sebelum ditampilkan, sehingga tidak ada logika program yang perlu diubah.
Teks yang tidak dikenal dibiarkan apa adanya (tidak pernah menyebabkan error).
"""
import re

LANGUAGES = ("id", "en", "ja")
DEFAULT_LANG = "id"

_built = False
_to_en: dict = {}
_to_id: dict = {}
_to_ja: dict = {}
_pat_en: list = []      # [(regex, template_en)]
_pat_id: list = []      # [(regex, template_id)]
_pat_ja: list = []      # [(regex, template_ja)]
_memo: dict = {}
_MEMO_MAX = 6000

_NUM_PREFIX_RE = re.compile(r"^(\d+\.\s+)(.+)$", re.DOTALL)
_BRACKET_PREFIX_RE = re.compile(r"^(\[[A-Za-z0-9#+_]+\]\s+)(.+)$", re.DOTALL)
_DASH_SEP_RE = re.compile(r"^([A-Za-z0-9#+.\s]+?)\s-\s(.+)$", re.DOTALL)
_ARROW_SUFFIX_RE = re.compile(r"^(.+?)(\s+❯)$", re.DOTALL)
_PLACEHOLDER_RE = re.compile(r"\{(\d*)\}")


def _compile(template: str):
    parts = _PLACEHOLDER_RE.split(template)[::2]
    return re.compile("^" + "(.+?)".join(re.escape(p) for p in parts) + "$", re.DOTALL)


def _add(id_text: str, en_text: str) -> None:
    if not id_text or not en_text or id_text == en_text:
        return
    if "{}" in id_text or "{}" in en_text:
        if id_text.count("{}") != en_text.count("{}"):
            return                                           # pola tidak sepadan: abaikan
        _pat_en.append((id_text, en_text))                   # Indonesia -> Inggris
        _pat_id.append((en_text, id_text))                   # Inggris -> Indonesia
        return
    _to_en.setdefault(id_text, en_text)
    _to_id.setdefault(en_text, id_text)


def _add_ja(id_text: str, en_text: str, ja_text: str) -> None:
    if not id_text or not en_text or not ja_text:
        return
    source_count = id_text.count("{}")
    if source_count != en_text.count("{}"):
        raise ValueError("Jumlah placeholder Indonesia dan Inggris tidak cocok.")
    ja_placeholders = list(_PLACEHOLDER_RE.finditer(ja_text))
    if source_count != len(ja_placeholders):
        if source_count or ja_placeholders:
            raise ValueError("Jumlah placeholder terjemahan Jepang tidak cocok.")
    if source_count:
        order = [
            int(match.group(1)) if match.group(1) else index
            for index, match in enumerate(ja_placeholders)
        ]
        if sorted(order) != list(range(source_count)):
            raise ValueError("Indeks placeholder terjemahan Jepang tidak valid.")
        _pat_ja.extend(((id_text, ja_text), (en_text, ja_text)))
        def reverse_template(template):
            index = 0
            def replace(_):
                nonlocal index
                position = order.index(index)
                index += 1
                return "{" + str(position) + "}"
            return re.sub(r"\{\}", replace, template)
        _pat_id.append((ja_text, reverse_template(id_text)))
        _pat_en.append((ja_text, reverse_template(en_text)))
        return
    _to_ja.setdefault(id_text, ja_text)
    _to_ja.setdefault(en_text, ja_text)
    _to_id.setdefault(ja_text, id_text)
    _to_en.setdefault(ja_text, en_text)


def _build() -> None:
    global _built, _pat_en, _pat_id, _pat_ja
    if _built:
        return
    from content import i18n_content_en as C
    from content import i18n_content_ja as J
    from content.i18n_ui_pairs import UI_PAIRS, UI_PATTERNS
    from content.i18n_ui_ja import UI_JA_PAIRS, UI_JA_PATTERNS
    from content.languages import ABOUT, INFO, LANGS, RESOURCES, ROADMAP
    from content.lessons import LESSONS
    from content.quizzes import CONCEPT_QUIZZES, QUIZZES
    from content.reference import REFERENCE
    from services.modules import SEED_MODULES

    for a, b in UI_PAIRS + UI_PATTERNS:
        _add(a, b)
    for id_text, en_text, ja_text in UI_JA_PAIRS:
        _add_ja(id_text, en_text, ja_text)
    for id_text, en_text, ja_text in UI_JA_PATTERNS:
        _add_ja(id_text, en_text, ja_text)
    for k, lessons in LESSONS.items():
        for les, (title_en, body_en), (title_ja, body_ja) in zip(lessons, C.LESSONS_EN[k], J.LESSONS_JA[k]):
            _add(les["title"], title_en)
            _add_ja(les["title"], title_en, title_ja)
            for pa, pb, pc in zip(les["body"].split("\n\n"), body_en.split("\n\n"), body_ja.split("\n\n")):
                _add(pa.strip(), pb.strip())
                _add_ja(pa.strip(), pb.strip(), pc.strip())
    for k, qs in QUIZZES.items():
        for q, (q_en, opts_en, explain_en), (q_ja, opts_ja, explain_ja) in zip(qs, C.QUIZ_EN[k], J.QUIZ_JA[k]):
            _add(q["q"], q_en)
            _add_ja(q["q"], q_en, q_ja)
            _add(q["explain"], explain_en)
            _add_ja(q["explain"], explain_en, explain_ja)
            for index, (oa, oc) in enumerate(zip(q["options"], opts_ja)):
                ob = opts_en[index] if opts_en else oa
                _add(oa, ob)
                _add_ja(oa, ob, oc)
    for k, qs in CONCEPT_QUIZZES.items():
        for q, (q_en, opts_en, explain_en), (q_ja, opts_ja, explain_ja) in zip(
                qs, getattr(C, "CONCEPT_QUIZ_EN", {}).get(k, []), J.CONCEPT_QUIZ_JA[k]):
            _add(q["q"], q_en)
            _add_ja(q["q"], q_en, q_ja)
            _add(q["explain"], explain_en)
            _add_ja(q["explain"], explain_en, explain_ja)
            for index, (oa, oc) in enumerate(zip(q["options"], opts_ja)):
                ob = opts_en[index] if opts_en else oa
                _add(oa, ob)
                _add_ja(oa, ob, oc)
    for k, items in REFERENCE.items():
        for (_, desc), desc_en, desc_ja in zip(items, C.REF_EN[k], J.REF_JA[k]):
            _add(desc, desc_en)
            _add_ja(desc, desc_en, desc_ja)
    for lang in LANGS:
        _add(lang["tagline"], C.TAGLINE_EN[lang["key"]])
        _add_ja(lang["tagline"], C.TAGLINE_EN[lang["key"]], J.TAGLINE_JA[lang["key"]])
        _add(lang["docs_name"], C.DOCS_NAME_EN.get(lang["docs_name"], lang["docs_name"]))
        _add_ja(lang["docs_name"], C.DOCS_NAME_EN.get(lang["docs_name"], lang["docs_name"]),
                J.DOCS_NAME_JA.get(lang["docs_name"], lang["docs_name"]))
    for m, (t_en, d_en), (t_ja, d_ja) in zip(SEED_MODULES, C.SEED_EN, J.SEED_JA):
        _add(m["judul"], t_en)
        _add_ja(m["judul"], t_en, t_ja)
        _add(m["deskripsi"], d_en)
        _add_ja(m["deskripsi"], d_en, d_ja)
    for t, (t_en, d_en, notes_en), (t_ja, d_ja, notes_ja) in zip(ROADMAP, C.ROADMAP_EN, J.ROADMAP_JA):
        _add(t["title"], t_en)
        _add_ja(t["title"], t_en, t_ja)
        _add(t["desc"], d_en)
        _add_ja(t["desc"], d_en, d_ja)
        for (_, note), note_en, note_ja in zip(t["steps"], notes_en, notes_ja):
            _add(note, note_en)
            _add_ja(note, note_en, note_ja)
    for key, (title_en, sections_en) in C.INFO_EN.items():
        title_ja, sections_ja = J.INFO_JA[key]
        _add(INFO[key]["title"], title_en)
        _add_ja(INFO[key]["title"], title_en, title_ja)
        for (h, t), (h_en, t_en), (h_ja, t_ja) in zip(INFO[key]["sections"], sections_en, sections_ja):
            _add(h, h_en)
            _add_ja(h, h_en, h_ja)
            _add(t, t_en)
            _add_ja(t, t_en, t_ja)
    for key, (id_text, en_text) in ABOUT.items():
        _add_ja(id_text, en_text, J.ABOUT_JA[key])
    for key, rows in RESOURCES.items():
        for (_, _, id_text, en_text), ja_text in zip(rows, J.RESOURCES_JA[key]):
            _add_ja(id_text, en_text, ja_text)

    def prep(pats):
        out = []
        for src, dst in sorted(set(pats), key=lambda p: -len(_PLACEHOLDER_RE.sub("", p[0]))):
            out.append((_compile(src), dst))
        return out
    _pat_en, _pat_id, _pat_ja = prep(_pat_en), prep(_pat_id), prep(_pat_ja)
    _built = True


def _fill(template: str, groups: list) -> str:
    placeholders = list(_PLACEHOLDER_RE.finditer(template))
    if any(match.group(1) for match in placeholders):
        return _PLACEHOLDER_RE.sub(
            lambda match: groups[int(match.group(1))] if match.group(1) else groups.pop(0),
            template,
        )
    parts = template.split("{}")
    out = [parts[0]]
    for g, rest in zip(groups, parts[1:]):
        out.append(g)
        out.append(rest)
    return "".join(out)


def translate(text, lang: str):
    """Mengembalikan teks dalam bahasa `lang` ("id", "en", atau "ja"). Tidak dikenal -> teks asli."""
    if not isinstance(text, str) or not text.strip() or lang not in LANGUAGES:
        return text
    if text.isdecimal():
        return text
    key = (lang, text)
    hit = _memo.get(key)
    if hit is not None:
        return hit
    _build()
    if lang == "en":
        table, patterns, other_table = _to_en, _pat_en, _to_id
    elif lang == "ja":
        table, patterns, other_table = _to_ja, _pat_ja, _to_id
    else:
        table, patterns, other_table = _to_id, _pat_id, _to_en
    result = table.get(text)
    if result is None and text in other_table:
        result = text
    if result is None:
        stripped = text.strip()
        if stripped != text and stripped in table:                       # spasi di awal/akhir dipertahankan
            result = text.replace(stripped, table[stripped])
        elif stripped != text and stripped in other_table:
            result = text
    if result is None:
        for rx, template in patterns:
            m = rx.match(text)
            if m:
                groups = [g if g.isdecimal() else table.get(g, g) for g in m.groups()]
                result = _fill(template, groups)
                break
    if result is None:
        m = _NUM_PREFIX_RE.match(text)
        if m:
            tr_body = translate(m.group(2), lang)
            if tr_body != m.group(2):
                result = m.group(1) + tr_body
    if result is None:
        m = _BRACKET_PREFIX_RE.match(text)
        if m:
            tr_body = translate(m.group(2), lang)
            if tr_body != m.group(2):
                result = m.group(1) + tr_body
    if result is None:
        m = _ARROW_SUFFIX_RE.match(text)
        if m:
            tr_body = translate(m.group(1), lang)
            if tr_body != m.group(1):
                result = tr_body + m.group(2)
    if result is None:
        m = _DASH_SEP_RE.match(text)
        if m:
            left_tr = translate(m.group(1), lang)
            right_tr = translate(m.group(2), lang)
            if left_tr != m.group(1) or right_tr != m.group(2):
                result = f"{left_tr} - {right_tr}"
    if result is None:
        result = text
    if len(_memo) > _MEMO_MAX:
        _memo.clear()
    _memo[key] = result
    return result


def other_language(lang: str) -> str:
    return "en" if lang == "id" else "id"


def next_language(lang: str) -> str:
    """Pilih bahasa aplikasi berikutnya sesuai urutan LANGUAGES."""
    try:
        index = LANGUAGES.index(lang)
    except ValueError:
        index = -1
    return LANGUAGES[(index + 1) % len(LANGUAGES)]
