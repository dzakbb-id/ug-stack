import threading
import time

import flet as ft

from components.code_editor import get_samples
from components.i18n_ui import translate_tree
from components.ui import (
    ANIM_FAST,
    ANIM_NORMAL,
    GREEN,
    _BTN_STYLE,
    _SECONDARY_BTN_STYLE,
    card,
    chip,
    dark_button,
    green_button,
    keycap,
    lang_logo,
    page_banner,
    page_pad,
    pad,
)
from content.languages import LANGS
from content.quizzes import PASS_PERCENT
from services import quiz as quiz_service
from services import quiz_admin
from services.i18n import translate

QUIZ_DURATION_MINUTES = 10
QUIZ_DURATION_SECONDS = QUIZ_DURATION_MINUTES * 60
RELOAD_BONUS_MINUTES = 5
RELOAD_BONUS_SECONDS = RELOAD_BONUS_MINUTES * 60
YELLOW = "#F59E0B"

LEVEL_META = [
    ("beginner", "Beginner"),
    ("intermediate", "Intermediate"),
    ("professional", "Professional"),
]


def _call_open_quiz(fn, key: str, level: str = "beginner"):
    if not callable(fn):
        return
    try:
        fn(key, level)
    except TypeError:
        fn(key)


def get_exercises_view(page: ft.Page, user, mobile: bool, on_open_quiz, on_tryit=None):
    ui_lang = getattr(page, "_ug_lang", "id")
    samples = get_samples(ui_lang)
    results = quiz_service.get_results(user["username"]) if user else {}
    selected_levels = getattr(page, "_ug_selected_quiz_levels", None)
    if not isinstance(selected_levels, dict):
        selected_levels = {}
        page._ug_selected_quiz_levels = selected_levels

    cards = []
    for idx_num, l in enumerate(LANGS, 1):
        lkey = l["key"]
        rec = results.get(lkey)
        if rec and rec.get("passed_at"):
            status = chip(f"Lulus - terbaik {rec['best']}%", mono=True)
        elif rec:
            status = chip(f"Terbaik {rec['best']}% (belum lulus)", mono=True)
        else:
            status = chip("Belum dicoba")

        cur_lvl = quiz_admin.normalize_quiz_level(selected_levels.get(lkey, "beginner"))
        selected_levels[lkey] = cur_lvl
        lvl_row = ft.Row(spacing=8, wrap=True)

        def _build_level_buttons(lang_k=lkey, holder=lvl_row):
            active_l = selected_levels.get(lang_k, "beginner")
            btns = []
            for lk, llabel in LEVEL_META:
                is_act = lk == active_l
                btn = ft.ElevatedButton(
                    llabel,
                    bgcolor=ft.colors.PRIMARY if is_act else ft.colors.SURFACE_VARIANT,
                    color=ft.colors.ON_PRIMARY if is_act else ft.colors.ON_SURFACE,
                    height=32,
                    style=ft.ButtonStyle(
                        padding=ft.padding.symmetric(horizontal=12, vertical=4),
                        shape=ft.RoundedRectangleBorder(radius=6),
                        side=ft.BorderSide(1, ft.colors.PRIMARY if is_act else ft.colors.OUTLINE),
                        elevation=0,
                    ),
                    on_click=lambda e, k=lang_k, lv=lk, h=holder: _select_level(k, lv, h),
                )
                btn._ug_no_tr = True
                btns.append(btn)
            holder.controls = btns

        def _select_level(lang_k, lv, holder):
            selected_levels[lang_k] = lv
            _build_level_buttons(lang_k, holder)
            translate_tree(holder, getattr(page, "_ug_lang", "id"))
            page.update()

        _build_level_buttons(lkey, lvl_row)

        sample_code = samples.get(l["name"], samples["Python"])
        action_buttons = [
            green_button(
                "Mulai quiz ❯",
                lambda e, k=lkey: _call_open_quiz(on_open_quiz, k, selected_levels.get(k, "beginner")),
            )
        ]
        if on_tryit:
            action_buttons.append(
                dark_button("Coba Sendiri ❯", lambda e, n=l["name"], c=sample_code: on_tryit(n, c))
            )
        cards.append(
            card(
                col={"xs": 12, "sm": 6, "md": 4},
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Row(
                                    [
                                        lang_logo(lkey, 24),
                                        ft.Text(
                                            f"Quiz {l['name']}",
                                            size=17,
                                            weight=ft.FontWeight.W_600,
                                            color=ft.colors.ON_SURFACE,
                                        ),
                                    ],
                                    spacing=8,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                ),
                                keycap(f"{idx_num:02d}"),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Row([keycap("10:00"), status], spacing=8, wrap=True),
                        ft.Text(
                            f"{len(quiz_admin.get_questions(lkey))} soal pilihan ganda. Lulus bila nilai minimal {PASS_PERCENT}%.",
                            size=13,
                            color=ft.colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Column(
                            [
                                ft.Text("Pilih Level:", size=12, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE_VARIANT),
                                lvl_row,
                            ],
                            spacing=8,
                        ),
                        ft.Row(action_buttons, wrap=True, spacing=8),
                    ],
                    spacing=12,
                ),
            )
        )
    note = (
        "Login agar skor tersimpan dan Anda bisa mendapatkan sertifikat."
        if not user
        else f"Skor Anda tersimpan otomatis, {(user.get('full_name') or '').strip() or user['username']}."
    )
    return ft.Column(
        [
            page_banner("Latihan dan Quiz", "Uji pemahaman Anda setelah mempelajari tiap bahasa.", mobile),
            ft.Container(
                padding=page_pad(page, mobile),
                content=ft.Column(
                    [
                        ft.Text(note, size=14, color=ft.colors.ON_SURFACE_VARIANT),
                        ft.ResponsiveRow(cards, spacing=16, run_spacing=16),
                    ],
                    spacing=16,
                ),
            ),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def get_quiz_view(
    page: ft.Page,
    lang: dict,
    user,
    mobile: bool,
    on_back,
    on_login,
    on_certificate,
    on_retry,
    on_lesson,
    on_tryit=None,
    level: str = "beginner",
):
    key = lang["key"]
    lvl_key = quiz_admin.normalize_quiz_level(level)
    lvl_name = quiz_admin.QUIZ_LEVEL_MAP[lvl_key]
    ui_lang = getattr(page, "_ug_lang", "id")
    samples = get_samples(ui_lang)

    prev_qs = getattr(page, f"_ug_last_quiz_{key}", None)
    questions = quiz_admin.get_attempt_questions(key, prev_questions=prev_qs, level=lvl_key)
    setattr(page, f"_ug_last_quiz_{key}", questions)
    page._ug_quiz_questions = questions

    quiz_token = object()
    page._ug_quiz_token = quiz_token
    state = {
        "finished": False,
        "review_single": False,
        "current_idx": 0,
        "start_time": time.time(),
        "max_duration": QUIZ_DURATION_SECONDS,
        "remaining": QUIZ_DURATION_SECONDS,
        "bonus_applied": False,
        "level_key": lvl_key,
        "level_name": lvl_name,
        "hud_minimized": bool(mobile),
    }

    groups, feedback = [], []
    explain_boxes = []
    option_containers_per_q = []
    q_controls = []
    q_status_badges = []
    in_process_flags = [False] * len(questions)
    hud_box_items = []
    letters = "ABCD"

    answered_count_text = ft.Text(
        f"Terjawab: 0 / {len(questions)}",
        size=12,
        font_family="monospace",
        weight=ft.FontWeight.W_600,
        color=ft.colors.ON_SURFACE_VARIANT,
    )
    hud_answered_text = ft.Text(
        f"Terjawab: 0 / {len(questions)}",
        size=11,
        font_family="monospace",
        weight=ft.FontWeight.W_600,
        color=ft.colors.ON_SURFACE_VARIANT,
    )
    step_indicator = ft.Text(
        f"01 / {len(questions):02d}",
        size=13,
        font_family="monospace",
        weight=ft.FontWeight.W_600,
        color=ft.colors.ON_SURFACE,
    )

    prev_q_btn = dark_button(
        "❮ Sebelumnya",
        lambda e: _go_to_q(state["current_idx"] - 1),
        disabled=True,
    )
    next_q_btn = green_button(
        "Selanjutnya ❯",
        lambda e: _go_to_q(state["current_idx"] + 1),
        disabled=len(questions) <= 1,
    )
    submit_btn = dark_button("Periksa jawaban", lambda e: submit(auto_timeout=False))
    review_mode_btn = ft.OutlinedButton(
        "Tampilan Per Soal",
        visible=False,
        style=_SECONDARY_BTN_STYLE,
    )
    questions_col = ft.Column(spacing=0)

    def _update_submit_prominence(answered_n: int):
        if state["finished"]:
            return
        is_ready = (state["current_idx"] >= len(questions) - 1) or (answered_n >= len(questions))
        submit_btn.bgcolor = ft.colors.PRIMARY if is_ready else ft.colors.SURFACE
        submit_btn.color = ft.colors.ON_PRIMARY if is_ready else ft.colors.ON_SURFACE
        submit_btn.style = _BTN_STYLE if is_ready else _SECONDARY_BTN_STYLE

    def _toggle_review_mode(e=None, force_single: bool = None):
        if not state["finished"]:
            return
        if force_single is None:
            state["review_single"] = not state["review_single"]
        else:
            state["review_single"] = bool(force_single)
        cur_lang = getattr(page, "_ug_lang", ui_lang)
        if state["review_single"]:
            questions_col.spacing = 0
            for i, qc in enumerate(q_controls):
                is_cur = i == state["current_idx"]
                qc.visible = is_cur
                qc.opacity = 1.0 if is_cur else 0.0
            review_mode_btn.text = translate("Tampilkan Semua", cur_lang)
        else:
            questions_col.spacing = 12
            for qc in q_controls:
                qc.visible = True
                qc.opacity = 1.0
            review_mode_btn.text = translate("Tampilan Per Soal", cur_lang)
        _refresh_question_indicators()
        page.update()

    review_mode_btn.on_click = _toggle_review_mode

    def _go_to_q(idx: int):
        if not questions:
            return
        idx = max(0, min(int(idx), len(questions) - 1))
        state["current_idx"] = idx
        prev_q_btn.disabled = idx <= 0
        next_q_btn.disabled = idx >= len(questions) - 1
        step_indicator.value = f"{idx + 1:02d} / {len(questions):02d}"
        if state["finished"]:
            if state["review_single"]:
                for i, qc in enumerate(q_controls):
                    is_cur = i == idx
                    qc.visible = is_cur
                    qc.opacity = 1.0 if is_cur else 0.0
            else:
                try:
                    page.scroll_to(key=f"quiz_q_{idx}", duration=220, curve=ft.AnimationCurve.EASE_OUT_CUBIC)
                except Exception:
                    pass
            _refresh_question_indicators()
            page.update()
            return
        for i, qc in enumerate(q_controls):
            is_cur = i == idx
            qc.visible = is_cur
            qc.opacity = 1.0 if is_cur else 0.0
        _refresh_question_indicators()
        page.update()
        try:
            page.scroll_to(offset=0, duration=200, curve=ft.AnimationCurve.EASE_OUT_CUBIC)
        except Exception:
            pass

    def _make_q_box(idx: int) -> ft.Container:
        return ft.Container(
            width=28,
            height=28,
            border_radius=6,
            bgcolor=YELLOW,
            border=ft.border.all(2 if idx == 0 else 1, ft.colors.ON_SURFACE if idx == 0 else YELLOW),
            alignment=ft.alignment.center,
            ink=True,
            animate=ANIM_FAST,
            animate_scale=ANIM_FAST,
            scale=ft.transform.Scale(1.06 if idx == 0 else 1.0),
            tooltip=f"Soal {idx + 1}",
            on_click=lambda e, i=idx: _go_to_q(i),
            content=ft.Text(
                str(idx + 1),
                size=11,
                font_family="monospace",
                weight=ft.FontWeight.W_600,
                color=ft.colors.WHITE,
            ),
        )

    def _refresh_question_indicators():
        answered_n = 0
        cur_idx = state.get("current_idx", 0)
        cur_lang = getattr(page, "_ug_lang", ui_lang)
        for idx, rg in enumerate(groups):
            sel_val = rg.value
            is_ans = (sel_val is not None) and (not in_process_flags[idx])
            if is_ans:
                answered_n += 1
            active_color = GREEN if is_ans else YELLOW
            is_cur = idx == cur_idx
            box = hud_box_items[idx]
            box.bgcolor = active_color
            box.border = ft.border.all(2 if is_cur else 1, ft.colors.ON_SURFACE if is_cur else active_color)
            box.scale = ft.transform.Scale(1.06 if is_cur else 1.0)
            box.content.color = ft.colors.WHITE

            s_badge = q_status_badges[idx]
            s_badge.border = ft.border.all(1, GREEN if is_ans else ft.colors.OUTLINE)
            s_badge.content.value = translate("Sudah dijawab" if is_ans else "Belum dijawab", cur_lang)
            s_badge.content.color = GREEN if is_ans else ft.colors.ON_SURFACE_VARIANT

            opt_boxes = option_containers_per_q[idx]
            for opt_j, opt_box in enumerate(opt_boxes):
                picked = sel_val == str(opt_j)
                opt_box.bgcolor = ft.colors.SURFACE_VARIANT if picked else ft.colors.SURFACE
                opt_box.border = ft.border.all(1, ft.colors.PRIMARY if picked else ft.colors.OUTLINE)

        ans_str = translate(f"Terjawab: {answered_n} / {len(questions)}", cur_lang)
        answered_count_text.value = ans_str
        hud_answered_text.value = ans_str
        _update_submit_prominence(answered_n)

    def _toggle_in_process(idx: int):
        if state["finished"]:
            return
        in_process_flags[idx] = not in_process_flags[idx]
        _refresh_question_indicators()
        page.update()

    def _on_select_answer(e=None, q_idx: int = None):
        try:
            if q_idx is not None and 0 <= q_idx < len(in_process_flags):
                in_process_flags[q_idx] = False
            _refresh_question_indicators()
            page.update()
        except Exception:
            add_error_reload_bonus()

    def _pick_option(q_idx: int, opt_idx: int):
        if state["finished"] or groups[q_idx].disabled:
            return
        groups[q_idx].value = str(opt_idx)
        _on_select_answer(None, q_idx)

    for i, q in enumerate(questions):
        hud_box_items.append(_make_q_box(i))

        s_badge = ft.Container(
            padding=ft.padding.symmetric(horizontal=8, vertical=4),
            border_radius=6,
            bgcolor=ft.colors.SURFACE_VARIANT,
            border=ft.border.all(1, ft.colors.OUTLINE),
            ink=True,
            on_click=lambda e, idx=i: _toggle_in_process(idx),
            content=ft.Text("Belum dijawab", size=11, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE_VARIANT),
        )
        q_status_badges.append(s_badge)

        opt_containers = []
        for j, opt in enumerate(q["options"]):
            opt_c = ft.Container(
                bgcolor=ft.colors.SURFACE,
                border=ft.border.all(1, ft.colors.OUTLINE),
                border_radius=8,
                padding=ft.padding.symmetric(horizontal=12, vertical=8),
                ink=True,
                animate=ANIM_FAST,
                on_click=lambda e, qi=i, oj=j: _pick_option(qi, oj),
                content=ft.Row(
                    [
                        ft.Radio(value=str(j), label=f"{letters[j]}. {opt}"),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
            opt_containers.append(opt_c)
        option_containers_per_q.append(opt_containers)

        rg = ft.RadioGroup(
            data=q["answer"],
            on_change=lambda e, idx=i: _on_select_answer(e, idx),
            content=ft.Column(opt_containers, spacing=8),
        )
        fb = ft.Text("", size=13, selectable=True)
        explain_box = ft.Container(
            visible=False,
            opacity=0.0,
            animate=ANIM_FAST,
            animate_opacity=ANIM_NORMAL,
            bgcolor=ft.colors.SURFACE_VARIANT,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=8,
            padding=12,
            content=fb,
        )
        groups.append(rg)
        feedback.append(fb)
        explain_boxes.append(explain_box)

        q_card = card(
            padding=20,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Row([keycap(f"Soal {i + 1}"), s_badge], spacing=8, wrap=True),
                            keycap(f"Level: {q.get('level', lvl_name)}"),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                    ),
                    ft.Text(
                        f"{i + 1}. {q['q']}",
                        size=16,
                        weight=ft.FontWeight.W_600,
                        color=ft.colors.ON_SURFACE,
                    ),
                    rg,
                    explain_box,
                ],
                spacing=12,
            ),
        )
        q_card.key = f"quiz_q_{i}"
        q_card.visible = i == 0
        q_card.animate_opacity = ANIM_NORMAL
        q_card.opacity = 1.0 if i == 0 else 0.0
        q_controls.append(q_card)

    questions_col.controls = q_controls
    _update_submit_prominence(0)

    timer_text = ft.Text(
        "Sisa waktu: 10:00",
        size=16,
        font_family="monospace",
        weight=ft.FontWeight.W_600,
        color=ft.colors.ON_SURFACE,
    )
    hud_timer_text = ft.Text(
        "Sisa waktu: 10:00",
        size=15,
        font_family="monospace",
        weight=ft.FontWeight.W_600,
        color=ft.colors.ON_SURFACE,
    )
    timer_bar = ft.ProgressBar(value=1.0, color=ft.colors.PRIMARY, bgcolor=ft.colors.OUTLINE, height=4)
    bonus_banner = ft.Container(
        visible=False,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border=ft.border.all(1, ft.colors.OUTLINE),
        padding=ft.padding.symmetric(horizontal=12, vertical=8),
        border_radius=8,
        content=ft.Text(
            "Pemulihan gangguan: waktu tambahan +5 menit telah diaktifkan.",
            size=12,
            weight=ft.FontWeight.W_600,
            color=ft.colors.ON_SURFACE,
        ),
    )

    level_switch_controls = []
    for lk, llabel in LEVEL_META:
        sw_btn = ft.ElevatedButton(
            llabel,
            bgcolor=ft.colors.PRIMARY if lk == lvl_key else ft.colors.SURFACE_VARIANT,
            color=ft.colors.ON_PRIMARY if lk == lvl_key else ft.colors.ON_SURFACE,
            height=28,
            style=ft.ButtonStyle(
                padding=ft.padding.symmetric(horizontal=8, vertical=4),
                shape=ft.RoundedRectangleBorder(radius=6),
                side=ft.BorderSide(1, ft.colors.PRIMARY if lk == lvl_key else ft.colors.OUTLINE),
                elevation=0,
            ),
            on_click=lambda e, lv=lk: (
                setattr(page, "_ug_quiz_token", None),
                _call_open_quiz(on_retry, key, lv),
            ),
        )
        sw_btn._ug_no_tr = True
        level_switch_controls.append(sw_btn)

    top_right_controls = [
        ft.Container(
            bgcolor=ft.colors.SURFACE_VARIANT,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=6,
            padding=ft.padding.symmetric(horizontal=8, vertical=4),
            content=answered_count_text,
        ),
        ft.Container(
            bgcolor=ft.colors.SURFACE_VARIANT,
            border=ft.border.all(1, ft.colors.OUTLINE),
            border_radius=6,
            padding=ft.padding.symmetric(horizontal=12, vertical=4),
            content=timer_text,
        ),
        ft.OutlinedButton(
            "+5m Pemulihan",
            height=28,
            style=ft.ButtonStyle(
                padding=ft.padding.symmetric(horizontal=8, vertical=4),
                shape=ft.RoundedRectangleBorder(radius=6),
                side=ft.BorderSide(1, ft.colors.OUTLINE),
            ),
            on_click=lambda e: (add_error_reload_bonus(), page.update()),
        ),
    ]
    if on_tryit:
        top_right_controls.append(
            ft.TextButton(
                "Coba Sendiri ❯",
                on_click=lambda e: (
                    setattr(page, "_ug_quiz_token", None),
                    on_tryit(lang["name"], samples.get(lang["name"], samples["Python"])),
                ),
            )
        )

    compact_top_bar = ft.Container(
        bgcolor=ft.colors.SURFACE,
        border=ft.border.all(1, ft.colors.OUTLINE),
        border_radius=12,
        padding=12,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Row(
                            [
                                ft.TextButton(
                                    "❮ Semua quiz",
                                    style=ft.ButtonStyle(padding=ft.padding.symmetric(horizontal=8, vertical=4)),
                                    on_click=lambda e: (
                                        setattr(page, "_ug_quiz_token", None),
                                        on_back(),
                                    ),
                                ),
                                lang_logo(key, 20),
                                ft.Text(f"Quiz {lang['name']}", size=16, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                                *level_switch_controls,
                            ],
                            spacing=8,
                            wrap=True,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Row(
                            top_right_controls,
                            spacing=8,
                            wrap=True,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                ),
                bonus_banner,
                timer_bar,
            ],
            spacing=8,
        ),
    )

    lvl_badge_text = next((lbl for lk, lbl in LEVEL_META if lk == lvl_key), lvl_name)
    lvl_badge_chip = keycap(lvl_badge_text)
    lvl_badge_chip.content._ug_no_tr = True
    hud_body = ft.Column(
        [
            ft.Row([lvl_badge_chip, hud_answered_text], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            ft.Row(hud_box_items, spacing=4, run_spacing=4, wrap=True),
        ],
        spacing=8,
        tight=True,
        visible=not state["hud_minimized"],
        animate_opacity=ANIM_FAST,
        opacity=0.0 if state["hud_minimized"] else 1.0,
    )

    def _toggle_hud_minimize(e=None):
        minimized = not state.get("hud_minimized", False)
        state["hud_minimized"] = minimized
        hud_body.visible = not minimized
        hud_body.opacity = 0.0 if minimized else 1.0
        floating_hud.width = (200 if not mobile else 176) if minimized else (272 if not mobile else 216)
        floating_hud.padding = ft.padding.symmetric(horizontal=12, vertical=8) if minimized else 12
        cur_lang = getattr(page, "_ug_lang", ui_lang)
        hud_toggle_btn.icon = ft.icons.EXPAND_MORE if minimized else ft.icons.EXPAND_LESS
        hud_toggle_btn.tooltip = translate("Perbesar panel timer" if minimized else "Perkecil panel timer", cur_lang)
        page.update()

    hud_toggle_btn = ft.IconButton(
        icon=ft.icons.EXPAND_MORE if state["hud_minimized"] else ft.icons.EXPAND_LESS,
        icon_size=18,
        icon_color=ft.colors.ON_SURFACE,
        tooltip="Perbesar panel timer" if state["hud_minimized"] else "Perkecil panel timer",
        width=28,
        height=28,
        style=ft.ButtonStyle(padding=0),
        on_click=_toggle_hud_minimize,
    )

    floating_hud = ft.Container(
        data="ug_quiz_hud",
        top=68,
        right=16,
        width=(200 if not mobile else 176) if state["hud_minimized"] else (272 if not mobile else 216),
        bgcolor=ft.colors.SURFACE,
        padding=ft.padding.symmetric(horizontal=12, vertical=8) if state["hud_minimized"] else 12,
        border_radius=8,
        border=ft.border.all(1, ft.colors.OUTLINE),
        animate=ANIM_NORMAL,
        animate_size=ANIM_NORMAL,
        content=ft.Column(
            [
                ft.Row(
                    [
                        hud_timer_text,
                        hud_toggle_btn,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                hud_body,
            ],
            spacing=8,
            tight=True,
        ),
    )
    page.overlay[:] = [c for c in page.overlay if getattr(c, "data", None) != "ug_quiz_hud"]
    page.overlay.append(floating_hud)

    result_box = ft.Column(spacing=12, visible=False)
    q_nav_bar = card(
        ft.Row(
            [
                ft.Row([prev_q_btn, step_indicator], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Row([review_mode_btn, next_q_btn, submit_btn], spacing=8, wrap=True),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
        ),
        padding=12,
    )

    def _update_timer_display(rem_sec: int):
        max_dur = max(QUIZ_DURATION_SECONDS, state["max_duration"])
        rem_sec = max(0, min(max_dur, int(rem_sec)))
        state["remaining"] = rem_sec
        mm, ss = divmod(rem_sec, 60)
        t_color = ft.colors.ON_SURFACE if rem_sec > 120 else (YELLOW if rem_sec > 60 else ft.colors.ERROR)
        cur_lang = getattr(page, "_ug_lang", ui_lang)
        txt = translate(f"Sisa waktu: {mm:02d}:{ss:02d}", cur_lang)
        timer_text.value = txt
        timer_text.color = t_color
        hud_timer_text.value = txt
        hud_timer_text.color = t_color
        timer_bar.value = rem_sec / max_dur
        timer_bar.color = ft.colors.PRIMARY if rem_sec > 120 else t_color

    def add_error_reload_bonus(e=None):
        """Tambahkan waktu +5 menit (300 detik) apabila web mengalami error atau bug reload saat quiz aktif."""
        if state["finished"] or state["bonus_applied"]:
            return state["remaining"]
        state["bonus_applied"] = True
        state["max_duration"] += RELOAD_BONUS_SECONDS
        state["start_time"] += RELOAD_BONUS_SECONDS
        new_rem = state["remaining"] + RELOAD_BONUS_SECONDS
        bonus_banner.visible = True
        _update_timer_display(new_rem)
        try:
            page.show_snack("Pemulihan gangguan: waktu tambahan +5 menit telah diaktifkan.")
        except Exception:
            pass
        return state["remaining"]

    page._ug_quiz_add_error_bonus = add_error_reload_bonus
    if getattr(page, "_ug_reloaded_quiz", False):
        page._ug_reloaded_quiz = False
        add_error_reload_bonus()

    try:
        page.on_error = lambda e: add_error_reload_bonus()
    except Exception:
        pass

    def _open_completion_popup(res: dict, el_str: str, max_mm: int):
        passed = res["passed"]
        verdict = (
            "Selamat, Anda lulus ujian."
            if passed
            else f"Belum lulus (minimal {PASS_PERCENT}%). Pelajari lagi lalu coba kembali."
        )

        def _focus_answer_key(ev=None):
            page.dialog.open = False
            _toggle_review_mode(force_single=True)
            _go_to_q(0)

        actions = [
            ft.ElevatedButton(
                "Lihat Kunci Jawaban & Penjelasan",
                bgcolor=ft.colors.PRIMARY,
                color=ft.colors.ON_PRIMARY,
                style=_BTN_STYLE,
                on_click=_focus_answer_key,
            ),
            ft.OutlinedButton(
                "Ulangi quiz",
                style=_SECONDARY_BTN_STYLE,
                on_click=lambda e: (
                    setattr(page.dialog, "open", False),
                    setattr(page, "_ug_quiz_token", None),
                    _call_open_quiz(on_retry, key, lvl_key),
                ),
            ),
        ]
        if user and passed:
            actions.insert(
                0,
                ft.ElevatedButton(
                    "Lihat sertifikat ❯",
                    bgcolor=ft.colors.PRIMARY,
                    color=ft.colors.ON_PRIMARY,
                    style=_BTN_STYLE,
                    on_click=lambda e: (
                        setattr(page.dialog, "open", False),
                        setattr(page, "_ug_quiz_token", None),
                        on_certificate(key),
                    ),
                ),
            )
        page.dialog = ft.AlertDialog(
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=12),
            title=ft.Text("Quiz Selesai", size=18, weight=ft.FontWeight.W_600),
            content=ft.Container(
                width=max(260, min(420, (page.width or 450) - 64)),
                content=ft.Column(
                    [
                        ft.Container(
                            bgcolor=ft.colors.SURFACE_VARIANT,
                            border=ft.border.all(1, ft.colors.OUTLINE),
                            padding=16,
                            border_radius=8,
                            content=ft.Column(
                                [
                                    ft.Text(
                                        f"Nilai: {res['percent']:.0f}%  ({res['correct']} dari {res['total']} benar)",
                                        size=20,
                                        font_family="monospace",
                                        weight=ft.FontWeight.W_600,
                                        color=ft.colors.ON_SURFACE,
                                    ),
                                    ft.Text(
                                        f"Level: {res.get('level', lvl_name)}",
                                        size=13,
                                        weight=ft.FontWeight.W_600,
                                        color=ft.colors.ON_SURFACE_VARIANT,
                                    ),
                                    ft.Text(
                                        f"Waktu pengerjaan: {el_str} dari {max_mm:02d}:00",
                                        size=13,
                                        font_family="monospace",
                                        color=ft.colors.ON_SURFACE_VARIANT,
                                    ),
                                    ft.Text(verdict, size=13, color=ft.colors.ON_SURFACE),
                                ],
                                spacing=4,
                            ),
                        ),
                        ft.Text(
                            "Kunci jawaban yang benar beserta penjelasannya telah ditampilkan di bawah setiap soal.",
                            size=12,
                            color=ft.colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    tight=True,
                    spacing=12,
                ),
            ),
            actions=actions,
        )
        page.dialog.open = True
        translate_tree(page.dialog, getattr(page, "_ug_lang", ui_lang))

    def submit(auto_timeout: bool = False):
        if state["finished"]:
            return
        answers = [int(g.value) if g.value is not None else None for g in groups]
        if not auto_timeout and None in answers:
            first_empty = answers.index(None)
            _go_to_q(first_empty)
            page.show_snack("Jawab semua soal terlebih dahulu.")
            return
        state["finished"] = True
        state["review_single"] = False
        max_dur = state["max_duration"]
        max_mm = max_dur // 60
        elapsed_sec = max_dur if auto_timeout else min(max_dur, max(0, int(time.time() - state["start_time"])))
        el_mm, el_ss = divmod(elapsed_sec, 60)
        el_str = f"{el_mm:02d}:{el_ss:02d}"
        if auto_timeout:
            timer_text.value = "Waktu habis (00:00)"
            timer_text.color = ft.colors.ERROR
            hud_timer_text.value = "Waktu habis (00:00)"
            hud_timer_text.color = ft.colors.ERROR
            timer_bar.value = 0.0
            timer_bar.color = ft.colors.ERROR
        else:
            done_txt = f"Selesai ({el_str} / {max_mm:02d}:00)"
            timer_text.value = done_txt
            timer_text.color = ft.colors.ON_SURFACE
            hud_timer_text.value = done_txt
            hud_timer_text.color = ft.colors.ON_SURFACE

        res = quiz_service.grade(key, answers, questions=questions, level=lvl_key)
        questions_col.spacing = 12
        for i, d in enumerate(res["details"]):
            groups[i].disabled = True
            q_controls[i].visible = True
            q_controls[i].opacity = 1.0
            ans_key_line = f"Kunci Jawaban: {d['answer_letter']}. {d['answer_text']}"
            explain_line = f"Penjelasan: {d['explain']}"
            prefix = "✓ Benar. " if d["correct"] else "✗ Kurang tepat. "
            feedback[i].value = f"{prefix}{ans_key_line} — {explain_line}"
            feedback[i].color = GREEN if d["correct"] else ft.colors.ERROR
            feedback[i].weight = ft.FontWeight.W_600
            explain_boxes[i].border = ft.border.all(1, GREEN if d["correct"] else ft.colors.ERROR)
            explain_boxes[i].visible = True
            explain_boxes[i].opacity = 1.0

        submit_btn.disabled = True
        submit_btn.visible = False
        review_mode_btn.visible = True
        review_mode_btn.text = "Tampilan Per Soal"
        prev_q_btn.disabled = state["current_idx"] <= 0
        next_q_btn.disabled = state["current_idx"] >= len(questions) - 1
        _refresh_question_indicators()

        verdict = (
            "Selamat, Anda lulus ujian."
            if res["passed"]
            else f"Belum lulus (minimal {PASS_PERCENT}%). Pelajari lagi lalu coba kembali."
        )
        controls = [
            ft.Container(
                bgcolor=ft.colors.SURFACE_VARIANT,
                border=ft.border.all(1, ft.colors.OUTLINE),
                padding=20,
                border_radius=12,
                content=ft.Column(
                    [
                        ft.Text(
                            f"Nilai: {res['percent']:.0f}%  ({res['correct']} dari {res['total']} benar)",
                            size=20,
                            font_family="monospace",
                            weight=ft.FontWeight.W_600,
                            color=ft.colors.ON_SURFACE,
                        ),
                        ft.Text(
                            f"Level: {res.get('level', lvl_name)}",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=ft.colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Text(
                            f"Waktu pengerjaan: {el_str} dari {max_mm:02d}:00",
                            size=13,
                            font_family="monospace",
                            color=ft.colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Text(verdict, size=14, color=ft.colors.ON_SURFACE),
                    ],
                    spacing=4,
                ),
            )
        ]
        buttons = [
            dark_button("Ulangi quiz", lambda e: (setattr(page, "_ug_quiz_token", None), _call_open_quiz(on_retry, key, lvl_key))),
            dark_button("Kembali ke pelajaran", lambda e: (setattr(page, "_ug_quiz_token", None), on_lesson(key))),
        ]
        if user:
            ok, msg = quiz_service.save_result(user["username"], key, res)
            controls.append(ft.Text(msg, size=12, color=ft.colors.ON_SURFACE_VARIANT))
            if res["passed"]:
                buttons.insert(
                    0,
                    green_button("Lihat sertifikat ❯", lambda e: (setattr(page, "_ug_quiz_token", None), on_certificate(key))),
                )
        else:
            controls.append(
                ft.Text("Login untuk menyimpan skor dan mendapatkan sertifikat.", size=13, color=ft.colors.ON_SURFACE_VARIANT)
            )
            buttons.insert(0, green_button("Masuk", lambda e: (setattr(page, "_ug_quiz_token", None), on_login())))
        controls.append(ft.Row(buttons, wrap=True, spacing=8))
        result_box.controls = controls
        result_box.visible = True

        cur_lang = getattr(page, "_ug_lang", ui_lang)
        translate_tree(result_box, cur_lang)
        translate_tree(questions_col, cur_lang)
        translate_tree(q_nav_bar, cur_lang)
        _open_completion_popup(res, el_str, max_mm)
        if auto_timeout:
            page.show_snack("Waktu habis (10 menit). Jawaban Anda dinilai otomatis.")
        else:
            page.update()

    page._ug_quiz_timeout = lambda: submit(auto_timeout=True)
    page._ug_quiz_set_remaining = _update_timer_display

    if isinstance(page, ft.Page):
        def _timer_worker():
            while not state["finished"] and getattr(page, "_ug_quiz_token", None) is quiz_token:
                time.sleep(1.0)
                if state["finished"] or getattr(page, "_ug_quiz_token", None) is not quiz_token:
                    return
                try:
                    if not getattr(timer_text, "page", None):
                        return
                    rem = max(0, state["max_duration"] - int(time.time() - state["start_time"]))
                    _update_timer_display(rem)
                    if rem <= 0:
                        if getattr(timer_text, "page", None):
                            submit(auto_timeout=True)
                        return
                    if getattr(timer_text, "page", None):
                        timer_text.update()
                    if getattr(timer_bar, "page", None):
                        timer_bar.update()
                    if getattr(hud_timer_text, "page", None):
                        hud_timer_text.update()
                except Exception:
                    if getattr(timer_text, "page", None) and getattr(page, "_ug_quiz_token", None) is quiz_token:
                        add_error_reload_bonus()
                    return

        threading.Thread(target=_timer_worker, daemon=True).start()

    return ft.Container(
        padding=page_pad(page, mobile, vertical=16, max_width=920),
        content=ft.Column(
            [
                compact_top_bar,
                result_box,
                questions_col,
                q_nav_bar,
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )


def get_certificates_view(page: ft.Page, user, mobile: bool, on_login, on_quiz, on_view_cert):
    code_box = ft.TextField(
        hint_text="Kode verifikasi (10 karakter)",
        bgcolor=ft.colors.SURFACE,
        border_color=ft.colors.OUTLINE,
        color=ft.colors.ON_SURFACE,
        text_style=ft.TextStyle(font_family="monospace", size=13),
        border_radius=8,
        expand=True,
    )
    verdict = ft.Text("", size=13)

    def verify(e=None):
        cert = quiz_service.verify_certificate(code_box.value)
        if cert:
            verdict.value = f"✓ Valid: {cert['username']} lulus quiz {cert['lang']} dengan nilai {cert['score']}% pada {cert['date']}."
            verdict.color = GREEN
        else:
            verdict.value = "✗ Kode tidak ditemukan."
            verdict.color = ft.colors.ERROR
        translate_tree(verdict, getattr(page, "_ug_lang", "id"))
        page.update()

    code_box.on_submit = verify
    verify_card = card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.icons.VERIFIED_OUTLINED, size=18, color=ft.colors.ON_SURFACE_VARIANT),
                        ft.Text("Verifikasi sertifikat", size=16, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row([code_box, green_button("Periksa", verify)], spacing=8),
                verdict,
            ],
            spacing=12,
        ),
        bg=ft.colors.SURFACE_VARIANT,
    )

    if not user:
        body = [
            card(
                ft.Column(
                    [
                        ft.Text("Login untuk melihat sertifikat Anda", size=18, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                        ft.Text(
                            f"Selesaikan quiz setiap bahasa dengan nilai minimal {PASS_PERCENT}% untuk mendapatkan sertifikat dengan kode verifikasi unik.",
                            size=14,
                            color=ft.colors.ON_SURFACE_VARIANT,
                        ),
                        green_button("Masuk / Daftar", lambda e: on_login()),
                    ],
                    spacing=12,
                )
            )
        ]
    else:
        results = quiz_service.get_results(user["username"])
        cards = []
        for l in LANGS:
            rec = results.get(l["key"])
            earned = bool(rec and rec.get("passed_at"))
            cards.append(
                card(
                    col={"xs": 12, "sm": 6, "md": 4},
                    bg=ft.colors.SURFACE_VARIANT if earned else ft.colors.SURFACE,
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Row(
                                        [
                                            lang_logo(l["key"], 22),
                                            ft.Text(
                                                f"Sertifikat {l['name']}",
                                                size=16,
                                                weight=ft.FontWeight.W_600,
                                                color=ft.colors.ON_SURFACE,
                                            ),
                                        ],
                                        spacing=8,
                                    ),
                                    chip(f"Diperoleh - nilai {rec['best']}%", mono=True)
                                    if earned
                                    else chip(f"Terbaik {rec['best']}%" if rec else "Belum ada skor", mono=bool(rec)),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                wrap=True,
                            ),
                            green_button("Lihat sertifikat ❯", lambda e, k=l["key"]: on_view_cert(k))
                            if earned
                            else dark_button("Ikut quiz ❯", lambda e, k=l["key"]: on_quiz(k)),
                        ],
                        spacing=12,
                    ),
                )
            )
        disp_owner = (user.get("full_name") or "").strip() or user["username"]
        body = [
            ft.Text(f"Sertifikat milik {disp_owner}", size=18, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
            ft.ResponsiveRow(cards, spacing=16, run_spacing=16),
        ]

    return ft.Column(
        [
            page_banner("Sertifikat", "Bukti kelulusan quiz dengan kode verifikasi unik.", mobile),
            ft.Container(padding=page_pad(page, mobile), content=ft.Column([*body, verify_card], spacing=16)),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def get_certificate_detail_view(page: ft.Page, user, lang_key: str, mobile: bool, on_back):
    cert = quiz_service.certificate(user["username"], lang_key) if user else None
    if not cert:
        return ft.Container(
            padding=page_pad(page, mobile, max_width=860),
            content=ft.Column(
                [
                    ft.Text("Sertifikat belum tersedia. Lulus quiz terlebih dahulu.", size=16, color=ft.colors.ON_SURFACE),
                    dark_button("❮ Kembali", lambda e: on_back()),
                ],
                spacing=12,
            ),
        )

    def copy(e):
        page.set_clipboard(cert["id"])
        page.show_snack("Kode verifikasi disalin.")

    sheet = ft.Container(
        bgcolor=ft.colors.SURFACE,
        border=ft.border.all(1, ft.colors.OUTLINE),
        border_radius=12,
        padding=ft.padding.symmetric(vertical=32, horizontal=20 if mobile else 48),
        content=ft.Column(
            [
                ft.Container(
                    width=48,
                    height=48,
                    border_radius=12,
                    bgcolor=ft.colors.SURFACE_VARIANT,
                    border=ft.border.all(1, ft.colors.OUTLINE),
                    alignment=ft.alignment.center,
                    content=ft.Icon(ft.icons.WORKSPACE_PREMIUM_OUTLINED, size=24, color=ft.colors.ON_SURFACE),
                ),
                ft.Text(
                    "Sertifikat Kelulusan",
                    size=24 if not mobile else 20,
                    weight=ft.FontWeight.W_700,
                    color=ft.colors.ON_SURFACE,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text("Platform Belajar UG-Stack", size=13, color=ft.colors.ON_SURFACE_VARIANT),
                ft.Divider(height=24, color=ft.colors.OUTLINE),
                ft.Text("Diberikan kepada", size=13, color=ft.colors.ON_SURFACE_VARIANT),
                ft.Text(
                    (user.get("full_name") or "").strip() or cert["username"],
                    size=32 if not mobile else 24,
                    weight=ft.FontWeight.W_700,
                    color=ft.colors.ON_SURFACE,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    f"telah lulus quiz {cert['lang']} dengan nilai {cert['score']}%",
                    size=16,
                    color=ft.colors.ON_SURFACE,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(f"Tanggal: {cert['date']}", size=13, font_family="monospace", color=ft.colors.ON_SURFACE_VARIANT),
                ft.Container(height=8),
                ft.Container(
                    bgcolor=ft.colors.SURFACE_VARIANT,
                    border=ft.border.all(1, ft.colors.OUTLINE),
                    border_radius=6,
                    padding=ft.padding.symmetric(horizontal=12, vertical=8),
                    content=ft.Text(
                        f"Kode verifikasi: {cert['id']}",
                        size=13,
                        font_family="monospace",
                        weight=ft.FontWeight.W_600,
                        color=ft.colors.ON_SURFACE,
                        selectable=True,
                    ),
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        ),
    )
    return ft.Column(
        [
            page_banner(f"Sertifikat {cert['lang']}", "", mobile),
            ft.Container(
                padding=page_pad(page, mobile, max_width=860),
                content=ft.Column(
                    [
                        sheet,
                        ft.Row(
                            [green_button("Salin kode verifikasi", copy), dark_button("❮ Semua sertifikat", lambda e: on_back())],
                            wrap=True,
                            spacing=12,
                        ),
                        ft.Text(
                            "Kode ini dapat diperiksa di halaman Sertifikat (kolom Verifikasi).",
                            size=12,
                            color=ft.colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    spacing=16,
                ),
            ),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
