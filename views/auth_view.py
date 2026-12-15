import base64
import os
import tempfile
import threading
import time

import flet as ft

from components.i18n_ui import translate_tree
from components.ui import ANIM_FAST, attach_hover
from services import auth, sessions, settings
from services.i18n import translate

UPLOAD_DIR = os.path.join(tempfile.gettempdir(), "ugstack_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.environ.setdefault("FLET_SECRET_KEY", "ugstack-upload-secret-2026")
os.environ.setdefault("FLET_UPLOAD_DIR", UPLOAD_DIR)


def _encode_file_to_data_uri(fpath: str) -> str:
    with open(fpath, "rb") as fh:
        raw = fh.read()
    ext = os.path.splitext(fpath)[1].lower().lstrip(".") or "png"
    mime = "jpeg" if ext == "jpg" else ext
    return f"data:image/{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _install_upload_hook() -> None:
    try:
        from flet.fastapi.flet_upload import FletUpload
        if getattr(FletUpload, "_ug_hooked", False):
            return
        orig_handle = FletUpload.handle

        async def _wrapped_handle(self, request):
            await orig_handle(self, request)
            try:
                file_name = request.query_params.get("f", "")
                upload_dir = getattr(self, "_FletUpload__upload_dir", UPLOAD_DIR)
                full_path = os.path.realpath(os.path.join(upload_dir, file_name))
                if file_name.startswith("avatar__") and os.path.isfile(full_path):
                    stem = os.path.splitext(file_name)[0]
                    uname = stem[len("avatar__"):]
                    data_uri = _encode_file_to_data_uri(full_path)
                    auth.store_temp_avatar(uname, data_uri)
                    try:
                        os.remove(full_path)
                    except OSError:
                        pass
            except Exception:
                pass

        FletUpload.handle = _wrapped_handle
        FletUpload._ug_hooked = True
    except Exception:
        pass


_install_upload_hook()

PRESET_AVATARS = [
    ("Python", "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg"),
    ("React", "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg"),
    ("Java", "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg"),
    ("JavaScript", "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg"),
    ("HTML", "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/html5/html5-original.svg"),
    ("MySQL", "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg"),
]

_PRIMARY_BTN_STYLE = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=8),
    padding=ft.padding.symmetric(horizontal=20, vertical=12),
    elevation=0,
)

_OUTLINE_BTN_STYLE = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=8),
    side=ft.BorderSide(1, ft.colors.OUTLINE),
    padding=ft.padding.symmetric(horizontal=16, vertical=10),
    elevation=0,
)


def _sync_dialog_i18n(page: ft.Page) -> None:
    if getattr(page, "dialog", None) is not None:
        translate_tree(page.dialog, getattr(page, "_ug_lang", "id"))


def _keycap_badge(text: str) -> ft.Container:
    return ft.Container(
        bgcolor=ft.colors.SURFACE,
        border=ft.border.all(1, ft.colors.OUTLINE),
        border_radius=6,
        padding=ft.padding.symmetric(horizontal=8, vertical=4),
        content=ft.Text(
            text,
            size=11,
            weight=ft.FontWeight.W_600,
            font_family="monospace",
            color=ft.colors.ON_SURFACE_VARIANT,
        ),
    )


def _render_avatar_preview(username: str, avatar_str: str, size: int = 72) -> ft.Container:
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
        inner = ft.Text(initial, size=int(size * 0.4), weight=ft.FontWeight.W_600, color=ft.colors.ON_SURFACE)

    return ft.Container(
        width=size,
        height=size,
        border_radius=size // 2,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border=ft.border.all(1, ft.colors.OUTLINE),
        alignment=ft.alignment.center,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=inner,
    )


def open_change_password(page: ft.Page, user: dict, forced: bool = False, on_done=None):
    """Dialog ganti password. forced=True: tidak bisa ditutup sebelum berhasil (password sementara)."""
    old = ft.TextField(
        label="Password lama",
        password=True,
        can_reveal_password=True,
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        autofocus=True,
    )
    new = ft.TextField(
        label="Password baru (min. 8, huruf + angka)",
        password=True,
        can_reveal_password=True,
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    conf = ft.TextField(
        label="Ulangi password baru",
        password=True,
        can_reveal_password=True,
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    msg = ft.Text("", size=13, color=ft.colors.ERROR)
    width = max(260, min(384, (page.width or 400) - 64))

    def save(e=None):
        ok, text = auth.change_password(user["username"], old.value, new.value, conf.value)
        if ok:
            user["must_change"] = False
            try:
                page.client_storage.set("ugstack_pref_user", sessions.sign_user_backup(user))
            except Exception:
                pass
            page.dialog.open = False
            page.show_snack(text)
            if on_done:
                on_done()
            page.update()
        else:
            msg.value = text
            _sync_dialog_i18n(page)
            page.update()

    old.on_submit = save
    new.on_submit = save
    conf.on_submit = save
    note = "Password Anda masih sementara/bawaan. Ganti sekarang untuk melanjutkan." if forced else "Pilih password baru yang kuat."
    actions = [
        ft.ElevatedButton(
            "Simpan",
            bgcolor=ft.colors.PRIMARY,
            color=ft.colors.ON_PRIMARY,
            style=_PRIMARY_BTN_STYLE,
            on_click=save,
        )
    ]
    if not forced:
        actions.insert(0, ft.TextButton("Batal", on_click=lambda e: (setattr(page.dialog, "open", False), page.update())))
    page.dialog = ft.AlertDialog(
        modal=True,
        shape=ft.RoundedRectangleBorder(radius=12),
        title=ft.Text("Ganti Password", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(
            width=width,
            content=ft.Column(
                [ft.Text(note, size=13, color=ft.colors.ON_SURFACE_VARIANT), old, new, conf, msg],
                tight=True,
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=actions,
    )
    page.dialog.open = True
    _sync_dialog_i18n(page)
    page.update()


def open_change_username(page: ft.Page, user: dict, on_done=None):
    """Dialog ubah username, nama lengkap, dan email pemulihan OTP untuk mahasiswa/dosen."""
    cur_uname = str(user.get("username") or "").strip()
    cur_npm = str(user.get("npm") or "").strip()
    cur_fname = str(user.get("full_name") or "").strip()
    cur_email = str(user.get("email") or "").strip()

    uname_tf = ft.TextField(
        label="Username (4-20 huruf/angka/_)",
        value="" if (cur_npm and cur_uname.lower() == cur_npm.lower()) else cur_uname,
        hint_text=cur_uname,
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        autofocus=True,
    )
    fname_tf = ft.TextField(
        label="Nama Lengkap Mahasiswa (wajib)",
        value=cur_fname,
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        visible=user.get("role") == "mahasiswa" or bool(cur_fname),
    )
    email_tf = ft.TextField(
        label="Alamat email (untuk OTP lupa password)",
        value=cur_email,
        hint_text="nama@student.gunadarma.ac.id",
        keyboard_type=ft.KeyboardType.EMAIL,
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    msg = ft.Text("", size=13, color=ft.colors.ERROR)
    width = max(260, min(400, (page.width or 420) - 64))

    def save(e=None):
        candidate_uname = (uname_tf.value or "").strip() or cur_uname
        candidate_fname = (fname_tf.value or "").strip() if fname_tf.visible else None
        candidate_email = (email_tf.value or "").strip()
        ok, text = auth.change_username(cur_uname, candidate_uname, candidate_fname, candidate_email)
        if ok:
            user["username"] = candidate_uname
            if candidate_fname:
                user["full_name"] = " ".join(candidate_fname.split())
            if candidate_email:
                user["email"] = candidate_email.lower()
            else:
                user.pop("email", None)
            try:
                page.client_storage.set("ugstack_pref_user", sessions.sign_user_backup(user))
            except Exception:
                pass
            page.dialog.open = False
            page.show_snack(text)
            if on_done:
                on_done()
            page.update()
        else:
            msg.value = text
            _sync_dialog_i18n(page)
            page.update()

    uname_tf.on_submit = save
    fname_tf.on_submit = save
    email_tf.on_submit = save
    page.dialog = ft.AlertDialog(
        modal=True,
        shape=ft.RoundedRectangleBorder(radius=12),
        title=ft.Text("Ubah Profil Akun", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(
            width=width,
            content=ft.Column(
                [
                    ft.Text(
                        "Atur username tampilan dan tautkan email aktif untuk pemulihan password via OTP 6 digit.",
                        size=13,
                        color=ft.colors.ON_SURFACE_VARIANT,
                    ),
                    uname_tf,
                    fname_tf,
                    email_tf,
                    msg,
                ],
                tight=True,
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=[
            ft.TextButton("Batal", on_click=close_avatar),
            ft.ElevatedButton(
                "Simpan",
                bgcolor=ft.colors.PRIMARY,
                color=ft.colors.ON_PRIMARY,
                style=_PRIMARY_BTN_STYLE,
                on_click=save,
            ),
        ],
    )
    page.dialog.open = True
    _sync_dialog_i18n(page)
    page.update()


def open_change_avatar(page: ft.Page, user: dict, on_done=None):
    """Dialog unggah / ganti foto profil (mendukung FilePicker lokal, URL gambar, dan avatar preset)."""
    current_avatar = user.get("avatar") or auth.get_avatar(user["username"])
    state = {"avatar": current_avatar, "pending_upload": None, "closed": False}

    preview_holder = ft.Container(
        alignment=ft.alignment.center,
        content=_render_avatar_preview(user["username"], state["avatar"], 80),
    )
    url_tf = ft.TextField(
        label="URL Foto (https://...) atau data:image/...",
        value=current_avatar if current_avatar.startswith("http") else "",
        color=ft.colors.ON_SURFACE,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    msg = ft.Text("", size=12, color=ft.colors.ERROR)
    width = max(260, min(416, (page.width or 440) - 64))

    def refresh_preview(new_val: str):
        if state.get("closed") or not (getattr(page, "dialog", None) and page.dialog.open):
            return
        state["avatar"] = new_val
        preview_holder.content = _render_avatar_preview(user["username"], new_val, 80)
        msg.value = ""
        _sync_dialog_i18n(page)
        try:
            page.update()
        except Exception:
            pass

    def on_url_change(e):
        val = (url_tf.value or "").strip()
        if val:
            refresh_preview(val)

    url_tf.on_change = on_url_change

    def _try_consume_upload(check_db: bool = False) -> bool:
        target_name = state.get("pending_upload")
        if not target_name:
            return False
        data_uri = auth.pop_temp_avatar(user["username"], check_db=check_db)
        if not data_uri:
            dest_path = os.path.join(UPLOAD_DIR, target_name)
            if os.path.isfile(dest_path) and os.path.getsize(dest_path) > 0:
                try:
                    data_uri = _encode_file_to_data_uri(dest_path)
                    os.remove(dest_path)
                except OSError:
                    data_uri = ""
        if data_uri:
            state["pending_upload"] = None
            url_tf.value = ""
            refresh_preview(data_uri)
            return True
        return False

    def on_upload(e: ft.FilePickerUploadEvent):
        if getattr(e, "error", None):
            state["pending_upload"] = None
            msg.value = "Gagal membaca file foto."
            _sync_dialog_i18n(page)
            page.update()
            return
        prog = getattr(e, "progress", None)
        if prog is not None and prog >= 1.0:
            for idx_try in range(25):
                if _try_consume_upload(check_db=(idx_try in (0, 5, 15, 24))):
                    return
                time.sleep(0.05)

    def on_file_picked(e: ft.FilePickerResultEvent):
        if not e.files:
            return
        f = e.files[0]
        fsize = getattr(f, "size", 0) or 0
        if fsize > 3_000_000:
            msg.value = "Ukuran foto terlalu besar (maksimal 1 MB)."
            _sync_dialog_i18n(page)
            page.update()
            return
        fpath = getattr(f, "path", None)
        if fpath and os.path.isfile(fpath):
            try:
                if os.path.getsize(fpath) > 3_000_000:
                    msg.value = "Ukuran foto terlalu besar (maksimal 1 MB)."
                    _sync_dialog_i18n(page)
                    page.update()
                    return
                data_uri = _encode_file_to_data_uri(fpath)
                url_tf.value = ""
                refresh_preview(data_uri)
            except OSError:
                msg.value = "Gagal membaca file foto."
                _sync_dialog_i18n(page)
                page.update()
            return

        try:
            auth.pop_temp_avatar(user["username"], check_db=True)
            ext = os.path.splitext(getattr(f, "name", "") or "avatar.png")[1].lower().lstrip(".") or "png"
            target_name = f"avatar__{user['username']}.{ext}"
            dest_path = os.path.join(UPLOAD_DIR, target_name)
            if os.path.isfile(dest_path):
                try:
                    os.remove(dest_path)
                except OSError:
                    pass
            url_tf.value = ""
            state["pending_upload"] = target_name
            upload_url = page.get_upload_url(target_name, 120)
            try:
                picker.upload([ft.FilePickerUploadFile(f.name, upload_url=upload_url)])
            except AssertionError:
                pass

            def _watch():
                for _ in range(80):
                    if state.get("closed") or state.get("pending_upload") != target_name:
                        return
                    if _try_consume_upload(check_db=False):
                        return
                    time.sleep(0.08)

            threading.Thread(target=_watch, daemon=True).start()
        except Exception:
            state["pending_upload"] = None
            msg.value = "Di browser web, silakan tempel URL gambar atau pilih avatar di bawah."
            _sync_dialog_i18n(page)
            page.update()

    page._ug_avatar_on_result = on_file_picked
    page._ug_avatar_on_upload = on_upload
    picker = getattr(page, "_ug_avatar_picker", None)
    if picker is None:
        picker = ft.FilePicker(
            on_result=lambda e: getattr(page, "_ug_avatar_on_result", lambda _: None)(e),
            on_upload=lambda e: getattr(page, "_ug_avatar_on_upload", lambda _: None)(e),
        )
        page._ug_avatar_picker = picker
    if picker not in page.overlay:
        page.overlay.append(picker)

    def pick_file(e):
        try:
            url_tf.value = ""
            picker.pick_files(
                allow_multiple=False,
                allowed_extensions=["png", "jpg", "jpeg", "webp", "gif"],
            )
        except Exception:
            msg.value = "Silakan tempel URL gambar atau pilih avatar di bawah."
            _sync_dialog_i18n(page)
            page.update()

    preset_btns = [
        ft.OutlinedButton(
            label,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8),
                side=ft.BorderSide(1, ft.colors.OUTLINE),
                padding=ft.padding.symmetric(horizontal=12, vertical=8),
            ),
            on_click=lambda e, u=url: (setattr(url_tf, "value", u), refresh_preview(u)),
        )
        for label, url in PRESET_AVATARS
    ]

    def save(e=None):
        if state.get("pending_upload"):
            for idx_try in range(35):
                if _try_consume_upload(check_db=(idx_try in (0, 10, 25, 34))):
                    break
                time.sleep(0.05)
        candidate = state["avatar"] or (url_tf.value or "").strip()
        ok, text = auth.set_avatar(user["username"], candidate)
        if ok:
            state["pending_upload"] = None
            state["closed"] = True
            if candidate:
                user["avatar"] = candidate
            else:
                user.pop("avatar", None)
            try:
                page.client_storage.set("ugstack_pref_user", sessions.sign_user_backup(user))
            except Exception:
                pass
            page.dialog.open = False
            page.show_snack(text)
            if on_done:
                on_done()
            page.update()
        else:
            msg.value = text
            _sync_dialog_i18n(page)
            page.update()

    url_tf.on_submit = save

    def remove_photo(e):
        ok, text = auth.set_avatar(user["username"], "")
        if ok:
            state["pending_upload"] = None
            state["closed"] = True
            user.pop("avatar", None)
            try:
                page.client_storage.set("ugstack_pref_user", sessions.sign_user_backup(user))
            except Exception:
                pass
            page.dialog.open = False
            page.show_snack(text)
            if on_done:
                on_done()
            page.update()
        else:
            msg.value = text
            _sync_dialog_i18n(page)
            page.update()

    def close_avatar(e):
        state["pending_upload"] = None
        state["closed"] = True
        page.dialog.open = False
        page.update()

    page.dialog = ft.AlertDialog(
        modal=True,
        shape=ft.RoundedRectangleBorder(radius=12),
        title=ft.Text("Ubah Foto Profil", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(
            width=width,
            content=ft.Column(
                [
                    preview_holder,
                    ft.Row(
                        [
                            ft.ElevatedButton(
                                "Pilih File Foto",
                                icon=ft.icons.UPLOAD_FILE,
                                bgcolor=ft.colors.PRIMARY,
                                color=ft.colors.ON_PRIMARY,
                                style=_PRIMARY_BTN_STYLE,
                                on_click=pick_file,
                            ),
                            ft.OutlinedButton(
                                "Hapus Foto",
                                style=_OUTLINE_BTN_STYLE,
                                on_click=remove_photo,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        wrap=True,
                        spacing=8,
                    ),
                    url_tf,
                    ft.Text("Atau pilih avatar cepat:", size=12, color=ft.colors.ON_SURFACE_VARIANT),
                    ft.Row(preset_btns, wrap=True, spacing=8, run_spacing=8),
                    msg,
                ],
                tight=True,
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=[
            ft.TextButton("Batal", on_click=close_avatar),
            ft.ElevatedButton(
                "Simpan",
                bgcolor=ft.colors.PRIMARY,
                color=ft.colors.ON_PRIMARY,
                style=_PRIMARY_BTN_STYLE,
                on_click=save,
            ),
        ],
    )
    page.dialog.open = True
    _sync_dialog_i18n(page)
    page.update()


ROLE_CHOICES = [
    ("mahasiswa", "Mahasiswa", ft.icons.SCHOOL_OUTLINED),
    ("dosen", "Dosen", ft.icons.BADGE_OUTLINED),
]
ID_LABEL = {"mahasiswa": "NPM / Username", "dosen": "Username / NIDN"}
HINT = {
    "mahasiswa": "Masukkan nama lengkap, NPM, dan password Anda.",
    "dosen": "Akun dosen dibuat oleh admin. Gunakan username/NIDN dan password sementara dari admin.",
}
ADMIN_TAPS = 7


def open_admin_entry(page: ft.Page, on_login_success):
    """Dialog masuk khusus admin: kode berputar 60 detik dari generator admin."""
    username = ft.TextField(label="Username admin", value="admin", border_color=ft.colors.OUTLINE, border_radius=8)
    code = ft.TextField(
        label="Kode admin (16 karakter)",
        password=True,
        can_reveal_password=True,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        text_style=ft.TextStyle(font_family="monospace", size=14),
        autofocus=True,
    )
    message = ft.Text("", size=13, color=ft.colors.ERROR)
    width = max(260, min(384, (page.width or 400) - 64))

    def submit(e=None):
        ok, msg, user = auth.login_admin(username.value, code.value)
        if ok:
            page.dialog.open = False
            page.update()
            on_login_success(user)
        else:
            message.value = msg
            _sync_dialog_i18n(page)
            page.update()

    code.on_submit = submit
    page.dialog = ft.AlertDialog(
        modal=True,
        shape=ft.RoundedRectangleBorder(radius=12),
        title=ft.Text("Akses Khusus", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(
            width=width,
            content=ft.Column(
                [
                    ft.Text(
                        "Masukkan kode yang ditampilkan generator admin. Kode berganti setiap 60 detik dan hanya berlaku sekali.",
                        size=13,
                        color=ft.colors.ON_SURFACE_VARIANT,
                    ),
                    username,
                    code,
                    message,
                ],
                tight=True,
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=[
            ft.TextButton("Batal", on_click=close_avatar),
            ft.ElevatedButton(
                "Masuk",
                bgcolor=ft.colors.PRIMARY,
                color=ft.colors.ON_PRIMARY,
                style=_PRIMARY_BTN_STYLE,
                on_click=submit,
            ),
        ],
    )
    page.dialog.open = True
    _sync_dialog_i18n(page)
    page.update()


def open_forgot_password(
    page: ft.Page,
    default_role: str = "mahasiswa",
    initial_name: str = "",
    initial_id: str = "",
    initial_email: str = "",
):
    """Dialog Lupa Password 2 langkah berbasis kode OTP 6 digit via email (berlaku 5 menit)."""
    width = max(260, min(420, (page.width or 440) - 64))
    otp_state = {
        "email": (initial_email or "").strip(),
        "token": None,
        "cooldown_left": 0,
        "in_flight": False,
        "closed": False,
    }

    email_tf = ft.TextField(
        label="Alamat email terdaftar",
        hint_text="nama@student.gunadarma.ac.id",
        value=otp_state["email"],
        keyboard_type=ft.KeyboardType.EMAIL,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        autofocus=True,
    )
    otp_tf = ft.TextField(
        label="Kode OTP 6 digit",
        hint_text="000000",
        max_length=6,
        keyboard_type=ft.KeyboardType.NUMBER,
        text_style=ft.TextStyle(font_family="monospace", size=16, weight=ft.FontWeight.W_600),
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    new_pw_tf = ft.TextField(
        label="Password baru (min. 8, huruf + angka)",
        password=True,
        can_reveal_password=True,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    conf_pw_tf = ft.TextField(
        label="Konfirmasi password baru",
        password=True,
        can_reveal_password=True,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )

    feedback = ft.Text("", size=13, color=ft.colors.ERROR)
    info_note = ft.Text("", size=12, color=ft.colors.ON_SURFACE_VARIANT)
    loading_row = ft.Row(
        [
            ft.ProgressRing(width=16, height=16, stroke_width=2),
            ft.Text("Mengirim kode OTP...", size=12, color=ft.colors.ON_SURFACE_VARIANT),
        ],
        spacing=8,
        visible=False,
    )
    step_switcher = ft.AnimatedSwitcher(
        content=ft.Container(),
        transition=ft.AnimatedSwitcherTransition.FADE,
        duration=200,
        reverse_duration=150,
        switch_in_curve=ft.AnimationCurve.EASE_OUT_CUBIC,
        switch_out_curve=ft.AnimationCurve.DECELERATE,
    )

    resend_btn = ft.OutlinedButton(
        "Kirim ulang kode",
        icon=ft.icons.REFRESH,
        style=_OUTLINE_BTN_STYLE,
    )
    primary_btn = ft.ElevatedButton(
        "Kirim Kode OTP",
        bgcolor=ft.colors.PRIMARY,
        color=ft.colors.ON_PRIMARY,
        style=_PRIMARY_BTN_STYLE,
    )

    def _start_cooldown_timer():
        if not isinstance(page, ft.Page):
            return
        timer_tok = object()
        otp_state["token"] = timer_tok
        otp_state["cooldown_left"] = auth.OTP_RESEND_COOLDOWN_SECONDS
        resend_btn.disabled = True

        def _worker():
            rem = auth.OTP_RESEND_COOLDOWN_SECONDS
            while (
                rem > 0
                and not otp_state.get("closed")
                and otp_state.get("token") is timer_tok
                and getattr(page, "dialog", None)
                and page.dialog.open
            ):
                cur_l = getattr(page, "_ug_lang", "id")
                resend_btn.text = translate(f"Kirim ulang kode ({rem}d)", cur_l)
                try:
                    if getattr(resend_btn, "page", None):
                        resend_btn.update()
                except Exception:
                    return
                time.sleep(1.0)
                rem -= 1
            if not otp_state.get("closed") and otp_state.get("token") is timer_tok:
                cur_l = getattr(page, "_ug_lang", "id")
                resend_btn.disabled = False
                resend_btn.text = translate("Kirim ulang kode", cur_l)
                try:
                    if getattr(resend_btn, "page", None):
                        resend_btn.update()
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def _render_step_1(e=None):
        otp_state["token"] = None
        if otp_state["email"]:
            email_tf.value = otp_state["email"]
        feedback.value = ""
        feedback.color = ft.colors.ERROR
        loading_row.visible = False
        primary_btn.disabled = False
        primary_btn.text = "Kirim Kode OTP"
        primary_btn.on_click = _send_otp
        step_switcher.content = ft.Column(
            [
                ft.Text(
                    "Masukkan alamat email yang terdaftar pada akun Mahasiswa atau Dosen Anda untuk menerima kode OTP 6 digit.",
                    size=13,
                    color=ft.colors.ON_SURFACE_VARIANT,
                ),
                ft.Row([_keycap_badge("OTP 6 DIGIT"), _keycap_badge("BERLAKU 5 MENIT")], spacing=8, wrap=True),
                email_tf,
                loading_row,
                feedback,
            ],
            key="otp_step_1",
            tight=True,
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
        )
        _sync_dialog_i18n(page)
        page.update()

    def _render_step_2(status_msg: str):
        feedback.value = ""
        feedback.color = ft.colors.ERROR
        loading_row.visible = False
        primary_btn.disabled = False
        info_note.value = status_msg
        otp_tf.value = ""
        primary_btn.text = "Verifikasi & Simpan"
        primary_btn.on_click = _verify_otp
        step_switcher.content = ft.Column(
            [
                ft.Container(
                    bgcolor=ft.colors.SURFACE_VARIANT,
                    border=ft.border.all(1, ft.colors.OUTLINE),
                    border_radius=8,
                    padding=12,
                    content=ft.Column(
                        [
                            ft.Row(
                                [_keycap_badge("MASA BERLAKU 5 MENIT"), _keycap_badge("MAKS. 5 PERCOBAAN")],
                                spacing=8,
                                wrap=True,
                            ),
                            info_note,
                        ],
                        spacing=8,
                    ),
                ),
                otp_tf,
                new_pw_tf,
                conf_pw_tf,
                ft.Row(
                    [
                        resend_btn,
                        ft.TextButton("Ubah email", on_click=_render_step_1),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                    spacing=8,
                ),
                loading_row,
                feedback,
            ],
            key="otp_step_2",
            tight=True,
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
        )
        _start_cooldown_timer()
        _sync_dialog_i18n(page)
        page.update()

    def _run_otp_request(target_email: str, is_resend: bool):
        if otp_state["in_flight"]:
            return
        otp_state["in_flight"] = True
        loading_row.visible = True
        primary_btn.disabled = True
        resend_btn.disabled = True
        feedback.value = ""
        _sync_dialog_i18n(page)
        try:
            page.update()
        except Exception:
            pass

        def _finish(ok, msg, info):
            otp_state["in_flight"] = False
            if otp_state.get("closed") or not (getattr(page, "dialog", None) and page.dialog.open):
                return
            loading_row.visible = False
            primary_btn.disabled = False
            resend_btn.disabled = False
            if not ok:
                feedback.color = ft.colors.ERROR
                feedback.value = msg
                _sync_dialog_i18n(page)
                try:
                    page.update()
                except Exception:
                    pass
                return
            delivery = (info or {}).get("delivery", "")
            if delivery != "smtp":
                feedback.color = ft.colors.ERROR
                feedback.value = msg
                _sync_dialog_i18n(page)
                try:
                    page.update()
                except Exception:
                    pass
                return
            otp_state["email"] = target_email
            if is_resend:
                info_note.value = msg
                feedback.color = ft.colors.ON_SURFACE_VARIANT
                feedback.value = "Kode OTP baru telah diterbitkan."
                _start_cooldown_timer()
                _sync_dialog_i18n(page)
                try:
                    page.update()
                except Exception:
                    pass
            else:
                _render_step_2(msg)

        if isinstance(page, ft.Page):
            def _worker():
                ok, msg, info = auth.request_password_otp(target_email)
                _finish(ok, msg, info)

            threading.Thread(target=_worker, daemon=True).start()
        else:
            ok, msg, info = auth.request_password_otp(target_email)
            _finish(ok, msg, info)

    def _send_otp(e=None):
        target_email = (email_tf.value or "").strip()
        _run_otp_request(target_email, is_resend=False)

    def _resend_otp(e=None):
        target_email = otp_state["email"] or (email_tf.value or "").strip()
        _run_otp_request(target_email, is_resend=True)

    def _verify_otp(e=None):
        if otp_state["in_flight"]:
            return
        target_email = otp_state["email"] or (email_tf.value or "").strip()
        ok, msg = auth.verify_password_otp(
            target_email,
            otp_tf.value or "",
            new_pw_tf.value or "",
            conf_pw_tf.value or "",
        )
        if ok:
            otp_state["token"] = None
            otp_state["closed"] = True
            page.dialog.open = False
            page.show_snack(msg)
            page.update()
        else:
            feedback.color = ft.colors.ERROR
            feedback.value = msg
            _sync_dialog_i18n(page)
            page.update()

    resend_btn.on_click = _resend_otp
    email_tf.on_submit = _send_otp
    otp_tf.on_submit = _verify_otp
    new_pw_tf.on_submit = _verify_otp
    conf_pw_tf.on_submit = _verify_otp

    page.dialog = ft.AlertDialog(
        modal=True,
        shape=ft.RoundedRectangleBorder(radius=12),
        title=ft.Text("Lupa Password", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(width=width, content=step_switcher),
        actions=[
            ft.TextButton(
                "Batal",
                on_click=lambda e: (
                    otp_state.update({"token": None, "closed": True}),
                    setattr(page.dialog, "open", False),
                    page.update(),
                ),
            ),
            primary_btn,
        ],
    )
    page.dialog.open = True
    _render_step_1()


def open_redeem_reset_code(page: ft.Page, initial_id: str = ""):
    open_forgot_password(page, initial_email=initial_id if "@" in (initial_id or "") else "")


def get_auth_view(page: ft.Page, mode="login", role="mahasiswa", on_login_success=None, on_switch_mode=None, on_back=None):
    """mode: login/register. role: mahasiswa/dosen. Pendaftaran mandiri hanya untuk mahasiswa."""
    if role not in ("mahasiswa", "dosen"):
        role = "mahasiswa"
    if role != "mahasiswa":
        mode = "login"
    is_login = mode == "login"
    is_mhs = role == "mahasiswa"

    full_name_field = ft.TextField(
        label="Nama Lengkap Mahasiswa (wajib)",
        autofocus=is_mhs,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        visible=is_mhs,
    )
    npm_field = ft.TextField(
        label="NPM Mahasiswa (wajib)",
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        visible=is_mhs,
    )
    username = ft.TextField(
        label=ID_LABEL[role],
        autofocus=not is_mhs,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        visible=not is_mhs,
    )
    password = ft.TextField(
        label="Password",
        password=True,
        can_reveal_password=True,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
    )
    confirm = ft.TextField(
        label="Konfirmasi Password",
        password=True,
        can_reveal_password=True,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        visible=not is_login,
    )
    email_field = ft.TextField(
        label="Alamat email (opsional, untuk pemulihan OTP)",
        hint_text="nama@student.gunadarma.ac.id",
        keyboard_type=ft.KeyboardType.EMAIL,
        bgcolor=ft.colors.SURFACE_VARIANT,
        border_color=ft.colors.OUTLINE,
        border_radius=8,
        visible=not is_login,
    )
    message = ft.Text("", size=13, color=ft.colors.ERROR)

    def _on_name_change(e=None):
        if not (is_login and is_mhs):
            return
        val = (full_name_field.value or "").strip().lower()
        want_npm = val not in ("admin", "ugstack_admin_utama")
        if npm_field.visible != want_npm:
            npm_field.visible = want_npm
            try:
                page.update()
            except Exception:
                pass

    full_name_field.on_change = _on_name_change

    def show_error(text):
        message.value = text
        page.update()

    def submit(e=None):
        if is_login:
            if is_mhs:
                raw_name = (full_name_field.value or "").strip()
                raw_npm = (npm_field.value or "").strip()
                ok, msg, user = auth.login(
                    raw_npm or raw_name,
                    password.value,
                    expected_role="mahasiswa",
                    npm=raw_npm,
                    full_name=raw_name,
                )
            else:
                ok, msg, user = auth.login(username.value, password.value, expected_role=role)
            if ok:
                if on_login_success:
                    on_login_success(user)
            else:
                show_error(msg)
        else:
            ok, msg = auth.register(
                npm_field.value,
                password.value,
                confirm.value,
                npm=npm_field.value,
                full_name=full_name_field.value,
                require_identity=True,
                email=email_field.value,
            )
            if ok:
                page.show_snack(msg)
                if on_switch_mode:
                    on_switch_mode("login", "mahasiswa")
            else:
                show_error(msg)

    full_name_field.on_submit = submit
    npm_field.on_submit = submit
    username.on_submit = submit
    password.on_submit = submit
    confirm.on_submit = submit
    email_field.on_submit = submit

    def role_button(key, label, icon_name):
        active = key == role
        fg = ft.colors.ON_PRIMARY if active else ft.colors.ON_SURFACE
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(icon_name, size=18, color=fg),
                    ft.Text(label, size=14, weight=ft.FontWeight.W_600, color=fg),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
            ),
            bgcolor=ft.colors.PRIMARY if active else ft.colors.SURFACE_VARIANT,
            border=ft.border.all(1, ft.colors.PRIMARY if active else ft.colors.OUTLINE),
            padding=ft.padding.symmetric(vertical=12, horizontal=12),
            border_radius=8,
            alignment=ft.alignment.center,
            expand=True,
            ink=True,
            animate=ANIM_FAST,
            tooltip=label,
            on_click=lambda e, k=key: on_switch_mode("login", k) if on_switch_mode else None,
        )

    selector = ft.Row([role_button(k, l, ic) for k, l, ic in ROLE_CHOICES], spacing=8)
    title_text = {"mahasiswa": "Login Mahasiswa", "dosen": "Login Dosen"}[role] if is_login else "Daftar Akun Mahasiswa"
    can_register = role == "mahasiswa" and settings.registration_open()
    switch_controls = []
    if is_login:
        switch_controls.append(
            ft.TextButton(
                "Lupa password?",
                icon=ft.icons.LOCK_RESET,
                on_click=lambda e: open_forgot_password(page, default_role=role),
            )
        )
    if role == "mahasiswa" and is_login:
        switch_controls.append(
            ft.TextButton(
                "Belum punya akun? Daftar",
                visible=can_register,
                on_click=lambda e: on_switch_mode("register", "mahasiswa") if on_switch_mode else None,
            )
        )
        if not can_register:
            switch_controls.append(
                ft.Text(
                    "Pendaftaran mandiri ditutup. Hubungi admin untuk dibuatkan akun.",
                    size=12,
                    color=ft.colors.ON_SURFACE_VARIANT,
                )
            )
    elif not is_login:
        switch_controls.append(
            ft.TextButton(
                "Sudah punya akun? Login",
                on_click=lambda e: on_switch_mode("login", "mahasiswa") if on_switch_mode else None,
            )
        )

    taps = {"n": 0}

    def on_title_tap(e):
        taps["n"] += 1
        if taps["n"] >= ADMIN_TAPS:
            taps["n"] = 0
            open_admin_entry(page, on_login_success)

    title = ft.GestureDetector(
        content=ft.Text(title_text, size=24, weight=ft.FontWeight.W_700, color=ft.colors.ON_SURFACE),
        on_tap=on_title_tap,
    )
    auth_card = ft.Container(
        bgcolor=ft.colors.SURFACE,
        padding=32,
        border_radius=12,
        border=ft.border.all(1, ft.colors.OUTLINE),
        content=ft.Column(
            [
                *([selector] if is_login else []),
                title,
                ft.Text(
                    HINT[role]
                    if is_login
                    else "Isi nama lengkap dan NPM Anda. Password minimal 8 karakter (huruf dan angka).",
                    size=13,
                    color=ft.colors.ON_SURFACE_VARIANT,
                ),
                ft.Container(height=4),
                full_name_field,
                npm_field,
                username,
                password,
                confirm,
                email_field,
                message,
                ft.ElevatedButton(
                    "Masuk" if is_login else "Daftar",
                    bgcolor=ft.colors.PRIMARY,
                    color=ft.colors.ON_PRIMARY,
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(radius=8),
                        padding=ft.padding.symmetric(vertical=12, horizontal=20),
                        elevation=0,
                    ),
                    on_click=submit,
                ),
                *switch_controls,
                ft.TextButton("❮ Kembali ke Beranda", on_click=lambda e: on_back() if on_back else None),
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )

    return ft.Container(
        bgcolor=ft.colors.BACKGROUND,
        padding=ft.padding.symmetric(vertical=40, horizontal=16),
        content=ft.ResponsiveRow(
            [ft.Container(auth_card, col={"xs": 12, "sm": 10, "md": 6, "lg": 4})],
            alignment=ft.MainAxisAlignment.CENTER,
        ),
    )
