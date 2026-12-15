"""Tampilan Layanan Customer Service & Bantuan Langsung (Live Chat) Mahasiswa, Dosen, Admin & Asisten CS UG-Stack."""
import flet as ft

from components.dashboard_theme import user_avatar_badge
from components.i18n_ui import translate_tree
from components.ui import ANIM_FAST, GREEN, card, chip, green_button, keycap, pad, page_banner, page_pad, section_heading
from services import auth, chat, roles
from views.auth_view import open_forgot_password

CHANNEL_META = [
    ("umum", "Layanan CS & Akun", ft.icons.SUPPORT_AGENT),
    ("tanya-dosen", "Konsultasi Dosen", ft.icons.SCHOOL_OUTLINED),
    ("python-web", "Bantuan Koding & Web", ft.icons.TERMINAL),
    ("algoritma", "Bantuan Algoritma & Quiz", ft.icons.FUNCTIONS),
]


def create_chat_view(page: ft.Page, go=None, mobile: bool = False, user=None, *args, **kwargs) -> ft.Control:
    if isinstance(go, bool):
        mobile = go
        go = args[0] if args and callable(args[0]) else kwargs.get("go")
    active_user = user if user is not None else getattr(page, "_ug_user", None)
    staff_mode = roles.is_staff(active_user)
    state = {"channel": "umum"}
    msg_col = ft.Column(spacing=12)
    tf = ft.TextField(
        hint_text="Ketik pertanyaan atau keluhan Anda ke Customer Service...",
        expand=True,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    ch_buttons_row = ft.Row(wrap=True, spacing=8, run_spacing=8)

    def remove_msg(mid: int):
        u = active_user or getattr(page, "_ug_user", None)
        ok, info = chat.delete_message(u, mid)
        page.show_snack(info)
        if ok:
            render(do_update=True)

    def _build_bubble(m: dict, cur_username: str, avatar_map: dict) -> ft.Control:
        sender = m.get("username", "")
        full_name = (m.get("full_name") or "").strip()
        role = m.get("role", "mahasiswa")
        is_bot = sender == "bot_ugstack"
        is_cs_staff = is_bot or role in ("admin", "dosen")
        is_me = bool(cur_username) and sender.lower() == cur_username.lower() and not is_bot

        if is_bot:
            disp_name = "Customer Service UG-Stack"
            badge = chip("CS Asisten")
        elif role == "admin":
            disp_name = f"Admin CS ({full_name or sender})"
            badge = chip("Tim Admin")
        elif role == "dosen":
            disp_name = full_name or sender
            badge = chip("Tim Dosen")
        else:
            disp_name = full_name or sender
            if m.get("npm"):
                disp_name = f"{disp_name} ({m.get('npm')})"
            badge = chip("Mahasiswa")

        header_items = [
            user_avatar_badge(full_name or sender, avatar_map.get(sender.lower(), ""), size=28),
            ft.Text(disp_name, weight=ft.FontWeight.W_600, size=13, color=ft.colors.ON_SURFACE),
            badge,
            ft.Text(m.get("time", ""), size=11, font_family="monospace", color=ft.colors.ON_SURFACE_VARIANT),
        ]
        if staff_mode and m.get("id"):
            header_items.append(
                ft.IconButton(
                    ft.icons.DELETE_OUTLINE,
                    icon_size=16,
                    icon_color=ft.colors.ERROR,
                    tooltip="Hapus",
                    on_click=lambda e, mid=m["id"]: remove_msg(mid),
                )
            )

        bubble_bg = ft.colors.SURFACE_VARIANT if (is_me or is_cs_staff) else ft.colors.SURFACE
        border_col = ft.colors.PRIMARY if is_me else ft.colors.OUTLINE

        return ft.Container(
            bgcolor=bubble_bg,
            padding=16,
            border_radius=8,
            border=ft.border.all(1, border_col),
            animate=ANIM_FAST,
            content=ft.Column(
                [
                    ft.Row(header_items, spacing=8, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Text(m.get("text", ""), size=13, color=ft.colors.ON_SURFACE, selectable=True),
                ],
                spacing=8,
            ),
        )

    def render(do_update=False):
        ui_lang = getattr(page, "_ug_lang", "id")
        u = active_user or getattr(page, "_ug_user", None)
        cur_uname = (u or {}).get("username", "")
        msgs = chat.list_messages(state["channel"])
        try:
            from services import storage as _st
            avatar_map = {
                str(usr.get("username") or "").lower(): str(usr.get("avatar") or "")
                for usr in _st.load_json(auth.USERS_FILE, [])
                if isinstance(usr, dict) and usr.get("username")
            }
        except Exception:
            avatar_map = {}
        msg_col.controls = [_build_bubble(m, cur_uname, avatar_map) for m in msgs] or [
            ft.Text("Belum ada data.", size=13, color=ft.colors.ON_SURFACE_VARIANT)
        ]
        translate_tree(msg_col, ui_lang)
        for btn in ch_buttons_row.controls:
            active = btn.data == state["channel"]
            btn.bgcolor = ft.colors.PRIMARY if active else ft.colors.SURFACE_VARIANT
            btn.color = ft.colors.ON_PRIMARY if active else ft.colors.ON_SURFACE
        if do_update and page:
            page.update()

    def send(e=None, text=""):
        u = active_user or getattr(page, "_ug_user", None)
        if not u:
            page.show_snack("Silakan login terlebih dahulu.")
            if callable(go):
                try:
                    go("auth")
                except TypeError:
                    pass
            return
        val = text or tf.value
        ok, msg = chat.send_message(u, state["channel"], val)
        if ok:
            tf.value = ""
            render(do_update=True)
        else:
            page.show_snack(msg)

    tf.on_submit = send

    def set_ch(c):
        state["channel"] = c
        render(do_update=True)

    ch_buttons_row.controls = [
        ft.ElevatedButton(
            label,
            icon=ic,
            data=key,
            bgcolor=ft.colors.PRIMARY if key == "umum" else ft.colors.SURFACE_VARIANT,
            color=ft.colors.ON_PRIMARY if key == "umum" else ft.colors.ON_SURFACE,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.padding.symmetric(horizontal=16, vertical=10),
                side=ft.BorderSide(1, ft.colors.OUTLINE),
                elevation=0,
            ),
            on_click=lambda e, k=key: set_ch(k),
        )
        for key, label, ic in CHANNEL_META
    ]

    status_badges = [keycap("ONLINE")]
    if staff_mode:
        status_badges.append(chip("Mode Staf CS"))

    cs_header_card = card(
        ft.Row(
            [
                ft.Row(
                    [
                        ft.Container(
                            width=40,
                            height=40,
                            border_radius=8,
                            bgcolor=ft.colors.PRIMARY,
                            alignment=ft.alignment.center,
                            content=ft.Icon(ft.icons.SUPPORT_AGENT, color=ft.colors.ON_PRIMARY, size=18),
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    "Pusat Bantuan & Customer Service UG-Stack",
                                    size=16,
                                    weight=ft.FontWeight.W_600,
                                    color=ft.colors.ON_SURFACE,
                                ),
                                ft.Text(
                                    "Respon otomatis 24/7 oleh Asisten CS serta dukungan langsung Dosen & Admin.",
                                    size=12,
                                    color=ft.colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                            spacing=4,
                        ),
                    ],
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(status_badges, spacing=8, wrap=True),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
        ),
        padding=16,
    )

    faq_btn_style = ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=8),
        side=ft.BorderSide(1, ft.colors.OUTLINE),
        padding=ft.padding.symmetric(horizontal=12, vertical=8),
    )

    quick_faq = ft.Row(
        [
            ft.OutlinedButton(
                "Bantuan Login & NPM",
                icon=ft.icons.LOCK_OUTLINE,
                style=faq_btn_style,
                on_click=lambda e: send(text="@bot Bagaimana cara login dengan nama lengkap dan NPM?"),
            ),
            ft.OutlinedButton(
                "Lupa Password",
                icon=ft.icons.LOCK_RESET,
                style=faq_btn_style,
                on_click=lambda e: open_forgot_password(page, initial_email=(active_user or {}).get("email", "")),
            ),
            ft.OutlinedButton(
                "Cara Dapat Sertifikat",
                icon=ft.icons.WORKSPACE_PREMIUM_OUTLINED,
                style=faq_btn_style,
                on_click=lambda e: send(text="@bot Bagaimana cara mendapatkan sertifikat?"),
            ),
            ft.OutlinedButton(
                "Aturan Waktu Quiz",
                icon=ft.icons.TIMER_OUTLINED,
                style=faq_btn_style,
                on_click=lambda e: send(text="@bot Berapa lama waktu pengerjaan quiz?"),
            ),
            ft.OutlinedButton(
                "Cara Upload Foto",
                icon=ft.icons.PHOTO_CAMERA_OUTLINED,
                style=faq_btn_style,
                on_click=lambda e: send(text="@bot Bagaimana cara mengubah foto profil?"),
            ),
            ft.TextButton("Tanya Bot: Pencarian Biner", on_click=lambda e: send(text="@bot Jelaskan binary search")),
            ft.TextButton("Tanya Bot: Pengurutan Gabung", on_click=lambda e: send(text="@bot Jelaskan merge sort")),
        ],
        wrap=True,
        spacing=8,
        run_spacing=8,
    )

    render()
    return ft.Column(
        [
            page_banner(
                "Customer Service & Bantuan UG-Stack",
                "Layanan bantuan langsung untuk mahasiswa dan dosen (Akun, NPM, Quiz, Sertifikat, & Materi).",
                mobile,
            ),
            ft.Container(
                padding=page_pad(page, mobile, vertical=24, max_width=960),
                content=ft.Column(
                    [
                        cs_header_card,
                        ch_buttons_row,
                        card(
                            ft.Column(
                                [
                                    ft.Text(
                                        "Topik Bantuan Cepat (FAQ):",
                                        size=12,
                                        weight=ft.FontWeight.W_600,
                                        color=ft.colors.ON_SURFACE_VARIANT,
                                    ),
                                    quick_faq,
                                    ft.Divider(height=8, color=ft.colors.OUTLINE),
                                    ft.Row([tf, green_button("Kirim", lambda e: send())], spacing=8),
                                ],
                                spacing=12,
                            ),
                            padding=16,
                        ),
                        section_heading("Riwayat Percakapan CS", icon=ft.icons.FORUM_OUTLINED),
                        msg_col,
                    ],
                    spacing=16,
                ),
            ),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


get_chat_view = create_chat_view
