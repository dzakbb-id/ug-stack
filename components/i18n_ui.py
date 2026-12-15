"""Menerjemahkan seluruh pohon kontrol Flet ke bahasa pilihan (dipanggil sebelum layar diperbarui)."""
import re

from services.i18n import translate

_CODE_SNIPPET_RE = re.compile(
    r"^\s*(?:print|input|len|range|console\.log|System\.out\.println)\s*\(.*\)\s*$",
    re.IGNORECASE | re.DOTALL,
)

_TEXT_ATTRS = {                                   # nama kelas -> atribut teks yang boleh diterjemahkan
    "Text": ("value",),
    "TextSpan": ("text",),
    "TextField": ("label", "hint_text", "helper_text"),
    "Dropdown": ("label", "hint_text"),
    "Option": ("text",),
    "ElevatedButton": ("text",), "TextButton": ("text",), "OutlinedButton": ("text",), "FilledButton": ("text",),
    "FilledTonalButton": ("text",),
    "Switch": ("label",), "Checkbox": ("label",), "Radio": ("label",),
    "PopupMenuItem": ("text",),
}
_CHILD_LISTS = ("controls", "actions", "items", "options", "spans", "tabs", "columns", "rows", "cells")
_CHILD_SINGLE = ("content", "title", "leading", "subtitle", "trailing", "suffix", "prefix", "label")


def _set(obj, attr: str, lang: str) -> None:
    if getattr(obj, "_ug_no_tr", False):
        return
    try:
        value = getattr(obj, attr, None)
        if isinstance(value, str) and value and not _CODE_SNIPPET_RE.fullmatch(value):
            cache = getattr(obj, "_ug_tr_cache", None)
            if cache is not None and cache.get(attr) == (lang, value):
                return
            new = translate(value, lang)
            if new != value:
                setattr(obj, attr, new)
                value = new
            if cache is None:
                cache = {}
                setattr(obj, "_ug_tr_cache", cache)
            cache[attr] = (lang, value)
    except Exception:
        pass                                      # satu atribut yang gagal tidak boleh menghentikan tampilan


def translate_tree(root, lang: str) -> None:
    if root is None:
        return
    seen = set()
    stack = [root]
    while stack:
        c = stack.pop()
        if c is None or isinstance(c, (str, int, float, bool)) or id(c) in seen:
            continue
        seen.add(id(c))
        cls_name = type(c).__name__
        if cls_name == "Option":
            try:
                cur_text = getattr(c, "text", None)
                cur_key = getattr(c, "key", None)
                src = cur_text if isinstance(cur_text, str) and cur_text else (cur_key if isinstance(cur_key, str) else None)
                if src and not _CODE_SNIPPET_RE.fullmatch(src):
                    new_text = translate(src, lang)
                    if cur_text is not None or new_text != src:
                        c.text = new_text
            except Exception:
                pass
        else:
            for attr in _TEXT_ATTRS.get(cls_name, ()):
                _set(c, attr, lang)
        _set(c, "tooltip", lang)
        for attr in _CHILD_LISTS:
            try:
                v = getattr(c, attr, None)
            except Exception:
                v = None
            if isinstance(v, (list, tuple)):
                stack.extend(v)
        for attr in _CHILD_SINGLE:
            try:
                v = getattr(c, attr, None)
            except Exception:
                v = None
            if v is not None and not isinstance(v, str):
                stack.append(v)


def translate_page(page, lang: str) -> None:
    """Terjemahkan semua yang tampil: isi halaman, appbar, dialog, dan overlay (snackbar, dll.)."""
    try:
        t = getattr(page, "title", None)
        if isinstance(t, str) and t:
            page.title = translate(t, lang)
    except Exception:
        pass
    for root in list(getattr(page, "controls", None) or []):
        translate_tree(root, lang)
    for name in ("appbar", "dialog", "navigation_bar"):
        try:
            translate_tree(getattr(page, name, None), lang)
        except Exception:
            pass
    for root in list(getattr(page, "overlay", None) or []):
        translate_tree(root, lang)
