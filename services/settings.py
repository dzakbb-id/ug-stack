"""Pengaturan aplikasi yang bisa diubah admin."""
import os

from . import audit, storage
from .roles import is_admin
from .storage import StorageError
from .validators import validate_email

SETTINGS_FILE = "settings.json"
DEFAULTS = {"registration_open": True}


def get_settings() -> dict:
    data = storage.load_json(SETTINGS_FILE, {})
    return {**DEFAULTS, **(data if isinstance(data, dict) else {})}


def registration_open() -> bool:
    try:
        return bool(get_settings()["registration_open"])
    except StorageError:
        return True


def set_registration_open(actor, value: bool):
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengubah pengaturan."
    try:
        with storage.LOCK:
            data = get_settings()
            data["registration_open"] = bool(value)
            storage.save_json(SETTINGS_FILE, data)
    except StorageError as e:
        return False, str(e)
    audit.log(actor["username"], "PENGATURAN", f"pendaftaran mandiri {'dibuka' if value else 'ditutup'}")
    return True, "Pendaftaran mandiri " + ("dibuka." if value else "ditutup.")


def _parse_port(value, fallback: int = 465) -> int:
    try:
        port = int(str(value).strip())
    except (TypeError, ValueError):
        return fallback
    return port if 0 < port < 65536 else fallback


def _clean_password(host: str, password: str) -> str:
    # Gmail menampilkan App Password dalam 4 blok berspasi; password SMTP lain boleh mengandung spasi.
    pw = str(password or "").strip()
    return pw.replace(" ", "") if "gmail" in (host or "").lower() else pw


def get_smtp_config() -> dict:
    try:
        s = get_settings()
    except Exception:
        s = {}
    host = str(os.getenv("UG_SMTP_HOST") or s.get("smtp_host") or "smtp.gmail.com").strip()
    # Port yang salah ketik tidak boleh ikut menghapus kredensial: setiap nilai diurai terpisah.
    port = _parse_port(os.getenv("UG_SMTP_PORT") or s.get("smtp_port") or 465)
    user = str(os.getenv("UG_SMTP_USER") or s.get("smtp_user") or "").strip()
    pw = _clean_password(host, os.getenv("UG_SMTP_PASSWORD") or s.get("smtp_password") or "")
    if os.getenv("UG_SMTP_USER") and os.getenv("UG_SMTP_PASSWORD"):
        source = "env"
    elif s.get("smtp_user") and s.get("smtp_password"):
        source = "settings"
    else:
        source = "none"
    return {
        "smtp_host": host,
        "smtp_port": port,
        "smtp_user": user,
        "smtp_password": pw,
        "source": source,
        "configured": bool(host and user and pw),
        "has_saved_password": bool(s.get("smtp_password")),
    }


def set_smtp_config(actor, smtp_user: str, smtp_password: str, smtp_host: str = None, smtp_port=None):
    """Simpan konfigurasi SMTP. Password kosong berarti mempertahankan password yang sudah tersimpan."""
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengubah pengaturan."
    clean_user = (smtp_user or "").strip()
    if clean_user:
        ok_email, msg_email = validate_email(clean_user)
        if not ok_email:
            return False, msg_email
    raw_port = "" if smtp_port is None else str(smtp_port).strip()
    parsed_explicit_port = None
    if raw_port:
        try:
            port_num = int(raw_port)
        except ValueError:
            return False, "Port SMTP harus berupa angka antara 1 dan 65535."
        if not (1 <= port_num <= 65535):
            return False, "Port SMTP harus berupa angka antara 1 dan 65535."
        parsed_explicit_port = port_num
    try:
        with storage.LOCK:
            data = get_settings()
            clean_host = (smtp_host or "").strip() or str(data.get("smtp_host") or "smtp.gmail.com").strip() or "smtp.gmail.com"
            port_val = parsed_explicit_port if parsed_explicit_port is not None else _parse_port(data.get("smtp_port"), 465)
            clean_pass = _clean_password(clean_host, smtp_password)
            data["smtp_host"] = clean_host
            data["smtp_port"] = port_val
            data["smtp_user"] = clean_user
            if clean_pass:
                data["smtp_password"] = clean_pass
            elif not clean_user:
                data["smtp_password"] = ""
            storage.save_json(SETTINGS_FILE, data)
    except StorageError as e:
        return False, str(e)
    audit.log(actor["username"], "PENGATURAN", f"konfigurasi SMTP email ({clean_user or '-'})")
    return True, "Konfigurasi SMTP email berhasil disimpan."

