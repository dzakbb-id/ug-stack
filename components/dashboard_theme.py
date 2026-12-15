"""Komponen tema Dasbor Teknis (Terang Alabaster & Gelap Obsidian)."""
import flet as ft

from components.ui import ANIM_FAST, ANIM_NORMAL, attach_hover

BG_MAIN = ft.colors.BACKGROUND
BG_SIDEBAR = ft.colors.SURFACE
BG_CARD = ft.colors.SURFACE
BG_CARD_ALT = ft.colors.SURFACE_VARIANT
BORDER_SUBTLE = ft.colors.OUTLINE
TEXT_PRIMARY = ft.colors.ON_SURFACE
TEXT_MUTED = ft.colors.ON_SURFACE_VARIANT
ACCENT_ORANGE = ft.colors.ON_SURFACE_VARIANT
ACCENT_GREEN = ft.colors.PRIMARY


def glass_card(
    content: ft.Control,
    col=None,
    padding=20,
    bg=BG_CARD,
    border_color=BORDER_SUBTLE,
    radius=12,
    hoverable: bool = False,
) -> ft.Container:
    c = ft.Container(
        content=content,
        col=col,
        bgcolor=bg,
        padding=padding,
        border_radius=radius,
        border=ft.border.all(1, border_color),
        animate=ANIM_FAST,
    )
    if hoverable:
        attach_hover(c, default_border=border_color, hover_border=ft.colors.PRIMARY, lift=False)
    return c


def kpi_glow_card(label: str, value_str: str, icon_name: str, glow_color: str = None, sub_label: str = "", col=None) -> ft.Container:
    icon_box = ft.Container(
        width=36,
        height=36,
        border_radius=8,
        bgcolor=BG_CARD_ALT,
        border=ft.border.all(1, BORDER_SUBTLE),
        alignment=ft.alignment.center,
        content=ft.Icon(icon_name, color=TEXT_MUTED, size=18),
    )
    left_items = [
        ft.Text(label, size=12, weight=ft.FontWeight.W_400, color=TEXT_MUTED),
        ft.Text(str(value_str), size=24, weight=ft.FontWeight.W_600, font_family="monospace", color=TEXT_PRIMARY),
    ]
    if sub_label:
        left_items.append(ft.Text(sub_label, size=12, color=TEXT_MUTED))

    return glass_card(
        col=col or {"xs": 12, "sm": 6, "md": 4},
        padding=20,
        hoverable=True,
        content=ft.Row(
            [
                ft.Column(left_items, spacing=4, expand=True),
                icon_box,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
    )


def top_bar(title: str, subtitle: str, right_controls: list = None) -> ft.Row:
    live_badge = ft.Container(
        bgcolor=BG_CARD_ALT,
        border=ft.border.all(1, BORDER_SUBTLE),
        border_radius=6,
        padding=ft.padding.symmetric(horizontal=8, vertical=4),
        content=ft.Row(
            [
                ft.Container(width=8, height=8, border_radius=4, bgcolor="#10B981"),
                ft.Text("Data langsung", size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
            ],
            spacing=8,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )
    actions = [live_badge]
    if right_controls:
        actions.extend(right_controls)

    return ft.Row(
        [
            ft.Column(
                [
                    ft.Text(title, size=24, weight=ft.FontWeight.W_700, color=TEXT_PRIMARY),
                    ft.Text(subtitle, size=13, color=TEXT_MUTED),
                ],
                spacing=4,
            ),
            ft.Row(actions, spacing=8, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        wrap=True,
    )


def activity_trend_card(extra_bottom: ft.Control = None, col=None) -> ft.Container:
    points = [
        ("Jan", 0.30, False),
        ("Mar", 0.45, False),
        ("Mei", 0.72, False),
        ("Jul", 0.56, False),
        ("Sep", 0.62, False),
        ("Nov", 0.88, True),
    ]
    bars = []
    for month, ratio, is_highlight in points:
        bar_h = ((int(20 + ratio * 72)) // 4) * 4
        bars.append(
            ft.Column(
                [
                    ft.Container(
                        width=24,
                        height=bar_h,
                        border_radius=4,
                        bgcolor=ft.colors.PRIMARY if is_highlight else ft.colors.OUTLINE,
                        animate=ANIM_NORMAL,
                        animate_size=ANIM_NORMAL,
                    ),
                    ft.Text(month, size=11, font_family="monospace", weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.END,
                spacing=4,
                expand=True,
            )
        )

    chart_area = ft.Container(
        height=120,
        padding=ft.padding.only(top=8, left=8, right=8, bottom=4),
        border=ft.border.only(bottom=ft.BorderSide(1, BORDER_SUBTLE)),
        content=ft.Row(bars, alignment=ft.MainAxisAlignment.SPACE_AROUND, vertical_alignment=ft.CrossAxisAlignment.END),
    )

    year_keycap = ft.Container(
        bgcolor=BG_CARD_ALT,
        border=ft.border.all(1, BORDER_SUBTLE),
        border_radius=6,
        padding=ft.padding.symmetric(horizontal=8, vertical=4),
        content=ft.Text("2026", size=11, font_family="monospace", weight=ft.FontWeight.W_600, color=TEXT_MUTED),
    )

    body_items = [
        ft.Row(
            [
                ft.Column(
                    [
                        ft.Text("Tren Aktivitas & Progres", size=16, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                        ft.Text("Ringkasan aktivitas bulanan", size=12, color=TEXT_MUTED),
                    ],
                    spacing=4,
                ),
                year_keycap,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
        ),
        chart_area,
    ]
    if extra_bottom is not None:
        body_items.append(extra_bottom)

    return glass_card(
        col=col or {"xs": 12, "lg": 8},
        padding=20,
        content=ft.Column(body_items, spacing=12),
    )


def categories_donut_card(total_modules: int, col=None) -> ft.Container:
    cats = [
        ("Pengembangan Web", "38%", ft.colors.PRIMARY, 0.38),
        ("Data & Basis Data", "25%", TEXT_MUTED, 0.25),
        ("Umum", "22%", TEXT_MUTED, 0.22),
        ("Sistem", "15%", TEXT_MUTED, 0.15),
    ]
    total_banner = ft.Container(
        padding=ft.padding.symmetric(vertical=8, horizontal=12),
        bgcolor=BG_CARD_ALT,
        border_radius=8,
        border=ft.border.all(1, BORDER_SUBTLE),
        content=ft.Row(
            [
                ft.Text("Total modul", size=12, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ft.Text(str(total_modules), size=20, font_family="monospace", weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    legend_rows = []
    for label, pct_str, color, ratio in cats:
        legend_rows.append(
            ft.Container(
                padding=ft.padding.symmetric(vertical=8, horizontal=12),
                bgcolor=BG_CARD_ALT,
                border=ft.border.all(1, BORDER_SUBTLE),
                border_radius=8,
                animate=ANIM_NORMAL,
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(label, size=12, color=TEXT_PRIMARY),
                                ft.Text(pct_str, size=12, font_family="monospace", weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.ProgressBar(value=ratio, color=color, bgcolor=BORDER_SUBTLE, height=4),
                    ],
                    spacing=4,
                ),
            )
        )

    return glass_card(
        col=col or {"xs": 12, "lg": 4},
        padding=20,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("Kategori Modul", size=16, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                        ft.Icon(ft.icons.GRID_VIEW_ROUNDED, size=18, color=TEXT_MUTED),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                total_banner,
                ft.Column(legend_rows, spacing=8),
            ],
            spacing=12,
        ),
    )


def user_avatar_badge(username: str, avatar_str: str = "", size: int = 36, on_click=None) -> ft.Container:
    clean = (avatar_str or "").strip()
    if clean:
        if clean.startswith("data:image/") and "," in clean:
            b64 = clean.split(",", 1)[1]
            inner = ft.Image(src_base64=b64, width=size, height=size, fit=ft.ImageFit.COVER, border_radius=size // 2)
        elif clean.startswith(("http://", "https://")):
            inner = ft.Image(src=clean, width=size, height=size, fit=ft.ImageFit.COVER, border_radius=size // 2)
        else:
            inner = ft.Image(src_base64=clean, width=size, height=size, fit=ft.ImageFit.COVER, border_radius=size // 2)
    else:
        initial = (username or "U")[0].upper()
        inner = ft.Text(initial, size=max(11, int(size * 0.38)), weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)

    return ft.Container(
        width=size,
        height=size,
        border_radius=size // 2,
        bgcolor=BG_CARD_ALT,
        border=ft.border.all(1, BORDER_SUBTLE),
        alignment=ft.alignment.center,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        on_click=on_click,
        ink=bool(on_click),
        tooltip="Ubah Foto Profil" if on_click else None,
        content=inner,
    )


def sidebar_shell(brand_title: str, nav_buttons: list, user: dict, profile_actions: list, on_avatar_click=None, col=None) -> ft.Container:
    role_label = (user.get("role") or "mahasiswa").capitalize()
    npm_val = (user.get("npm") or "").strip()
    uname_val = (user.get("username") or "").strip()
    if npm_val and uname_val and uname_val.lower() != npm_val.lower():
        role_sub = f"{role_label} · @{uname_val} · {npm_val}"
    elif npm_val:
        role_sub = f"{role_label} · {npm_val}"
    else:
        role_sub = role_label
    display_name = (user.get("full_name") or "").strip() or uname_val
    avatar_data = user.get("avatar") or ""

    brand = ft.Container(
        padding=ft.padding.only(left=4, right=4, top=4, bottom=12),
        border=ft.border.only(bottom=ft.BorderSide(1, BORDER_SUBTLE)),
        content=ft.Row(
            [
                ft.Container(
                    width=36,
                    height=36,
                    border_radius=8,
                    bgcolor=ft.colors.PRIMARY,
                    alignment=ft.alignment.center,
                    content=ft.Icon(ft.icons.TERMINAL, color=ft.colors.ON_PRIMARY, size=18),
                ),
                ft.Column(
                    [
                        ft.Text(brand_title, size=15, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                        ft.Text("UG-Stack", size=12, color=TEXT_MUTED),
                    ],
                    spacing=0,
                ),
            ],
            spacing=12,
        ),
    )

    actions_list = list(profile_actions or [])
    if on_avatar_click:
        actions_list.insert(
            0,
            ft.TextButton(
                "Foto Profil",
                icon=ft.icons.PHOTO_CAMERA_OUTLINED,
                on_click=lambda e: on_avatar_click(),
            ),
        )

    profile_card = ft.Container(
        bgcolor=BG_CARD_ALT,
        border=ft.border.all(1, BORDER_SUBTLE),
        border_radius=8,
        padding=12,
        content=ft.Column(
            [
                ft.Row(
                    [
                        user_avatar_badge(
                            display_name,
                            avatar_data,
                            size=40,
                            on_click=(lambda e: on_avatar_click()) if on_avatar_click else None,
                        ),
                        ft.Column(
                            [
                                ft.Text(display_name, size=13, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                                ft.Text(role_sub, size=11, font_family="monospace", color=TEXT_MUTED),
                            ],
                            spacing=4,
                            expand=True,
                        ),
                    ],
                    spacing=12,
                ),
                ft.Divider(height=8, color=BORDER_SUBTLE),
                ft.Row(actions_list, wrap=True, spacing=8, alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ],
            spacing=8,
        ),
    )

    return ft.Container(
        col=col or {"xs": 12, "md": 3, "lg": 3},
        bgcolor=BG_SIDEBAR,
        padding=16,
        border_radius=12,
        border=ft.border.all(1, BORDER_SUBTLE),
        content=ft.Column(
            [
                brand,
                ft.Column(nav_buttons, spacing=4),
                ft.Divider(height=12, color=BORDER_SUBTLE),
                profile_card,
            ],
            spacing=12,
        ),
    )


def sidebar_nav_btn(label: str, active: bool, on_click, icon: str = None) -> ft.ElevatedButton:
    return ft.ElevatedButton(
        text=label,
        icon=icon,
        bgcolor=ft.colors.PRIMARY if active else BG_SIDEBAR,
        color=ft.colors.ON_PRIMARY if active else TEXT_MUTED,
        width=280,
        style=ft.ButtonStyle(
            padding=ft.padding.symmetric(horizontal=12, vertical=8),
            shape=ft.RoundedRectangleBorder(radius=8),
            side=ft.BorderSide(1, ft.colors.PRIMARY if active else ft.colors.TRANSPARENT),
            elevation=0,
        ),
        on_click=on_click,
    )
