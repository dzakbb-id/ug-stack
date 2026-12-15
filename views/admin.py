import threading

import flet as ft

from components.dashboard_theme import (
    BG_CARD,
    BG_CARD_ALT,
    BG_MAIN,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    activity_trend_card,
    categories_donut_card,
    glass_card,
    kpi_glow_card,
    sidebar_nav_btn,
    sidebar_shell,
    top_bar,
    user_avatar_badge,
)
from components.i18n_ui import translate_tree
from components.ui import ANIM_NORMAL, GREEN, card, chip, dark_button, green_button, keycap, page_banner, pad, page_pad, section_heading
from content.languages import LANGS
from services import audit, auth, backup, csv_io, quiz_admin, reports, settings
from services.roles import ROLES, is_admin
from views.auth_view import open_change_avatar

TABS = [
    ("ringkasan", "Ringkasan"),
    ("laporan", "Progres Mahasiswa & Dosen"),
    ("pengguna", "Pengguna"),
    ("akun", "Buat Akun"),
    ("soal", "Soal Quiz"),
    ("log", "Log Aktivitas"),
    ("data", "Data (Cadangan/CSV)"),
]
_TAB_ICONS = {
    "ringkasan": ft.icons.DASHBOARD_OUTLINED,
    "laporan": ft.icons.INSIGHTS_ROUNDED,
    "pengguna": ft.icons.GROUP_OUTLINED,
    "akun": ft.icons.PERSON_ADD_OUTLINED,
    "soal": ft.icons.QUIZ_OUTLINED,
    "log": ft.icons.HISTORY_ROUNDED,
    "data": ft.icons.STORAGE_ROUNDED,
}
DOSEN_TABS = ("laporan", "soal")


def allowed_tabs(user: dict) -> list:
    return [k for k, _ in TABS] if is_admin(user) else list(DOSEN_TABS)


def get_admin_view(page: ft.Page, user: dict, tab: str, mobile: bool, on_tab, on_dashboard):
    allowed = allowed_tabs(user)
    if tab not in allowed:
        tab = allowed[0]
    builders = {
        "ringkasan": _tab_overview,
        "laporan": _tab_report,
        "pengguna": _tab_users,
        "akun": _tab_accounts,
        "soal": _tab_questions,
        "log": _tab_logs,
        "data": _tab_data,
    }
    body = builders[tab](page, user, mobile, lambda: on_tab(tab))
    title = "Panel Admin" if is_admin(user) else "Panel Dosen"
    sub = (
        "Pantau progres mahasiswa & dosen; kelola akun, soal quiz, log aktivitas, dan data."
        if is_admin(user)
        else "Pantau progres mahasiswa & dosen serta kelola soal quiz."
    )

    nav_buttons = [
        sidebar_nav_btn(label, key == tab, lambda e, k=key: on_tab(k), icon=_TAB_ICONS.get(key))
        for key, label in TABS
        if key in allowed
    ]
    nav_buttons.append(sidebar_nav_btn("Daftar Modul", False, lambda e: on_dashboard(), icon=ft.icons.MENU_BOOK_OUTLINED))

    def on_avatar():
        open_change_avatar(page, user, on_done=lambda: on_tab(tab))

    sidebar = sidebar_shell(
        brand_title=title,
        nav_buttons=nav_buttons,
        user=user,
        profile_actions=[
            dark_button("❮ Dasbor", lambda e: on_dashboard()),
        ],
        on_avatar_click=on_avatar,
    )
    main_panel = ft.Container(
        col={"xs": 12, "md": 9, "lg": 9},
        content=ft.Column(
            [
                top_bar(
                    title,
                    sub,
                    right_controls=[
                        user_avatar_badge(user.get("username", ""), user.get("avatar", ""), size=36, on_click=lambda e: on_avatar()),
                        dark_button("❮ Dasbor", lambda e: on_dashboard()),
                    ],
                ),
                body,
            ],
            spacing=16,
        ),
    )
    return ft.Container(
        bgcolor=BG_MAIN,
        padding=page_pad(page, mobile, vertical=24, max_width=1240),
        content=ft.ResponsiveRow([sidebar, main_panel], spacing=20, run_spacing=16),
    )


def _dark_heading(text: str) -> ft.Text:
    return ft.Text(text, size=18, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)


def _dark_outlined_btn(text: str, on_click, disabled: bool = False, icon: str = None) -> ft.OutlinedButton:
    return ft.OutlinedButton(
        text,
        icon=icon,
        disabled=disabled,
        style=ft.ButtonStyle(
            color=TEXT_PRIMARY if not disabled else TEXT_MUTED,
            side=ft.BorderSide(1, BORDER_SUBTLE),
            shape=ft.RoundedRectangleBorder(radius=8),
            padding=ft.padding.symmetric(horizontal=12, vertical=8),
        ),
        on_click=on_click,
    )


def _dialog(page, title, content, actions):
    page.dialog = ft.AlertDialog(
        modal=True,
        shape=ft.RoundedRectangleBorder(radius=12),
        title=ft.Text(title, size=18, weight=ft.FontWeight.W_600),
        content=content,
        actions=actions,
    )
    page.dialog.open = True
    translate_tree(page.dialog, getattr(page, "_ug_lang", "id"))
    page.update()


def _close(page):
    page.dialog.open = False
    page.update()


def _tab_overview(page, user, mobile, refresh):
    st = reports.system_stats(user)
    all_rows = reports.progress_overview(user)
    mhs_rows = [r for r in all_rows if r["role"] == "mahasiswa"]
    dsn_rows = [r for r in all_rows if r["role"] == "dosen"]
    avg_mhs = sum(r["percent"] for r in mhs_rows) / len(mhs_rows) if mhs_rows else 0.0
    avg_dsn = sum(r["percent"] for r in dsn_rows) / len(dsn_rows) if dsn_rows else 0.0

    cards = [
        kpi_glow_card("Total modul", str(st["modules"]), ft.icons.MENU_BOOK_OUTLINED, None, "Katalog materi"),
        kpi_glow_card(
            "Total mahasiswa",
            str(st["users"]["mahasiswa"]),
            ft.icons.GROUPS_OUTLINED,
            None,
            f"Rata-rata Mahasiswa: {avg_mhs:.0f}%",
        ),
        kpi_glow_card(
            "Total dosen",
            str(st["users"]["dosen"]),
            ft.icons.SCHOOL_OUTLINED,
            None,
            f"Rata-rata Dosen: {avg_dsn:.0f}%",
        ),
        kpi_glow_card("Soal kustom", str(st["custom_questions"]), ft.icons.QUIZ_OUTLINED, None, f"Admin: {st['users']['admin']}"),
        kpi_glow_card("Percobaan quiz", str(st["quiz_attempts"]), ft.icons.INSIGHTS_ROUNDED, None, "Total pengerjaan"),
        kpi_glow_card("Sertifikat terbit", str(st["certificates"]), ft.icons.WORKSPACE_PREMIUM_OUTLINED, None, "Sertifikat aktif"),
    ]

    prog_preview = ft.Column(
        [
            ft.Row(
                [
                    ft.Text("Ringkasan Progres Mahasiswa", size=12, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                    ft.Text(f"{avg_mhs:.0f}%", size=12, font_family="monospace", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.ProgressBar(value=avg_mhs / 100, color=ft.colors.PRIMARY, bgcolor=BORDER_SUBTLE, height=4),
            ft.Row(
                [
                    ft.Text("Ringkasan Progres Dosen", size=12, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                    ft.Text(f"{avg_dsn:.0f}%", size=12, font_family="monospace", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.ProgressBar(value=avg_dsn / 100, color=TEXT_MUTED, bgcolor=BORDER_SUBTLE, height=4),
        ],
        spacing=8,
    )

    bottom_analytics = ft.ResponsiveRow(
        [
            activity_trend_card(extra_bottom=prog_preview, col={"xs": 12, "lg": 8}),
            categories_donut_card(st["modules"], col={"xs": 12, "lg": 4}),
        ],
        spacing=16,
        run_spacing=16,
    )

    return ft.Column(
        [
            ft.ResponsiveRow(cards, spacing=16, run_spacing=16),
            bottom_analytics,
            glass_card(
                ft.Column(
                    [
                        ft.Text("Login admin", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                        ft.Text(
                            "Admin hanya masuk dengan kode 16 karakter yang berganti setiap 60 detik (tools/admin_generator.html). "
                            "Tidak ada tombol admin di halaman login.",
                            size=13,
                            color=TEXT_MUTED,
                        ),
                    ],
                    spacing=4,
                )
            ),
        ],
        spacing=16,
    )


def _tab_report(page, user, mobile, refresh):
    st = {"kw": "", "role": "semua", "sort": "persen", "desc": True}
    list_box = ft.Column(spacing=12)
    summary_row = ft.ResponsiveRow(spacing=12, run_spacing=12)
    count = ft.Text("", size=13, color=TEXT_MUTED)
    base_rows = reports.progress_overview(user)
    all_mhs = [r for r in base_rows if r["role"] == "mahasiswa"]
    all_dsn = [r for r in base_rows if r["role"] == "dosen"]
    avg_mhs = sum(r["percent"] for r in all_mhs) / len(all_mhs) if all_mhs else 0.0
    avg_dsn = sum(r["percent"] for r in all_dsn) / len(all_dsn) if all_dsn else 0.0
    summary_row.controls = [
        glass_card(
            ft.Column(
                [
                    ft.Text("Ringkasan Progres Mahasiswa", weight=ft.FontWeight.W_600, size=14, color=TEXT_PRIMARY),
                    ft.Text(f"{len(all_mhs)} mahasiswa  •  rata-rata progres {avg_mhs:.0f}%", size=13, color=TEXT_MUTED),
                    ft.ProgressBar(value=avg_mhs / 100, color=ft.colors.PRIMARY, bgcolor=BORDER_SUBTLE, height=4),
                ],
                spacing=8,
            ),
            col={"xs": 12, "md": 6},
            padding=16,
        ),
        glass_card(
            ft.Column(
                [
                    ft.Text("Ringkasan Progres Dosen", weight=ft.FontWeight.W_600, size=14, color=TEXT_PRIMARY),
                    ft.Text(f"{len(all_dsn)} dosen  •  rata-rata progres {avg_dsn:.0f}%", size=13, color=TEXT_MUTED),
                    ft.ProgressBar(value=avg_dsn / 100, color=TEXT_MUTED, bgcolor=BORDER_SUBTLE, height=4),
                ],
                spacing=8,
            ),
            col={"xs": 12, "md": 6},
            padding=16,
        ),
    ]

    def load(update=True):
        kw = (st["kw"] or "").strip().lower()
        rf = (st["role"] or "semua").strip().lower()
        filtered = []
        for r in base_rows:
            if rf in ("mahasiswa", "dosen") and r["role"] != rf:
                continue
            if (
                kw
                and kw not in r["username"].lower()
                and kw not in (r.get("npm") or "").lower()
                and kw not in (r.get("full_name") or "").lower()
                and kw not in r["role"].lower()
            ):
                continue
            filtered.append(r)
        sort_fn = reports.SORT_KEYS.get(st["sort"], reports.SORT_KEYS["persen"])
        rows = reports.algorithms.merge_sort(filtered, key=sort_fn, descending=st["desc"])
        cards = []
        for r in rows[:50]:
            is_dsn = r["role"] == "dosen"
            role_badge = chip("Dosen") if is_dsn else chip("Mahasiswa")
            disp_name = (
                f"{r['full_name']} ({r['username']})"
                if r.get("full_name") and r["full_name"].lower() != r["username"].lower()
                else (r.get("full_name") or r["username"])
            )
            badges = [
                user_avatar_badge(r.get("full_name") or r["username"], r.get("avatar", ""), size=32),
                ft.Text(disp_name, size=15, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                role_badge,
            ]
            if r.get("npm"):
                badges.append(keycap(r["npm"]))
            badges.append(keycap(f"{r['percent']:.0f}%"))

            metrics = [
                ft.Text(f"{r['done']}/{r['total']} modul", size=12, font_family="monospace", color=TEXT_MUTED),
                ft.Text(f"{r['passed']} sertifikat", size=12, color=TEXT_MUTED),
                ft.Text(f"Skor rata-rata {r['avg_best']:.0f}%", size=12, color=TEXT_MUTED),
            ]
            if is_dsn or r["modules_managed"] or r["questions_added"]:
                metrics.extend(
                    [
                        ft.Text(f"{r['modules_managed']} aksi modul", size=12, color=TEXT_MUTED),
                        ft.Text(f"{r['questions_added']} aksi soal", size=12, color=TEXT_MUTED),
                        ft.Text(f"{r['total_actions']} aktivitas", size=12, color=TEXT_MUTED),
                    ]
                )

            cards.append(
                glass_card(
                    ft.Column(
                        [
                            ft.Row(badges, wrap=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                            ft.ProgressBar(
                                value=r["percent"] / 100,
                                color=ft.colors.PRIMARY if not is_dsn else TEXT_MUTED,
                                bgcolor=BORDER_SUBTLE,
                                height=4,
                            ),
                            ft.Row(metrics, wrap=True, spacing=16),
                        ],
                        spacing=8,
                    ),
                    padding=16,
                    hoverable=True,
                )
            )
        list_box.controls = cards or [ft.Text("Belum ada pengguna yang cocok.", size=13, color=TEXT_MUTED)]
        mhs_cnt = sum(1 for r in rows if r["role"] == "mahasiswa")
        dsn_cnt = sum(1 for r in rows if r["role"] == "dosen")
        count.value = f"{mhs_cnt} mahasiswa  •  {dsn_cnt} dosen"
        if update:
            cur_l = getattr(page, "_ug_lang", "id")
            translate_tree(list_box, cur_l)
            translate_tree(count, cur_l)
            page.update()

    def on_filter(e):
        st["kw"] = e.control.value or ""
        load()

    def on_role(e):
        st["role"] = e.control.value or "semua"
        load()

    def on_sort(e):
        st["sort"] = e.control.value or "persen"
        load()

    def on_order(e):
        st["desc"] = not st["desc"]
        order_btn.icon = ft.icons.ARROW_DOWNWARD if st["desc"] else ft.icons.ARROW_UPWARD
        load()

    order_btn = ft.IconButton(ft.icons.ARROW_DOWNWARD, icon_size=18, icon_color=TEXT_PRIMARY, tooltip="Naik / turun", on_click=on_order)
    toolbar = ft.ResponsiveRow(
        [
            ft.TextField(
                hint_text="Cari nama / NPM...",
                prefix_icon=ft.icons.SEARCH,
                on_change=on_filter,
                bgcolor=BG_CARD,
                color=TEXT_PRIMARY,
                border_color=BORDER_SUBTLE,
                border_radius=8,
                col={"xs": 12, "md": 4},
            ),
            ft.Dropdown(
                label="Peran",
                value="semua",
                on_change=on_role,
                bgcolor=BG_CARD,
                color=TEXT_PRIMARY,
                border_color=BORDER_SUBTLE,
                border_radius=8,
                col={"xs": 6, "md": 3},
                options=[
                    ft.dropdown.Option(key="semua", text="Semua"),
                    ft.dropdown.Option(key="mahasiswa", text="Mahasiswa"),
                    ft.dropdown.Option(key="dosen", text="Dosen"),
                ],
            ),
            ft.Dropdown(
                label="Urutkan",
                value="persen",
                on_change=on_sort,
                bgcolor=BG_CARD,
                color=TEXT_PRIMARY,
                border_color=BORDER_SUBTLE,
                border_radius=8,
                col={"xs": 4, "md": 3},
                options=[
                    ft.dropdown.Option(key="persen", text="Progres"),
                    ft.dropdown.Option(key="nama", text="Nama"),
                    ft.dropdown.Option(key="sertifikat", text="Sertifikat"),
                    ft.dropdown.Option(key="nilai", text="Skor"),
                ],
            ),
            ft.Container(order_btn, col={"xs": 2, "md": 2}),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    load(update=False)
    return ft.Column([_dark_heading("Progres Mahasiswa & Dosen"), summary_row, toolbar, count, list_box], spacing=12)


def _tab_users(page, user, mobile, refresh):
    def on_toggle_registration(e):
        ok, msg = settings.set_registration_open(user, e.control.value)
        page.show_snack(msg)
        refresh()

    reg_switch = ft.Switch(
        label="Pendaftaran mandiri dibuka (mahasiswa boleh mendaftar sendiri)",
        value=settings.registration_open(),
        active_color=ft.colors.PRIMARY,
        on_change=on_toggle_registration,
    )

    def confirm_clear_non_admin(e):
        def go(e2):
            ok, msg = auth.clear_non_admin_users(user)
            _close(page)
            page.show_snack(msg)
            refresh()

        _dialog(
            page,
            "Hapus semua selain admin?",
            ft.Text("Semua akun mahasiswa dan dosen beserta progres, skor, dan sesinya akan dihapus permanen. Akun admin tetap aman."),
            [
                ft.TextButton("Batal", on_click=lambda e2: _close(page)),
                ft.ElevatedButton("Hapus", bgcolor=ft.colors.ERROR, color=ft.colors.WHITE, on_click=go),
            ],
        )

    all_users = auth.list_users(user)
    table_rows = [
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text(str(idx), size=12, font_family="monospace", color=TEXT_MUTED)),
                ft.DataCell(ft.Text(u.get("full_name") or "-", size=13, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                ft.DataCell(ft.Text(u.get("npm") or "-", size=12, font_family="monospace", color=TEXT_PRIMARY)),
                ft.DataCell(ft.Text(u["username"], size=13, color=TEXT_MUTED)),
                ft.DataCell(ft.Text(u.get("email") or "-", size=12, color=TEXT_MUTED)),
                ft.DataCell(ft.Text(u["role"], size=12, color=TEXT_PRIMARY)),
                ft.DataCell(ft.Text(u["created_at"], size=12, font_family="monospace", color=TEXT_MUTED)),
            ]
        )
        for idx, u in enumerate(all_users, 1)
    ]
    user_table = glass_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("Tabel Data Pengguna", size=15, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                        _dark_outlined_btn(
                            "Hapus Semua Selain Admin",
                            confirm_clear_non_admin,
                            icon=ft.icons.DELETE_SWEEP_OUTLINED,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                ),
                ft.Row(
                    [
                        ft.DataTable(
                            heading_row_color=BG_CARD_ALT,
                            border=ft.border.all(1, BORDER_SUBTLE),
                            border_radius=8,
                            column_spacing=20,
                            columns=[
                                ft.DataColumn(ft.Text("#", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                                ft.DataColumn(ft.Text("Nama Lengkap", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                                ft.DataColumn(ft.Text("NPM", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                                ft.DataColumn(ft.Text("Username", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                                ft.DataColumn(ft.Text("Email", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                                ft.DataColumn(ft.Text("Peran", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                                ft.DataColumn(ft.Text("Terdaftar Pada", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)),
                            ],
                            rows=table_rows,
                        )
                    ],
                    scroll=ft.ScrollMode.AUTO,
                ),
            ],
            spacing=12,
        ),
        padding=16,
    )

    rows = []
    for u in all_users:
        name = u["username"]
        cur_u_email = u.get("email", "")

        def reset(e, name=name):
            tf = ft.TextField(
                label="Password sementara (kosongkan = acak)",
                password=True,
                can_reveal_password=True,
                color=ft.colors.ON_SURFACE,
                border_radius=8,
            )
            err = ft.Text("", color=ft.colors.ERROR, size=13)

            def go(e2):
                temp = tf.value.strip() or auth.generate_password()
                ok, msg = auth.reset_password(user, name, temp)
                if ok:
                    _close(page)
                    page.set_clipboard(temp)
                    page.show_snack(f"{msg} Password sementara: {temp} (disalin ke clipboard)")
                else:
                    err.value = msg
                    translate_tree(page.dialog, getattr(page, "_ug_lang", "id"))
                    page.update()

            _dialog(
                page,
                f"Reset password {name}",
                ft.Column([tf, err], tight=True, spacing=12),
                [ft.TextButton("Batal", on_click=lambda e2: _close(page)), green_button("Atur ulang", go)],
            )

        def edit_email(e, name=name, init_e=cur_u_email):
            ef = ft.TextField(
                label="Alamat email pengguna",
                value=init_e,
                keyboard_type=ft.KeyboardType.EMAIL,
                color=ft.colors.ON_SURFACE,
                border_radius=8,
            )
            err = ft.Text("", color=ft.colors.ERROR, size=13)

            def go(e2):
                ok, msg = auth.set_email(name, ef.value or "", actor=user)
                if ok:
                    _close(page)
                    page.show_snack(msg)
                    refresh()
                else:
                    err.value = msg
                    translate_tree(page.dialog, getattr(page, "_ug_lang", "id"))
                    page.update()

            _dialog(
                page,
                f"Atur email {name}",
                ft.Column([ef, err], tight=True, spacing=12),
                [ft.TextButton("Batal", on_click=lambda e2: _close(page)), green_button("Simpan", go)],
            )

        def change_role(e, name=name):
            ok, msg = auth.set_role(user, name, e.control.value)
            page.show_snack(msg)
            refresh()

        def delete(e, name=name):
            def go(e2):
                ok, msg = auth.delete_user(user, name)
                _close(page)
                page.show_snack(msg)
                refresh()

            _dialog(
                page,
                "Hapus pengguna?",
                ft.Text(f"Akun {name} beserta progres, skor, dan langganannya dihapus permanen."),
                [
                    ft.TextButton("Batal", on_click=lambda e2: _close(page)),
                    ft.ElevatedButton("Hapus", bgcolor=ft.colors.ERROR, color=ft.colors.WHITE, on_click=go),
                ],
            )

        is_self = name.lower() == user["username"].lower()
        disp_user = (
            f"{u['full_name']} ({name})"
            if u.get("full_name") and u["full_name"].lower() != name.lower()
            else (u.get("full_name") or name)
        )
        rows.append(
            glass_card(
                ft.Column(
                    [
                        ft.Row(
                            [
                                user_avatar_badge(u.get("full_name") or name, u.get("avatar", ""), size=32),
                                ft.Text(disp_user, size=15, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                                chip(u["role"].upper()),
                                *([keycap(u["npm"])] if u.get("npm") else []),
                                *([chip(cur_u_email)] if cur_u_email else []),
                                *([chip("wajib ganti password")] if u["must_change"] else []),
                                ft.Text(f"sejak {u['created_at']}", size=12, color=TEXT_MUTED),
                            ],
                            wrap=True,
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Row(
                            [
                                ft.Dropdown(
                                    label="Peran",
                                    value=u["role"],
                                    width=168,
                                    bgcolor=BG_CARD_ALT,
                                    color=TEXT_PRIMARY,
                                    border_color=BORDER_SUBTLE,
                                    border_radius=8,
                                    on_change=change_role,
                                    options=[ft.dropdown.Option(r, r) for r in ROLES],
                                ),
                                *(
                                    [_dark_outlined_btn("Atur email", edit_email, icon=ft.icons.ALTERNATE_EMAIL)]
                                    if u["role"] != "admin"
                                    else []
                                ),
                                _dark_outlined_btn("Atur ulang password", reset),
                                _dark_outlined_btn("Hapus", delete, disabled=is_self),
                            ],
                            wrap=True,
                            spacing=8,
                            run_spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                    spacing=12,
                ),
                padding=16,
            )
        )

    smtp_cfg = settings.get_smtp_config()
    smtp_host_tf = ft.TextField(
        label="Host SMTP",
        value=smtp_cfg.get("smtp_host", "smtp.gmail.com"),
        hint_text="smtp.gmail.com",
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        col={"xs": 12, "md": 3},
    )
    smtp_port_tf = ft.TextField(
        label="Port SMTP (465 SSL / 587 TLS)",
        value=str(smtp_cfg.get("smtp_port", 465)),
        keyboard_type=ft.KeyboardType.NUMBER,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        col={"xs": 12, "md": 2},
    )
    smtp_user_tf = ft.TextField(
        label="Email pengirim SMTP",
        value=smtp_cfg.get("smtp_user", ""),
        hint_text="noreply@kampus.ac.id",
        keyboard_type=ft.KeyboardType.EMAIL,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        col={"xs": 12, "md": 4},
    )
    smtp_pass_tf = ft.TextField(
        label="App Password SMTP",
        value="",
        hint_text="Tersimpan (kosongkan jika tidak diubah)"
        if smtp_cfg.get("has_saved_password")
        else "Masukkan App Password SMTP",
        password=True,
        can_reveal_password=True,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        col={"xs": 12, "md": 3},
    )
    smtp_status = ft.Text("", size=12, color=TEXT_MUTED)
    smtp_state = {"testing": False}
    test_smtp_btn = _dark_outlined_btn("Tes SMTP", None, icon=ft.icons.VERIFIED_OUTLINED)

    def save_smtp(e=None):
        ok_s, msg_s = settings.set_smtp_config(
            user,
            smtp_user_tf.value or "",
            smtp_pass_tf.value or "",
            smtp_host=smtp_host_tf.value or "",
            smtp_port=smtp_port_tf.value or "",
        )
        page.show_snack(msg_s)
        if ok_s:
            refresh()
        else:
            smtp_status.value = msg_s
            smtp_status.color = ft.colors.ERROR
            translate_tree(smtp_status, getattr(page, "_ug_lang", "id"))
            try:
                if getattr(smtp_status, "page", None):
                    smtp_status.update()
            except Exception:
                pass

    def test_smtp(e=None):
        if smtp_state["testing"]:
            return
        smtp_state["testing"] = True
        test_smtp_btn.disabled = True
        smtp_status.value = "Menguji koneksi SMTP..."
        smtp_status.color = TEXT_MUTED
        cur_lang = getattr(page, "_ug_lang", "id")
        translate_tree(smtp_status, cur_lang)
        try:
            if getattr(smtp_status, "page", None):
                smtp_status.update()
                test_smtp_btn.update()
        except Exception:
            pass

        def _finish(ok_t, msg_t):
            smtp_state["testing"] = False
            test_smtp_btn.disabled = False
            smtp_status.value = msg_t
            smtp_status.color = GREEN if ok_t else ft.colors.ERROR
            translate_tree(smtp_status, getattr(page, "_ug_lang", "id"))
            try:
                if getattr(smtp_status, "page", None):
                    smtp_status.update()
                if getattr(test_smtp_btn, "page", None):
                    test_smtp_btn.update()
            except Exception:
                pass

        if isinstance(page, ft.Page):
            def _worker():
                ok_t, msg_t = auth.test_smtp_connection(user)
                _finish(ok_t, msg_t)

            threading.Thread(target=_worker, daemon=True).start()
        else:
            ok_t, msg_t = auth.test_smtp_connection(user)
            _finish(ok_t, msg_t)

    test_smtp_btn.on_click = test_smtp
    smtp_badge = chip("SMTP aktif" if smtp_cfg.get("configured") else "SMTP belum dikonfigurasi")

    smtp_section = glass_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Row(
                            [
                                ft.Icon(ft.icons.MARK_EMAIL_READ_OUTLINED, size=18, color=TEXT_MUTED),
                                ft.Text("Pengiriman OTP Email (SMTP)", size=15, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                            ],
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        smtp_badge,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                    spacing=8,
                ),
                ft.Text(
                    "Digunakan untuk mengirim kode OTP 6 digit (batas waktu 5 menit) saat mahasiswa atau dosen memilih Lupa Password.",
                    size=12,
                    color=TEXT_MUTED,
                ),
                ft.ResponsiveRow(
                    [
                        smtp_host_tf,
                        smtp_port_tf,
                        smtp_user_tf,
                        smtp_pass_tf,
                    ],
                    spacing=8,
                    run_spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(
                    [
                        green_button("Simpan SMTP", save_smtp),
                        test_smtp_btn,
                        smtp_status,
                    ],
                    wrap=True,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=8,
        ),
        padding=16,
    )

    return ft.Column(
        [
            _dark_heading("Pengaturan"),
            glass_card(reg_switch, padding=16),
            smtp_section,
            user_table,
            _dark_heading(f"Daftar akun ({len(rows)})"),
            *rows,
        ],
        spacing=12,
    )


def _tab_accounts(page, user, mobile, refresh):
    username = ft.TextField(
        label="Username (4-20 huruf/angka/_)",
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
    )
    role = ft.Dropdown(
        label="Peran",
        value="mahasiswa",
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        options=[ft.dropdown.Option(r, r) for r in ROLES],
    )
    email_tf = ft.TextField(
        label="Alamat email pengguna (opsional, untuk OTP lupa password)",
        keyboard_type=ft.KeyboardType.EMAIL,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
    )
    password = ft.TextField(
        label="Password sementara (kosongkan = dibuat otomatis)",
        password=True,
        can_reveal_password=True,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
    )
    err = ft.Text("", color=ft.colors.ERROR, size=13)
    result = ft.Column(spacing=8)

    def create(e):
        ok, msg, pw = auth.create_user(user, username.value, role.value, password.value, email=email_tf.value)
        if not ok:
            err.value = msg
            result.controls = []
            translate_tree(err, getattr(page, "_ug_lang", "id"))
            page.update()
            return
        err.value = ""
        line = f"Username: {username.value.strip()}  |  Peran: {role.value}  |  Password sementara: {pw}"

        def copy(e2):
            page.set_clipboard(line)
            page.show_snack("Data akun disalin.")

        result.controls = [
            glass_card(
                ft.Column(
                    [
                        ft.Text(msg, size=13, color=GREEN),
                        ft.Text(line, size=13, font_family="monospace", selectable=True, color=TEXT_PRIMARY, weight=ft.FontWeight.W_600),
                        ft.Row([_dark_outlined_btn("Salin", copy)]),
                        ft.Text("Pengguna wajib mengganti password ini saat pertama login.", size=12, color=TEXT_MUTED),
                    ],
                    spacing=8,
                ),
                padding=16,
            )
        ]
        username.value = ""
        email_tf.value = ""
        password.value = ""
        translate_tree(result, getattr(page, "_ug_lang", "id"))
        page.update()

    batch = ft.TextField(
        label="Tempel CSV: kolom username, role (opsional), email (opsional)",
        hint_text="username,role,email\nmhs_001,mahasiswa,mhs001@student.gunadarma.ac.id\ndosen_01,dosen,dosen01@staff.gunadarma.ac.id",
        multiline=True,
        min_lines=5,
        max_lines=10,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
    )
    batch_result = ft.Column(spacing=8)

    def import_batch(e):
        ok, msg, rep = auth.import_users_csv(user, batch.value)
        if not ok:
            batch_result.controls = [ft.Text(msg, size=13, color=ft.colors.ERROR)]
            translate_tree(batch_result, getattr(page, "_ug_lang", "id"))
            page.update()
            return
        lines = [f"{n},{r},{p}" for n, r, p in rep["created"]]

        def copy_all(e2):
            page.set_clipboard("username,role,password_sementara\n" + "\n".join(lines))
            page.show_snack("Daftar akun dan password sementara disalin.")

        batch_result.controls = [
            ft.Text(msg, size=13, color=GREEN),
            *(
                [
                    ft.Container(
                        padding=12,
                        bgcolor=BG_CARD_ALT,
                        border=ft.border.all(1, BORDER_SUBTLE),
                        border_radius=8,
                        content=ft.Text("\n".join(lines), size=12, font_family="monospace", selectable=True, color=TEXT_PRIMARY),
                    ),
                    ft.Row([green_button("Salin semua (CSV)", copy_all)]),
                    ft.Text("Simpan daftar ini sekarang: password sementara tidak ditampilkan lagi.", size=12, color=TEXT_MUTED),
                ]
                if lines
                else []
            ),
            *[ft.Text(f"Baris {n}: {why}", size=12, color=ft.colors.ERROR) for n, why in rep["skipped"][:10]],
        ]
        translate_tree(batch_result, getattr(page, "_ug_lang", "id"))
        page.update()

    return ft.Column(
        [
            _dark_heading("Buat satu akun"),
            glass_card(ft.Column([username, role, email_tf, password, err, green_button("Buat akun", create)], spacing=12)),
            result,
            _dark_heading("Buat banyak akun sekaligus (CSV)"),
            glass_card(
                ft.Column(
                    [
                        ft.Text(
                            "Cocok untuk satu kelas: password sementara dibuat otomatis untuk setiap akun (maks. 100 per impor).",
                            size=13,
                            color=TEXT_MUTED,
                        ),
                        batch,
                        green_button("Buat akun massal", import_batch),
                        batch_result,
                    ],
                    spacing=12,
                )
            ),
        ],
        spacing=12,
    )


def _tab_questions(page, user, mobile, refresh):
    lang_dd = ft.Dropdown(
        label="Bahasa",
        value="python",
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        options=[ft.dropdown.Option(key=l["key"], text=l["name"]) for l in LANGS],
    )
    q = ft.TextField(
        label="Pertanyaan",
        multiline=True,
        min_lines=2,
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
    )
    opts = [
        ft.TextField(label=f"Opsi {c}", bgcolor=BG_CARD_ALT, color=TEXT_PRIMARY, border_color=BORDER_SUBTLE, border_radius=8)
        for c in "ABCD"
    ]
    correct = ft.Dropdown(
        label="Jawaban benar",
        value="0",
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
        options=[ft.dropdown.Option(key=str(i), text=c) for i, c in enumerate("ABCD")],
    )
    explain = ft.TextField(
        label="Penjelasan jawaban",
        bgcolor=BG_CARD_ALT,
        color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        border_radius=8,
    )
    err = ft.Text("", color=ft.colors.ERROR, size=13)

    def add(e):
        ok, msg = quiz_admin.add_question(
            user,
            lang_dd.value,
            {"q": q.value, "options": [o.value for o in opts], "answer": correct.value, "explain": explain.value},
        )
        if ok:
            page.show_snack(msg)
            refresh()
        else:
            err.value = msg
            translate_tree(err, getattr(page, "_ug_lang", "id"))
            page.update()

    custom = quiz_admin.list_custom()
    items = []
    for c in custom:
        def delete(e, c=c):
            ok, msg = quiz_admin.delete_question(user, c["lang"], c["id"])
            page.show_snack(msg)
            refresh()

        items.append(
            glass_card(
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(f"[{c['lang']}] {c['q']}", size=13, color=TEXT_PRIMARY),
                                ft.Text(f"Jawaban: {'ABCD'[c['answer']]}", size=11, font_family="monospace", color=TEXT_MUTED),
                            ],
                            spacing=4,
                            expand=True,
                        ),
                        ft.IconButton(ft.icons.DELETE_OUTLINE, icon_size=18, icon_color=ft.colors.ERROR, on_click=delete, tooltip="Hapus"),
                    ]
                ),
                padding=12,
            )
        )
    return ft.Column(
        [
            _dark_heading("Tambah soal quiz"),
            glass_card(ft.Column([lang_dd, q, *opts, correct, explain, err, green_button("Tambah soal", add)], spacing=12)),
            _dark_heading(f"Soal kustom ({len(custom)})"),
            *(items or [ft.Text("Belum ada soal kustom. Soal bawaan tetap dipakai.", size=13, color=TEXT_MUTED)]),
        ],
        spacing=12,
    )


def _tab_logs(page, user, mobile, refresh):
    st = {"page": 1, "kw": ""}
    list_box = ft.Column(spacing=8)
    info = ft.Text("", size=12, font_family="monospace", color=TEXT_MUTED)
    prev_btn = _dark_outlined_btn("❮ Sebelumnya", None)
    next_btn = _dark_outlined_btn("Berikutnya ❯", None)

    def load(update=True):
        entries, pages, total = audit.list_logs(st["page"], 10, st["kw"])
        st["page"] = min(st["page"], pages)
        list_box.controls = [
            ft.Container(
                padding=12,
                bgcolor=BG_CARD,
                border=ft.border.all(1, BORDER_SUBTLE),
                border_radius=8,
                content=ft.Text(
                    f"{e['time'].replace('T', ' ')}  |  {e['actor']}  |  {e['action']}  |  {e['detail']}",
                    size=12,
                    font_family="monospace",
                    color=TEXT_PRIMARY,
                ),
            )
            for e in entries
        ] or [ft.Text("Tidak ada entri.", size=13, color=TEXT_MUTED)]
        info.value = f"Halaman {st['page']} dari {pages} ({total} entri)"
        prev_btn.disabled = st["page"] <= 1
        next_btn.disabled = st["page"] >= pages
        if update:
            cur_l = getattr(page, "_ug_lang", "id")
            translate_tree(list_box, cur_l)
            translate_tree(info, cur_l)
            page.update()

    def go_prev(e):
        st["page"] -= 1
        load()

    def go_next(e):
        st["page"] += 1
        load()

    def on_filter(e):
        st["kw"], st["page"] = e.control.value or "", 1
        load()

    prev_btn.on_click, next_btn.on_click = go_prev, go_next
    load(update=False)
    return ft.Column(
        [
            _dark_heading("Log aktivitas"),
            ft.TextField(
                hint_text="Filter: LOGIN, MODUL, nama pengguna...",
                prefix_icon=ft.icons.SEARCH,
                on_change=on_filter,
                bgcolor=BG_CARD,
                color=TEXT_PRIMARY,
                border_color=BORDER_SUBTLE,
                border_radius=8,
            ),
            list_box,
            ft.Row([prev_btn, next_btn, info], wrap=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ],
        spacing=12,
    )


def _tab_data(page, user, mobile, refresh):
    def export_csv(e):
        ok, path = csv_io.export_to_file()
        page.set_clipboard(csv_io.export_modules_csv())
        page.show_snack(("CSV disalin ke clipboard dan disimpan di: " + path) if ok else path)

    def import_csv(e):
        tf = ft.TextField(
            label="Tempel isi CSV (kolom: judul,bahasa,level,durasi,deskripsi)",
            multiline=True,
            min_lines=6,
            max_lines=10,
            color=ft.colors.ON_SURFACE,
            border_radius=8,
        )
        result = ft.Text("", size=12)

        def go(e2):
            ok, msg, report = csv_io.import_modules_csv(user, tf.value)
            lines = [msg] + [f"Baris {n}: {why}" for n, why in (report or {}).get("skipped", [])[:8]]
            result.value = "\n".join(lines)
            result.color = GREEN if ok else ft.colors.ERROR
            translate_tree(page.dialog, getattr(page, "_ug_lang", "id"))
            page.update()

        _dialog(
            page,
            "Impor modul dari CSV",
            ft.Container(
                width=max(260, min(480, (page.width or 500) - 64)),
                content=ft.Column([tf, result], tight=True, spacing=12, scroll=ft.ScrollMode.AUTO),
            ),
            [ft.TextButton("Tutup", on_click=lambda e2: _close(page)), green_button("Impor", go)],
        )

    def make_backup(e):
        ok, msg = backup.create_backup(user)
        page.show_snack(msg)
        refresh()

    backups = backup.list_backups()
    items = []
    for name in backups[:8]:
        def restore(e, name=name):
            def go(e2):
                ok, msg = backup.restore_backup(user, name)
                _close(page)
                page.show_snack(msg)
                refresh()

            _dialog(
                page,
                "Pulihkan data?",
                ft.Text(f"Data saat ini akan diganti dengan backup {name}."),
                [
                    ft.TextButton("Batal", on_click=lambda e2: _close(page)),
                    ft.ElevatedButton("Pulihkan", bgcolor=ft.colors.ERROR, color=ft.colors.WHITE, on_click=go),
                ],
            )

        items.append(
            glass_card(
                ft.Row(
                    [
                        ft.Text(name, size=13, font_family="monospace", color=TEXT_PRIMARY, expand=True),
                        _dark_outlined_btn("Pulihkan", restore),
                    ]
                ),
                padding=12,
            )
        )
    return ft.Column(
        [
            _dark_heading("Ekspor / impor modul (CSV)"),
            glass_card(ft.Row([green_button("Ekspor CSV", export_csv), dark_button("Impor CSV", import_csv)], wrap=True, spacing=8)),
            _dark_heading("Backup dan pemulihan data"),
            glass_card(
                ft.Column(
                    [
                        ft.Text(
                            "Backup menyalin semua berkas data (pengguna, modul, progres, skor, soal kustom, log).",
                            size=13,
                            color=TEXT_MUTED,
                        ),
                        green_button("Buat backup sekarang", make_backup),
                    ],
                    spacing=12,
                )
            ),
            *(items or [ft.Text("Belum ada backup.", size=13, color=TEXT_MUTED)]),
        ],
        spacing=12,
    )
