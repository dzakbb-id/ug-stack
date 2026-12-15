"""Komponen UI bersama bergaya referensi teknis (Terang Alabaster & Gelap Obsidian)."""
import flet as ft

from content.languages import LANGS

ACCENT = ft.colors.PRIMARY
LINK_COLOR = ft.colors.SECONDARY
GREEN = "#10B981"
DARK = ft.colors.PRIMARY
LIGHT_GREEN = ft.colors.SURFACE_VARIANT
SIDEBAR = ft.colors.SURFACE

ANIM_FAST = ft.animation.Animation(160, ft.AnimationCurve.EASE_OUT_CUBIC)
ANIM_NORMAL = ft.animation.Animation(220, ft.AnimationCurve.EASE_OUT_CUBIC)
ANIM_SMOOTH = ft.animation.Animation(250, ft.AnimationCurve.DECELERATE)


def attach_hover(
    ctrl: ft.Container,
    default_border=ft.colors.OUTLINE,
    hover_border=ft.colors.PRIMARY,
    default_bg=None,
    hover_bg=None,
    lift: bool = False,
) -> ft.Container:
    # Flet 0.23.1 Web crashes Flutter widget build (grey ErrorWidget) if ink=True and animate are combined.
    ctrl.ink = False
    ctrl.animate = ANIM_FAST
    if lift:
        ctrl.animate_scale = ANIM_FAST
        ctrl.scale = ft.transform.Scale(1.0)

    def _on_hover(e):
        hovered = str(getattr(e, "data", "")).lower() == "true"
        ctrl.border = ft.border.all(1, hover_border if hovered else default_border)
        if default_bg is not None and hover_bg is not None:
            ctrl.bgcolor = hover_bg if hovered else default_bg
        if lift:
            ctrl.scale = ft.transform.Scale(1.01 if hovered else 1.0)
        try:
            if getattr(ctrl, "page", None):
                ctrl.update()
        except Exception:
            pass

    ctrl.on_hover = _on_hover
    return ctrl

LOGO_URLS = {
    "HTML": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/html5/html5-original.svg",
    "html": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/html5/html5-original.svg",
    "CSS": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/css3/css3-original.svg",
    "css": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/css3/css3-original.svg",
    "JavaScript": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg",
    "javascript": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg",
    "Python": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg",
    "python": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg",
    "SQL": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/sqldeveloper/sqldeveloper-original.svg",
    "sql": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/sqldeveloper/sqldeveloper-original.svg",
    "PHP": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/php/php-original.svg",
    "php": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/php/php-original.svg",
    "jQuery": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/jquery/jquery-original.svg",
    "jquery": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/jquery/jquery-original.svg",
    "Java": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg",
    "java": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg",
    "C": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/c/c-original.svg",
    "c": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/c/c-original.svg",
    "C++": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/cplusplus/cplusplus-original.svg",
    "cpp": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/cplusplus/cplusplus-original.svg",
    "C#": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/csharp/csharp-original.svg",
    "csharp": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/csharp/csharp-original.svg",
    "React": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg",
    "react": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg",
    "MySQL": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg",
    "mysql": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg",
}


def lang_logo(name_or_key: str, size: int = 24) -> ft.Image:
    src = LOGO_URLS.get(name_or_key) or LOGO_URLS.get(str(name_or_key).lower()) or LOGO_URLS["Python"]
    return ft.Image(
        src=src,
        width=size,
        height=size,
        fit=ft.ImageFit.CONTAIN,
        gapless_playback=True,
    )


_BTN_STYLE = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=8),
    padding=ft.padding.symmetric(horizontal=20, vertical=12),
    elevation=0,
)

_SECONDARY_BTN_STYLE = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=8),
    padding=ft.padding.symmetric(horizontal=16, vertical=12),
    side=ft.BorderSide(1, ft.colors.OUTLINE),
    elevation=0,
)


def pad(mobile: bool) -> int:
    return 16 if mobile else 32


def page_pad(page=None, mobile: bool = False, vertical: int = 24, max_width: int = 1120) -> ft.Padding:
    if mobile:
        v_mob = max(16, (vertical // 4) * 4 - 8)
        return ft.padding.symmetric(horizontal=16, vertical=v_mob)
    w = getattr(page, "width", None) or 1200
    raw_hx = max(32, int((w - max_width) / 2))
    hx = (raw_hx // 4) * 4
    v_desk = (vertical // 4) * 4
    return ft.padding.symmetric(horizontal=hx, vertical=v_desk)


def link_text(text: str, url: str, size: int = 13, color: str = LINK_COLOR) -> ft.Text:
    return ft.Text(
        spans=[ft.TextSpan(text, ft.TextStyle(color=color, decoration=ft.TextDecoration.UNDERLINE), url=url)],
        size=size,
    )


def chip(text: str, bg: str = None, fg: str = None, mono: bool = False) -> ft.Container:
    return ft.Container(
        ft.Text(
            text,
            size=11,
            weight=ft.FontWeight.W_600,
            font_family="monospace" if mono else None,
            color=ft.colors.ON_SURFACE_VARIANT,
        ),
        bgcolor=ft.colors.SURFACE_VARIANT,
        border=ft.border.all(1, ft.colors.OUTLINE),
        padding=ft.padding.symmetric(horizontal=8, vertical=4),
        border_radius=6,
    )


def keycap(text: str) -> ft.Container:
    return chip(text, mono=True)


def page_banner(title: str, subtitle: str = "", mobile: bool = False, accent: str = None) -> ft.Container:
    items = [
        ft.Text(
            title,
            size=28 if not mobile else 20,
            weight=ft.FontWeight.W_700,
            color=ft.colors.ON_SURFACE,
        )
    ]
    if subtitle:
        items.append(
            ft.Text(
                subtitle,
                size=14,
                weight=ft.FontWeight.W_400,
                color=ft.colors.ON_SURFACE_VARIANT,
            )
        )
    return ft.Container(
        bgcolor=ft.colors.SURFACE,
        border=ft.border.only(bottom=ft.BorderSide(1, ft.colors.OUTLINE)),
        padding=page_pad(None, mobile, vertical=24 if not mobile else 16),
        content=ft.Column(
            items,
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        ),
    )


def section_heading(text: str, icon: str = None) -> ft.Control:
    lbl = ft.Text(text, size=18, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE)
    if icon:
        return ft.Row(
            [ft.Icon(icon, size=18, color=ft.colors.ON_SURFACE_VARIANT), lbl],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
    return lbl


def green_button(text: str, on_click, **kw) -> ft.ElevatedButton:
    kw.setdefault("style", _BTN_STYLE)
    return ft.ElevatedButton(text, bgcolor=ft.colors.PRIMARY, color=ft.colors.ON_PRIMARY, on_click=on_click, **kw)


def dark_button(text: str, on_click, **kw) -> ft.ElevatedButton:
    kw.setdefault("style", _SECONDARY_BTN_STYLE)
    return ft.ElevatedButton(text, bgcolor=ft.colors.SURFACE, color=ft.colors.ON_SURFACE, on_click=on_click, **kw)


def card(content, col=None, bg=ft.colors.SURFACE, padding=20, on_click=None, hoverable: bool = None) -> ft.Container:
    c = ft.Container(
        content=content,
        col=col,
        bgcolor=bg,
        padding=padding,
        border_radius=12,
        border=ft.border.all(1, ft.colors.OUTLINE),
        on_click=on_click,
        animate=ANIM_FAST,
    )
    if hoverable is True or (hoverable is None and on_click is not None):
        attach_hover(c, default_border=ft.colors.OUTLINE, hover_border=ft.colors.PRIMARY, lift=True)
    return c


def code_block(page: ft.Page, code: str, title: str = "Contoh kode") -> ft.Container:
    def copy(e):
        page.set_clipboard(code)
        page.show_snack("Kode disalin ke clipboard.")

    return ft.Container(
        bgcolor="#0F1117",
        border=ft.border.all(1, "#27272A"),
        border_radius=8,
        padding=ft.padding.only(left=16, right=8, top=8, bottom=16),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(title, size=12, font_family="monospace", color="#A1A1AA", weight=ft.FontWeight.W_600),
                        ft.IconButton(
                            ft.icons.COPY,
                            icon_size=16,
                            icon_color="#A1A1AA",
                            tooltip="Salin kode",
                            on_click=copy,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Text(code, font_family="monospace", size=13, color="#E4E4E7", selectable=True),
            ],
            spacing=4,
        ),
    )


NAV_ITEMS = [
    ("Tutorial", "tutorials"),
    ("Referensi", "references"),
    ("Latihan", "exercises"),
    ("Diskusi", "chat"),
    ("Sertifikat", "certificates"),
    ("Alur Belajar", "roadmap"),
]


def create_header(
    page: ft.Page,
    user=None,
    mobile=False,
    active_nav=None,
    active_lang=None,
    dark=False,
    ui_lang="id",
    on_theme_toggle=None,
    on_lang_toggle=None,
    on_nav_click=None,
    on_lang_click=None,
    on_search_click=None,
    on_home_click=None,
    on_login_click=None,
    on_dashboard_click=None,
    on_logout_click=None,
):
    page._ug_user = user

    def call(fn, *args):
        return fn(*args) if fn else None

    logo = ft.Container(
        content=ft.IconButton(
            icon=ft.icons.TERMINAL,
            icon_color=ft.colors.ON_SURFACE,
            icon_size=18,
            on_click=lambda e: call(on_home_click),
            tooltip="Beranda UG-Stack",
        ),
        padding=ft.padding.only(left=8),
    )
    search_btn = ft.IconButton(
        ft.icons.SEARCH,
        icon_color=ft.colors.ON_SURFACE_VARIANT,
        icon_size=18,
        tooltip="Cari",
        on_click=lambda e: call(on_search_click),
    )
    theme_btn = ft.IconButton(
        ft.icons.LIGHT_MODE_OUTLINED if dark else ft.icons.DARK_MODE_OUTLINED,
        icon_color=ft.colors.ON_SURFACE_VARIANT,
        icon_size=18,
        tooltip="Tema terang" if dark else "Tema gelap",
        on_click=lambda e: call(on_theme_toggle),
    )
    lang_btn = ft.PopupMenuButton(
        content=ft.Text(
            f"🌐 {ui_lang.upper()}",
            color=ft.colors.ON_SURFACE_VARIANT,
            size=12,
            font_family="monospace",
            weight=ft.FontWeight.W_600,
        ),
        tooltip="Ganti bahasa",
        items=[
            ft.PopupMenuItem(text="Bahasa Indonesia", on_click=lambda e: call(on_lang_toggle, "id")),
            ft.PopupMenuItem(text="English", on_click=lambda e: call(on_lang_toggle, "en")),
            ft.PopupMenuItem(text="日本語", on_click=lambda e: call(on_lang_toggle, "ja")),
        ],
    )

    if mobile:
        items = [ft.PopupMenuItem(text=label, on_click=lambda e, k=key: call(on_nav_click, k)) for label, key in NAV_ITEMS]
        if user:
            items.append(ft.PopupMenuItem(text="Dasbor", icon=ft.icons.DASHBOARD_OUTLINED, on_click=lambda e: call(on_dashboard_click)))
            items.append(ft.PopupMenuItem(text="Keluar", icon=ft.icons.LOGOUT, on_click=lambda e: call(on_logout_click)))
        else:
            items.append(ft.PopupMenuItem(text="Masuk / Daftar", icon=ft.icons.LOGIN, on_click=lambda e: call(on_login_click)))
        title = ft.Text("UG-Stack", color=ft.colors.ON_SURFACE, weight=ft.FontWeight.W_600, size=16)
        actions = [
            lang_btn,
            theme_btn,
            search_btn,
            ft.PopupMenuButton(icon=ft.icons.MENU, icon_color=ft.colors.ON_SURFACE, items=items),
        ]
    else:
        def nav_button(label, key):
            active = key == active_nav
            return ft.TextButton(
                content=ft.Text(
                    label,
                    color=ft.colors.ON_SURFACE if active else ft.colors.ON_SURFACE_VARIANT,
                    size=13,
                    weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_400,
                ),
                style=ft.ButtonStyle(
                    bgcolor=ft.colors.SURFACE_VARIANT if active else None,
                    shape=ft.RoundedRectangleBorder(radius=8),
                    padding=ft.padding.symmetric(horizontal=12, vertical=8),
                ),
                on_click=lambda e, k=key: call(on_nav_click, k),
            )

        title = ft.Row(
            [
                ft.Text("UG-Stack", color=ft.colors.ON_SURFACE, weight=ft.FontWeight.W_600, size=16),
                ft.Container(width=12),
                *[nav_button(l, k) for l, k in NAV_ITEMS],
            ],
            spacing=4,
            scroll=ft.ScrollMode.AUTO,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        if user:
            uname = str(user.get("username") or "").strip()
            npm = str(user.get("npm") or "").strip()
            fname = str(user.get("full_name") or "").strip()
            disp_header = uname if (uname and npm and uname.lower() != npm.lower()) else (fname or uname)
            actions = [
                lang_btn,
                theme_btn,
                search_btn,
                ft.TextButton(
                    text=disp_header,
                    icon=ft.icons.PERSON_OUTLINE,
                    style=ft.ButtonStyle(
                        color=ft.colors.ON_SURFACE,
                        shape=ft.RoundedRectangleBorder(radius=8),
                        padding=ft.padding.symmetric(horizontal=12, vertical=8),
                    ),
                    on_click=lambda e: call(on_dashboard_click),
                ),
                ft.IconButton(
                    ft.icons.LOGOUT,
                    icon_color=ft.colors.ON_SURFACE_VARIANT,
                    icon_size=18,
                    tooltip="Keluar",
                    on_click=lambda e: call(on_logout_click),
                ),
                ft.Container(width=8),
            ]
        else:
            actions = [
                lang_btn,
                theme_btn,
                search_btn,
                ft.ElevatedButton(
                    "Masuk",
                    bgcolor=ft.colors.PRIMARY,
                    color=ft.colors.ON_PRIMARY,
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(radius=8),
                        padding=ft.padding.symmetric(horizontal=16, vertical=8),
                        elevation=0,
                    ),
                    on_click=lambda e: call(on_login_click),
                ),
                ft.Container(width=12),
            ]

    sub_buttons = [
        ft.TextButton(
            content=ft.Text(
                l["name"],
                color=ft.colors.ON_SURFACE if l["key"] == active_lang else ft.colors.ON_SURFACE_VARIANT,
                size=12,
                font_family="monospace",
                weight=ft.FontWeight.W_600 if l["key"] == active_lang else ft.FontWeight.W_400,
            ),
            on_click=lambda e, k=l["key"]: call(on_lang_click, k),
            style=ft.ButtonStyle(
                bgcolor=ft.colors.SURFACE if l["key"] == active_lang else None,
                side=ft.BorderSide(1, ft.colors.OUTLINE) if l["key"] == active_lang else None,
                shape=ft.RoundedRectangleBorder(radius=6),
                padding=ft.padding.symmetric(horizontal=8, vertical=4),
            ),
        )
        for l in LANGS
    ]
    sub_nav = ft.Container(
        bgcolor=ft.colors.SURFACE_VARIANT,
        padding=ft.padding.symmetric(horizontal=16, vertical=4),
        border=ft.border.only(
            top=ft.BorderSide(1, ft.colors.OUTLINE),
            bottom=ft.BorderSide(1, ft.colors.OUTLINE),
        ),
        content=ft.Row(
            sub_buttons,
            scroll=ft.ScrollMode.AUTO,
            spacing=4,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    appbar = ft.AppBar(
        leading=logo,
        title=title,
        center_title=False,
        bgcolor=ft.colors.SURFACE,
        elevation=0,
        actions=actions,
    )
    return appbar, sub_nav


def create_footer(on_footer_link=None, page=None, mobile: bool = False):
    def make_link(text):
        return ft.TextButton(
            content=ft.Text(text, color=ft.colors.ON_SURFACE_VARIANT, size=13),
            on_click=lambda e: on_footer_link(text) if on_footer_link else None,
            style=ft.ButtonStyle(padding=ft.padding.symmetric(horizontal=4, vertical=4)),
        )

    def make_col(title, links):
        return ft.Column(
            [
                ft.Text(title, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE, size=14),
                ft.Container(height=4),
                *links,
            ],
            col={"xs": 6, "sm": 6, "md": 3},
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )

    return ft.Container(
        bgcolor=ft.colors.SURFACE,
        border=ft.border.only(top=ft.BorderSide(1, ft.colors.OUTLINE)),
        padding=page_pad(page, mobile, vertical=40),
        content=ft.Column(
            [
                ft.ResponsiveRow(
                    [
                        make_col(
                            "Top Tutorials",
                            [
                                make_link("Python Tutorial"),
                                make_link("HTML Tutorial"),
                                make_link("CSS Tutorial"),
                                make_link("JavaScript Tutorial"),
                                make_link("SQL Tutorial"),
                            ],
                        ),
                        make_col(
                            "Top References",
                            [
                                make_link("Python Reference"),
                                make_link("HTML Reference"),
                                make_link("CSS Reference"),
                                make_link("JS Reference"),
                            ],
                        ),
                        make_col(
                            "Top Examples",
                            [
                                make_link("Python Examples"),
                                make_link("HTML Examples"),
                                make_link("CSS Examples"),
                            ],
                        ),
                        make_col(
                            "Get Certified",
                            [
                                make_link("HTML Certificate"),
                                make_link("Python Certificate"),
                                make_link("Front End Certificate"),
                            ],
                        ),
                    ],
                    spacing=20,
                    run_spacing=24,
                ),
                ft.Divider(color=ft.colors.OUTLINE, height=32),
                ft.Row(
                    [
                        ft.Text(
                            "© 2026 UG-Stack — Platform Pembelajaran Pemrograman Universitas Gunadarma",
                            color=ft.colors.ON_SURFACE_VARIANT,
                            size=12,
                        ),
                        ft.Row(
                            [
                                ft.IconButton(
                                    ft.icons.PUBLIC,
                                    icon_color=ft.colors.ON_SURFACE_VARIANT,
                                    icon_size=18,
                                    tooltip="Website Utama",
                                    on_click=lambda e: on_footer_link("Website UG-Stack") if on_footer_link else None,
                                ),
                                ft.IconButton(
                                    ft.icons.CAMERA_ALT_OUTLINED,
                                    icon_color=ft.colors.ON_SURFACE_VARIANT,
                                    icon_size=18,
                                    tooltip="Instagram Resmi",
                                    on_click=lambda e: on_footer_link("Instagram Official") if on_footer_link else None,
                                ),
                                ft.IconButton(
                                    ft.icons.FORUM_OUTLINED,
                                    icon_color=ft.colors.ON_SURFACE_VARIANT,
                                    icon_size=18,
                                    tooltip="Komunitas Discord",
                                    on_click=lambda e: on_footer_link("Discord Community") if on_footer_link else None,
                                ),
                                ft.IconButton(
                                    ft.icons.WORK_OUTLINE,
                                    icon_color=ft.colors.ON_SURFACE_VARIANT,
                                    icon_size=18,
                                    tooltip="Profil LinkedIn",
                                    on_click=lambda e: on_footer_link("LinkedIn") if on_footer_link else None,
                                ),
                            ],
                            spacing=4,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                ),
            ],
            spacing=12,
        ),
    )
