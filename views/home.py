from datetime import date

import flet as ft

from components.code_editor import create_editor_section
from components.live import community_feed, r_doc, r_so, source_panel
from components.ui import (
    ACCENT,
    ANIM_FAST,
    GREEN,
    LINK_COLOR,
    attach_hover,
    card,
    chip,
    code_block,
    create_footer,
    dark_button,
    green_button,
    keycap,
    lang_logo,
    page_banner,
    page_pad,
    pad,
    section_heading,
)
from content.languages import BY_KEY, INFO, LANGS, ROADMAP
from content.lessons import LESSONS
from services import web_sources as ws
from services.content_search import search_content

_APP_BTN_STYLE = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=8),
    padding=ft.padding.symmetric(horizontal=16, vertical=12),
    elevation=0,
)

COURSES = [
    ("HTML", "Struktur dokumen dan elemen dasar halaman web", ft.colors.SURFACE_VARIANT),
    ("CSS", "Tata letak, tipografi, Flexbox, dan desain responsif", ft.colors.SURFACE_VARIANT),
    ("JavaScript", "Logika interaktif, manipulasi DOM, dan pemrograman asinkron", ft.colors.SURFACE_VARIANT),
    ("Python", "Pemrograman serbaguna untuk web, analisis data, dan otomasi", ft.colors.SURFACE_VARIANT),
    ("SQL", "Kueri terstruktur untuk pengelolaan dan relasi basis data", ft.colors.SURFACE_VARIANT),
    ("Java", "Pemrograman berorientasi objek untuk sistem lintas platform", ft.colors.SURFACE_VARIANT),
    ("PHP", "Pemrosesan sisi server untuk aplikasi web dinamis", ft.colors.SURFACE_VARIANT),
    ("C", "Dasar pemrograman sistem, alokasi memori, dan pointer", ft.colors.SURFACE_VARIANT),
    ("C++", "Pemrograman sistem berkinerja tinggi dengan OOP dan STL", ft.colors.SURFACE_VARIANT),
    ("C#", "Pengembangan aplikasi modern di ekosistem .NET dan desktop", ft.colors.SURFACE_VARIANT),
    ("React", "Arsitektur antarmuka web deklaratif berbasis komponen", ft.colors.SURFACE_VARIANT),
    ("MySQL", "Perancangan tabel, kunci relasional, dan optimasi basis data", ft.colors.SURFACE_VARIANT),
    ("jQuery", "Pustaka JavaScript ringkas untuk selektor DOM dan event web", ft.colors.SURFACE_VARIANT),
]

SUGGESTIONS = ["flexbox", "list comprehension", "JOIN", "pointer", "useState", "async", "class", "array"]

_ROADMAP_ICONS = {
    "Pengembang Front-End": ft.icons.WEB,
    "Pengembang Back-End": ft.icons.DNS_OUTLINED,
    "Rekayasa Perangkat Lunak": ft.icons.MEMORY,
    "Data dan Otomasi": ft.icons.ANALYTICS_OUTLINED,
}


def create_hero_section(
    on_search=None,
    on_roadmap_click=None,
    on_primary_click=None,
    primary_label="Buat Akun Gratis",
    progress_text=None,
    page=None,
    mobile: bool = False,
):
    search_tf = ft.TextField(
        hint_text="Cari bahasa, topik, atau sintaks (mis. Python, JOIN, pointer)",
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_radius=8,
        border_color=ft.colors.OUTLINE,
        color=ft.colors.ON_SURFACE,
        suffix=ft.IconButton(
            ft.icons.SEARCH,
            icon_color=ft.colors.ON_SURFACE,
            icon_size=18,
            tooltip="Cari",
            on_click=lambda e: on_search(search_tf.value) if on_search else None,
        ),
        content_padding=ft.padding.symmetric(horizontal=16, vertical=12),
        on_submit=lambda e: on_search(search_tf.value) if on_search else None,
    )

    left_content = ft.Container(
        col={"xs": 12, "md": 7},
        padding=ft.padding.symmetric(vertical=8),
        content=ft.Column(
            [
                keycap("UNIVERSITAS GUNADARMA · UG-STACK"),
                ft.Text(
                    "Referensi & Praktik Pemrograman Terstruktur",
                    size=36 if not mobile else 28,
                    weight=ft.FontWeight.W_700,
                    color=ft.colors.ON_SURFACE,
                ),
                ft.Text(
                    "Pelajari 12 bahasa pemrograman melalui materi ringkas, tabel sintaks, sandbox kode langsung, dan evaluasi quiz bersertifikat.",
                    size=15,
                    color=ft.colors.ON_SURFACE_VARIANT,
                    weight=ft.FontWeight.W_400,
                ),
                ft.Container(height=4),
                search_tf,
                ft.Row(
                    [
                        green_button(
                            primary_label,
                            lambda e: on_primary_click() if on_primary_click else None,
                        ),
                        ft.OutlinedButton(
                            "Lihat Alur Belajar",
                            icon=ft.icons.ALT_ROUTE,
                            style=ft.ButtonStyle(
                                color=ft.colors.ON_SURFACE,
                                side=ft.BorderSide(1, ft.colors.OUTLINE),
                                shape=ft.RoundedRectangleBorder(radius=8),
                                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                            ),
                            on_click=lambda e: on_roadmap_click() if on_roadmap_click else None,
                        ),
                    ],
                    spacing=12,
                    wrap=True,
                ),
            ],
            spacing=12,
        ),
    )

    top_row = [keycap("SPESIFIKASI KURIKULUM")]
    if progress_text:
        top_row.append(keycap(progress_text))

    def spec_row(idx_str: str, label: str) -> ft.Container:
        return ft.Container(
            padding=ft.padding.symmetric(vertical=8),
            border=ft.border.only(bottom=ft.BorderSide(1, ft.colors.OUTLINE)),
            content=ft.Row(
                [
                    ft.Container(
                        bgcolor=ft.colors.SURFACE,
                        border=ft.border.all(1, ft.colors.OUTLINE),
                        border_radius=6,
                        padding=ft.padding.symmetric(horizontal=8, vertical=4),
                        content=ft.Text(
                            idx_str,
                            size=11,
                            weight=ft.FontWeight.W_600,
                            color=ft.colors.ON_SURFACE_VARIANT,
                            font_family="monospace",
                        ),
                    ),
                    ft.Text(label, color=ft.colors.ON_SURFACE, size=13, expand=True),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    spec_card = ft.Container(
        bgcolor=ft.colors.SURFACE_VARIANT,
        padding=24,
        border_radius=12,
        border=ft.border.all(1, ft.colors.OUTLINE),
        col={"xs": 12, "md": 5},
        content=ft.Column(
            [
                ft.Row(top_row, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                ft.Text(
                    "Cakupan Materi & Evaluasi",
                    size=18,
                    weight=ft.FontWeight.W_600,
                    color=ft.colors.ON_SURFACE,
                ),
                spec_row("01", "12 bahasa dengan 4 pelajaran inti dan ringkasan sintaks"),
                spec_row("02", "Sandbox kode interaktif dan visualisasi 4 algoritma"),
                spec_row("03", "20 soal quiz acak bertingkat dengan durasi 10 menit"),
                spec_row("04", "Sertifikat kelulusan dengan kode verifikasi 10 karakter"),
            ],
            spacing=8,
        ),
    )

    return ft.Container(
        bgcolor=ft.colors.SURFACE,
        border=ft.border.only(bottom=ft.BorderSide(1, ft.colors.OUTLINE)),
        padding=page_pad(page, mobile, vertical=40),
        content=ft.ResponsiveRow(
            [left_content, spec_card],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=24,
            run_spacing=24,
        ),
    )


def create_app_banner(on_tryit_click=None, on_pwa_install=None, page=None, mobile: bool = False):
    return ft.Container(
        padding=page_pad(page, mobile, vertical=24),
        content=ft.Container(
            bgcolor=ft.colors.SURFACE,
            padding=24,
            border_radius=12,
            border=ft.border.all(1, ft.colors.OUTLINE),
            content=ft.ResponsiveRow(
                [
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.icons.DEVICES_OUTLINED, size=18, color=ft.colors.ON_SURFACE_VARIANT),
                                    ft.Text(
                                        "Akses Web, Android APK & CLI",
                                        size=18,
                                        weight=ft.FontWeight.W_600,
                                        color=ft.colors.ON_SURFACE,
                                    ),
                                ],
                                spacing=8,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Text(
                                "Gunakan UG-Stack langsung dari browser desktop atau seluler, pasang paket APK Android untuk penyimpanan lokal perangkat, atau jalankan versi terminal.",
                                size=13,
                                color=ft.colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                        col={"xs": 12, "md": 8},
                        spacing=8,
                    ),
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.ElevatedButton(
                                        "Panduan APK Android",
                                        icon=ft.icons.ANDROID,
                                        bgcolor=ft.colors.PRIMARY,
                                        color=ft.colors.ON_PRIMARY,
                                        style=_APP_BTN_STYLE,
                                        on_click=lambda e: on_pwa_install("Android") if on_pwa_install else None,
                                    ),
                                    ft.OutlinedButton(
                                        "Buka Simulator",
                                        icon=ft.icons.TERMINAL,
                                        style=ft.ButtonStyle(
                                            color=ft.colors.ON_SURFACE,
                                            side=ft.BorderSide(1, ft.colors.OUTLINE),
                                            shape=ft.RoundedRectangleBorder(radius=8),
                                            padding=ft.padding.symmetric(horizontal=16, vertical=12),
                                        ),
                                        on_click=lambda e: on_tryit_click("Python") if on_tryit_click else None,
                                    ),
                                ],
                                wrap=True,
                                spacing=8,
                                run_spacing=8,
                                alignment=ft.MainAxisAlignment.END if not mobile else ft.MainAxisAlignment.START,
                            )
                        ],
                        col={"xs": 12, "md": 4},
                        horizontal_alignment=ft.CrossAxisAlignment.END if not mobile else ft.CrossAxisAlignment.START,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=16,
                run_spacing=16,
            ),
        ),
    )


def create_course_card(title, desc, color_bg, on_select_course=None, idx: int = 1, full_width: bool = False):
    cta_row = ft.Row(
        [
            ft.Text(f"Pelajari {title}", size=13, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
            ft.Icon(ft.icons.ARROW_FORWARD, size=16, color=ft.colors.ON_SURFACE_VARIANT),
        ],
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    if full_width:
        return attach_hover(
            ft.Container(
                bgcolor=ft.colors.SURFACE,
                padding=20,
                border_radius=12,
                border=ft.border.all(1, ft.colors.OUTLINE),
                col={"xs": 12, "sm": 12, "md": 12, "lg": 12},
                on_click=lambda e: on_select_course(title) if on_select_course else None,
                ink=True,
                tooltip=f"Pelajari {title}",
                content=ft.Row(
                    [
                        ft.Row(
                            [
                                ft.Container(
                                    width=40,
                                    height=40,
                                    bgcolor=ft.colors.SURFACE_VARIANT,
                                    border=ft.border.all(1, ft.colors.OUTLINE),
                                    border_radius=8,
                                    alignment=ft.alignment.center,
                                    content=lang_logo(title, 24),
                                ),
                                ft.Column(
                                    [
                                        ft.Row(
                                            [
                                                ft.Text(title, size=16, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                                                keycap(f"{idx:02d}"),
                                                chip("Pustaka JavaScript"),
                                            ],
                                            spacing=8,
                                            wrap=True,
                                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        ft.Text(desc, color=ft.colors.ON_SURFACE_VARIANT, size=13),
                                    ],
                                    spacing=4,
                                    expand=True,
                                ),
                            ],
                            spacing=12,
                            expand=True,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        cta_row,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                    spacing=12,
                ),
            ),
            lift=True,
        )

    return attach_hover(
        ft.Container(
            bgcolor=ft.colors.SURFACE,
            padding=20,
            border_radius=12,
            border=ft.border.all(1, ft.colors.OUTLINE),
            col={"xs": 12, "sm": 6, "md": 4, "lg": 3},
            on_click=lambda e: on_select_course(title) if on_select_course else None,
            ink=True,
            tooltip=f"Pelajari {title}",
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.START,
                spacing=12,
                controls=[
                    ft.Row(
                        [
                            ft.Container(
                                width=40,
                                height=40,
                                bgcolor=ft.colors.SURFACE_VARIANT,
                                border=ft.border.all(1, ft.colors.OUTLINE),
                                border_radius=8,
                                alignment=ft.alignment.center,
                                content=lang_logo(title, 24),
                            ),
                            keycap(f"{idx:02d}"),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(title, size=17, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                    ft.Text(desc, color=ft.colors.ON_SURFACE_VARIANT, size=13),
                    cta_row,
                ],
            ),
        ),
        lift=True,
    )


def create_courses_grid(on_select_course=None, on_more_courses=None, page=None, mobile: bool = False):
    cards = [
        create_course_card(
            title,
            desc,
            bg,
            on_select_course,
            idx=i,
            full_width=(i > 12),
        )
        for i, (title, desc, bg) in enumerate(COURSES, 1)
    ]
    return ft.Container(
        padding=page_pad(page, mobile, vertical=32),
        bgcolor=ft.colors.BACKGROUND,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=20,
            controls=[
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Katalog Bahasa & Materi",
                                    size=24 if not mobile else 20,
                                    weight=ft.FontWeight.W_600,
                                    color=ft.colors.ON_SURFACE,
                                ),
                                ft.Text(
                                    "12 bahasa inti dengan pelajaran bertahap, contoh kode, dan latihan quiz.",
                                    size=14,
                                    color=ft.colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                            spacing=4,
                            expand=True,
                        ),
                        ft.OutlinedButton(
                            "Semua Tutorial ❯",
                            style=ft.ButtonStyle(
                                color=ft.colors.ON_SURFACE,
                                side=ft.BorderSide(1, ft.colors.OUTLINE),
                                shape=ft.RoundedRectangleBorder(radius=8),
                                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                            ),
                            on_click=lambda e: on_more_courses() if on_more_courses else None,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                ),
                ft.ResponsiveRow(spacing=16, run_spacing=16, controls=cards),
            ],
        ),
    )


def snippet_of_the_day(page, on_open_lesson, on_tryit, mobile: bool = False):
    items = [(k, i, l) for k, ls in LESSONS.items() for i, l in enumerate(ls)]
    key, idx, lesson = items[date.today().toordinal() % len(items)]
    lang = BY_KEY[key]
    return ft.Container(
        padding=page_pad(page, mobile, vertical=16),
        content=card(
            ft.Column(
                [
                    ft.Row(
                        [
                            section_heading("Kode Hari Ini", icon=ft.icons.CODE_ROUNDED),
                            ft.Row([keycap(lang["name"]), chip(lesson["title"])], spacing=8, wrap=True),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                    ),
                    code_block(page, lesson["code"], f"{lang['name']} - {lesson['title']}"),
                    ft.Row(
                        [
                            green_button("Coba Sendiri ❯", lambda e: on_tryit(lang["name"], lesson["code"])),
                            ft.TextButton("Pelajari pelajarannya ❯", on_click=lambda e: on_open_lesson(key, idx)),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                    ),
                ],
                spacing=16,
            ),
            bg=ft.colors.SURFACE,
            padding=24,
        ),
    )


def live_community_section(page, mobile: bool = False):
    return ft.Container(
        padding=page_pad(page, mobile, vertical=24),
        content=ft.Column(
            [
                section_heading("Pembaruan Komunitas Developer", icon=ft.icons.PUBLIC),
                ft.Text(
                    "Diambil langsung dari DEV Community dan GitHub, diperbarui otomatis.",
                    size=13,
                    color=ft.colors.ON_SURFACE_VARIANT,
                ),
                community_feed(page),
            ],
            spacing=12,
        ),
    )


def create_save_progress_section(on_primary_click=None, primary_label="Daftar Gratis", page=None, mobile: bool = False):
    def check_item(label: str) -> ft.Row:
        return ft.Row(
            [
                ft.Icon(ft.icons.CHECK_CIRCLE_OUTLINE, color=ft.colors.ON_SURFACE_VARIANT, size=18),
                ft.Text(label, size=13, color=ft.colors.ON_SURFACE),
            ],
            spacing=8,
        )

    return ft.Container(
        padding=page_pad(page, mobile, vertical=16),
        content=ft.Container(
            bgcolor=ft.colors.SURFACE_VARIANT,
            padding=ft.padding.symmetric(horizontal=24 if mobile else 32, vertical=24 if mobile else 32),
            border_radius=12,
            border=ft.border.all(1, ft.colors.OUTLINE),
            content=ft.ResponsiveRow(
                [
                    ft.Column(
                        [
                            ft.Text(
                                "Sinkronisasi Progres & Riwayat Evaluasi",
                                size=22 if not mobile else 18,
                                weight=ft.FontWeight.W_600,
                                color=ft.colors.ON_SURFACE,
                            ),
                            ft.Text(
                                "Simpan catatan modul selesai, skor terbaik tiap level quiz, dan sertifikat terverifikasi pada akun mahasiswa Anda.",
                                size=14,
                                color=ft.colors.ON_SURFACE_VARIANT,
                            ),
                            ft.Container(height=4),
                            check_item("Pencatatan progres modul lintas sesi"),
                            check_item("Riwayat skor quiz Beginner, Intermediate, dan Professional"),
                            check_item("Penerbitan sertifikat dengan kode verifikasi unik"),
                        ],
                        col={"xs": 12, "md": 7},
                        spacing=8,
                    ),
                    ft.Column(
                        [
                            ft.Container(
                                bgcolor=ft.colors.SURFACE,
                                padding=24,
                                border_radius=12,
                                border=ft.border.all(1, ft.colors.OUTLINE),
                                content=ft.Column(
                                    [
                                        ft.Text(
                                            "Akses Dasbor Belajar",
                                            weight=ft.FontWeight.W_600,
                                            size=17,
                                            color=ft.colors.ON_SURFACE,
                                        ),
                                        ft.Text(
                                            "Login atau daftar untuk membuka dashboard modul dan progres belajar.",
                                            size=13,
                                            color=ft.colors.ON_SURFACE_VARIANT,
                                        ),
                                        ft.Container(height=4),
                                        green_button(
                                            primary_label,
                                            lambda e: on_primary_click() if on_primary_click else None,
                                        ),
                                    ],
                                    spacing=12,
                                ),
                            )
                        ],
                        col={"xs": 12, "md": 5},
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=24,
                run_spacing=20,
            ),
        ),
    )


def create_career_spaces_sections(on_cert_click=None, on_spaces_click=None, page=None, mobile: bool = False):
    cert_card = ft.Container(
        bgcolor=ft.colors.SURFACE,
        padding=24,
        border_radius=12,
        border=ft.border.all(1, ft.colors.OUTLINE),
        col={"xs": 12, "md": 6},
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Sertifikat Kelulusan Terverifikasi",
                                    size=18,
                                    weight=ft.FontWeight.W_600,
                                    color=ft.colors.ON_SURFACE,
                                ),
                                ft.Text(
                                    "Capai skor minimal 70% pada ujian 20 soal untuk menerbitkan sertifikat berkode verifikasi.",
                                    size=13,
                                    color=ft.colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                            spacing=4,
                            expand=True,
                        ),
                        ft.Container(
                            width=40,
                            height=40,
                            border_radius=8,
                            bgcolor=ft.colors.SURFACE_VARIANT,
                            border=ft.border.all(1, ft.colors.OUTLINE),
                            alignment=ft.alignment.center,
                            content=ft.Icon(ft.icons.WORKSPACE_PREMIUM_OUTLINED, size=18, color=ft.colors.ON_SURFACE),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Container(height=8),
                dark_button("Buka Sertifikat ❯", lambda e: on_cert_click() if on_cert_click else None),
            ],
            spacing=8,
        ),
    )

    spaces_card = ft.Container(
        bgcolor=ft.colors.SURFACE,
        padding=24,
        border_radius=12,
        border=ft.border.all(1, ft.colors.OUTLINE),
        col={"xs": 12, "md": 6},
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Simulator Kode & Algoritma",
                                    size=18,
                                    weight=ft.FontWeight.W_600,
                                    color=ft.colors.ON_SURFACE,
                                ),
                                ft.Text(
                                    "Uji potongan kode secara aman dan amati langkah pencarian biner hingga pengurutan gabung.",
                                    size=13,
                                    color=ft.colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                            spacing=4,
                            expand=True,
                        ),
                        ft.Container(
                            width=40,
                            height=40,
                            border_radius=8,
                            bgcolor=ft.colors.SURFACE_VARIANT,
                            border=ft.border.all(1, ft.colors.OUTLINE),
                            alignment=ft.alignment.center,
                            content=ft.Icon(ft.icons.TERMINAL, size=18, color=ft.colors.ON_SURFACE),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Container(height=8),
                dark_button("Coba Ruang Kode", lambda e: on_spaces_click() if on_spaces_click else None),
            ],
            spacing=8,
        ),
    )

    return ft.Container(
        padding=page_pad(page, mobile, vertical=24),
        content=ft.ResponsiveRow([cert_card, spaces_card], spacing=16, run_spacing=16),
    )


def get_home_view(
    page,
    user=None,
    progress_text=None,
    on_tryit_click=None,
    on_search=None,
    on_roadmap_click=None,
    on_primary_click=None,
    on_pwa_install=None,
    on_select_course=None,
    on_more_courses=None,
    on_cert_click=None,
    on_spaces_click=None,
    on_footer_link=None,
    on_open_lesson=None,
):
    ui_lang = getattr(page, "_ug_lang", "id")
    mobile = (getattr(page, "width", None) or 1024) < 768
    label = "Buka Dasbor" if user else "Buat Akun Gratis"
    return ft.Column(
        controls=[
            create_hero_section(
                on_search=on_search,
                on_roadmap_click=on_roadmap_click,
                on_primary_click=on_primary_click,
                primary_label=label,
                progress_text=progress_text,
                page=page,
                mobile=mobile,
            ),
            create_app_banner(on_tryit_click=on_tryit_click, on_pwa_install=on_pwa_install, page=page, mobile=mobile),
            create_editor_section(on_tryit_click=on_tryit_click, ui_lang=ui_lang, page=page, mobile=mobile),
            create_courses_grid(on_select_course=on_select_course, on_more_courses=on_more_courses, page=page, mobile=mobile),
            snippet_of_the_day(page, on_open_lesson, on_tryit_click, mobile=mobile),
            live_community_section(page, mobile=mobile),
            create_save_progress_section(
                on_primary_click=on_primary_click,
                primary_label="Buka Dasbor" if user else "Daftar Gratis",
                page=page,
                mobile=mobile,
            ),
            create_career_spaces_sections(on_cert_click=on_cert_click, on_spaces_click=on_spaces_click, page=page, mobile=mobile),
            create_footer(on_footer_link=on_footer_link, page=page, mobile=mobile),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def get_tutorials_view(page: ft.Page, mobile: bool, on_open_lang, on_roadmap):
    cards = []
    for idx_num, l in enumerate(LANGS, 1):
        cards.append(
            card(
                col={"xs": 12, "sm": 6, "md": 4},
                padding=0,
                hoverable=True,
                content=ft.Column(
                    [
                        ft.Container(
                            bgcolor=ft.colors.SURFACE_VARIANT,
                            padding=ft.padding.symmetric(horizontal=20, vertical=16),
                            border=ft.border.only(bottom=ft.BorderSide(1, ft.colors.OUTLINE)),
                            border_radius=ft.border_radius.only(top_left=12, top_right=12),
                            content=ft.Row(
                                [
                                    ft.Row(
                                        [
                                            ft.Container(
                                                content=lang_logo(l["key"], 22),
                                                bgcolor=ft.colors.SURFACE,
                                                border=ft.border.all(1, ft.colors.OUTLINE),
                                                width=36,
                                                height=36,
                                                border_radius=8,
                                                alignment=ft.alignment.center,
                                            ),
                                            ft.Text(
                                                f"Tutorial {l['name']}",
                                                size=17,
                                                weight=ft.FontWeight.W_600,
                                                color=ft.colors.ON_SURFACE,
                                            ),
                                        ],
                                        spacing=12,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    ),
                                    keycap(f"{idx_num:02d}"),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                        ),
                        ft.Container(
                            padding=20,
                            content=ft.Column(
                                [
                                    ft.Text(l["tagline"], size=13, color=ft.colors.ON_SURFACE_VARIANT),
                                    ft.Row(
                                        [
                                            chip(l["level"]),
                                            chip(l["group"]),
                                            keycap(f"{len(LESSONS[l['key']])} pelajaran"),
                                        ],
                                        wrap=True,
                                        spacing=8,
                                    ),
                                    green_button("Mulai belajar ❯", lambda e, k=l["key"]: on_open_lang(k)),
                                ],
                                spacing=12,
                            ),
                        ),
                    ],
                    spacing=0,
                ),
            )
        )
    return ft.Column(
        [
            page_banner("Tutorial UG-Stack", "Pilih bahasa, belajar bertahap, lalu uji dengan quiz.", mobile),
            ft.Container(
                padding=page_pad(page, mobile),
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text("Bingung mulai dari mana?", size=14, color=ft.colors.ON_SURFACE_VARIANT),
                                ft.TextButton("Lihat Alur Belajar ❯", on_click=lambda e: on_roadmap()),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            wrap=True,
                        ),
                        ft.ResponsiveRow(cards, spacing=16, run_spacing=16),
                    ],
                    spacing=16,
                ),
            ),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def get_roadmap_view(page: ft.Page, mobile: bool, on_open_lang):
    tracks = []
    for t in ROADMAP:
        steps = []
        for n, (key, note) in enumerate(t["steps"], 1):
            lang = BY_KEY[key]
            steps.append(
                attach_hover(
                    ft.Container(
                        padding=ft.padding.symmetric(vertical=8, horizontal=12),
                        bgcolor=ft.colors.SURFACE_VARIANT,
                        border=ft.border.all(1, ft.colors.OUTLINE),
                        border_radius=8,
                        content=ft.Row(
                            [
                                keycap(f"{n:02d}"),
                                lang_logo(lang["key"], 20),
                                ft.Column(
                                    [
                                        ft.Text(lang["name"], size=14, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                                        ft.Text(note, size=12, color=ft.colors.ON_SURFACE_VARIANT),
                                    ],
                                    spacing=0,
                                    expand=True,
                                ),
                                ft.TextButton("Mulai ❯", on_click=lambda e, k=key: on_open_lang(k)),
                            ],
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=12,
                        ),
                    ),
                    lift=False,
                )
            )
        icon_name = _ROADMAP_ICONS.get(t["title"], ft.icons.ALT_ROUTE)
        tracks.append(
            card(
                col={"xs": 12, "md": 6},
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Icon(icon_name, size=18, color=ft.colors.ON_SURFACE_VARIANT),
                                ft.Text(t["title"], size=18, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                            ],
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Text(t["desc"], size=13, color=ft.colors.ON_SURFACE_VARIANT),
                        ft.Divider(height=8, color=ft.colors.OUTLINE),
                        *steps,
                    ],
                    spacing=8,
                ),
            )
        )
    return ft.Column(
        [
            page_banner(
                "Alur Belajar Pemrograman",
                "Tidak yakin harus mulai dari mana? Pilih jalur yang sesuai tujuan Anda.",
                mobile,
            ),
            ft.Container(padding=page_pad(page, mobile), content=ft.ResponsiveRow(tracks, spacing=16, run_spacing=16)),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def get_search_view(page: ft.Page, query: str, mobile: bool, on_search, on_open_lang, on_open_lesson, on_open_ref):
    box = ft.TextField(
        value=query or "",
        hint_text="Cari bahasa, konsep, atau sintaks...",
        prefix_icon=ft.icons.SEARCH,
        bgcolor=ft.colors.SURFACE,
        border_color=ft.colors.OUTLINE,
        color=ft.colors.ON_SURFACE,
        border_radius=8,
        expand=True,
        autofocus=not query,
    )
    box.on_submit = lambda e: on_search(box.value)
    bar = ft.Row([box, green_button("Cari", lambda e: on_search(box.value))], spacing=8)

    controls = [bar]
    q = (query or "").strip()
    if len(q) < 2:
        controls.append(ft.Text("Coba cari:", size=13, color=ft.colors.ON_SURFACE_VARIANT))
        controls.append(
            ft.Row(
                [
                    ft.OutlinedButton(
                        s,
                        style=ft.ButtonStyle(
                            shape=ft.RoundedRectangleBorder(radius=8),
                            side=ft.BorderSide(1, ft.colors.OUTLINE),
                            padding=ft.padding.symmetric(horizontal=12, vertical=8),
                        ),
                        on_click=lambda e, s=s: on_search(s),
                    )
                    for s in SUGGESTIONS
                ],
                wrap=True,
                spacing=8,
                run_spacing=8,
            )
        )
    else:
        res = search_content(q)
        total = len(res["languages"]) + len(res["lessons"]) + len(res["reference"])
        controls.append(ft.Text(f'{total} hasil di materi UG-Stack untuk "{q}"', size=14, color=ft.colors.ON_SURFACE_VARIANT))
        if res["languages"]:
            controls.append(section_heading("Bahasa"))
            controls.append(
                ft.Row(
                    [green_button(l["name"], lambda e, k=l["key"]: on_open_lang(k)) for l in res["languages"]],
                    wrap=True,
                    spacing=8,
                )
            )
        if res["lessons"]:
            controls.append(section_heading("Pelajaran"))
            for r in res["lessons"][:8]:
                controls.append(
                    card(
                        ft.Column(
                            [
                                ft.Row(
                                    [
                                        keycap(BY_KEY[r["lang"]]["name"]),
                                        ft.Text(r["title"], size=15, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                                    ],
                                    wrap=True,
                                    spacing=8,
                                ),
                                ft.Text(r["snippet"], size=12, color=ft.colors.ON_SURFACE_VARIANT),
                            ],
                            spacing=4,
                        ),
                        on_click=lambda e, r=r: on_open_lesson(r["lang"], r["index"]),
                    )
                )
        if res["reference"]:
            controls.append(section_heading("Ringkasan sintaks"))
            for r in res["reference"][:8]:
                controls.append(
                    card(
                        ft.Row(
                            [
                                keycap(BY_KEY[r["lang"]]["name"]),
                                keycap(r["syntax"]),
                                ft.Text(r["desc"], size=12, color=ft.colors.ON_SURFACE_VARIANT, expand=True),
                            ],
                            wrap=True,
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        padding=12,
                        on_click=lambda e, r=r: on_open_ref(r["lang"]),
                    )
                )
        if total == 0:
            controls.append(
                ft.Text(
                    "Tidak ada hasil di materi bawaan. Lihat hasil dari web di bawah.",
                    size=13,
                    color=ft.colors.ON_SURFACE_VARIANT,
                )
            )
        controls.append(ft.Divider(height=20, color=ft.colors.OUTLINE))
        controls.append(section_heading("Dari web (sumber tepercaya)", icon=ft.icons.PUBLIC))
        controls.append(
            ft.ResponsiveRow(
                [
                    source_panel(
                        page,
                        "Wikipedia",
                        ft.icons.MENU_BOOK_OUTLINED,
                        "Wikipedia",
                        "https://www.wikipedia.org",
                        lambda: ws.wikipedia_search(q, 4),
                        r_doc,
                        "Tidak ada artikel.",
                    ),
                    source_panel(
                        page,
                        "Stack Overflow",
                        ft.icons.FORUM_OUTLINED,
                        "Stack Overflow",
                        "https://stackoverflow.com",
                        lambda: ws.stackoverflow_search(q, None, 6),
                        r_so,
                        "Tidak ada pertanyaan.",
                    ),
                ],
                spacing=16,
                run_spacing=16,
            )
        )

    return ft.Column(
        [
            page_banner("Pencarian", "Cari di materi UG-Stack dan sumber tepercaya di web.", mobile),
            ft.Container(padding=page_pad(page, mobile), content=ft.Column(controls, spacing=12)),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def get_info_view(page: ft.Page, key: str, mobile: bool, on_home):
    info = INFO.get(key) or INFO["tentang"]
    return ft.Column(
        [
            page_banner(info["title"], "", mobile),
            ft.Container(
                padding=page_pad(page, mobile),
                content=ft.Column(
                    [
                        *[
                            card(
                                ft.Column(
                                    [
                                        ft.Text(h, size=18, weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE),
                                        ft.Text(t, size=14, color=ft.colors.ON_SURFACE_VARIANT),
                                    ],
                                    spacing=8,
                                )
                            )
                            for h, t in info["sections"]
                        ],
                        ft.Row([dark_button("❮ Beranda", lambda e: on_home())]),
                    ],
                    spacing=12,
                ),
            ),
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
