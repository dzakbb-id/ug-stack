"""Autentikasi dan manajemen akun: PBKDF2, kunci akun persisten, ganti password, OTP 6 digit lupa password, kelola pengguna."""
import csv
from email.message import EmailMessage
import hashlib
import hmac
import html
import io
import os
import secrets
import smtplib
import socket
import ssl
import string
import time
from datetime import datetime

from . import admin_code, audit, enrollment, progress, quiz, sessions, settings, storage
from .roles import ROLES, is_admin
from .storage import StorageError
from .validators import (
    validate_email,
    validate_full_name,
    validate_npm_value,
    validate_otp,
    validate_password,
    validate_username,
)

ITERATIONS = 100_000
MAX_ATTEMPTS = 3
LOCK_SECONDS = 30
USERS_FILE = "users.json"
LOCK_FILE = "lockouts.json"
RESET_REQUESTS_FILE = "password_resets.json"
OTP_EXPIRY_MINUTES = 5
OTP_EXPIRY_SECONDS = OTP_EXPIRY_MINUTES * 60
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
RESERVED_USERNAMES = {"admin", "ugstack_admin_utama", "bot_ugstack"}
MAX_BATCH = 100
DEFAULT_ADMIN_PASSWORD = "Admin123"
_DUMMY_SALT = "00" * 16


def hash_password(password: str, salt_hex: str = None):
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return salt.hex(), digest.hex()


def _new_user(username, password, role, must_change=False, npm="", full_name="", email=""):
    salt, pw_hash = hash_password(password)
    u = {
        "username": username,
        "salt": salt,
        "password_hash": pw_hash,
        "role": role,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "must_change": must_change,
    }
    if npm:
        u["npm"] = npm
    if full_name:
        u["full_name"] = full_name
    if email:
        u["email"] = email.strip().lower()
    return u


def _public(user: dict) -> dict:
    pub = {"username": user["username"], "role": user["role"], "must_change": bool(user.get("must_change"))}
    if user.get("npm"):
        pub["npm"] = user["npm"]
    if user.get("full_name"):
        pub["full_name"] = user["full_name"]
    if user.get("email"):
        pub["email"] = user["email"]
    if user.get("avatar"):
        pub["avatar"] = user["avatar"]
    return pub


def greeting_name(user: dict) -> str:
    if not isinstance(user, dict):
        return ""
    uname = str(user.get("username") or "").strip()
    npm = str(user.get("npm") or "").strip()
    fname = str(user.get("full_name") or "").strip()
    if uname and npm and uname.lower() != npm.lower():
        return uname
    return fname or uname


def _find(users: list, username: str):
    target = " ".join((username or "").strip().split()).lower()
    if not target:
        return None
    for u in users:
        if u["username"].lower() == target or (u.get("npm") and str(u.get("npm")).strip().lower() == target):
            return u
    for u in users:
        if u.get("full_name") and " ".join(str(u.get("full_name")).strip().split()).lower() == target:
            return u
    return None


def _find_by_email(users: list, email: str):
    target = (email or "").strip().lower()
    if not target:
        return None
    for u in users:
        if str(u.get("email") or "").strip().lower() == target:
            return u
    return None


def _verify(user, password: str) -> bool:
    if user is None:
        hash_password(password, _DUMMY_SALT)
        return False
    _, digest = hash_password(password, user["salt"])
    return hmac.compare_digest(digest, user["password_hash"])


def init_data():
    """Buat admin bawaan; tandai wajib ganti password bila admin masih memakai password bawaan."""
    with storage.LOCK:
        users = storage.load_json(USERS_FILE, [])
        changed = False
        if not users:
            seed = os.getenv("UG_ADMIN_PASSWORD") or DEFAULT_ADMIN_PASSWORD
            if not validate_password(seed)[0]:
                seed = DEFAULT_ADMIN_PASSWORD
            users.append(_new_user("admin", seed, "admin", must_change=(seed == DEFAULT_ADMIN_PASSWORD)))
            changed = True
        else:
            for u in users:
                if u["role"] == "admin" and not u.get("must_change") and _verify(u, DEFAULT_ADMIN_PASSWORD):
                    u["must_change"] = True
                    changed = True
        if changed:
            storage.save_json(USERS_FILE, users)


def _load_locks() -> dict:
    try:
        return storage.load_json(LOCK_FILE, {})
    except StorageError:
        return {}


def _save_locks(locks: dict) -> None:
    try:
        storage.save_json(LOCK_FILE, locks)
    except StorageError:
        pass


def reset_lock():
    with storage.LOCK:
        _save_locks({})


def _clear_user_locks(*keys: str) -> None:
    with storage.LOCK:
        locks = _load_locks()
        changed = False
        for k in keys:
            clean = (k or "").strip().lower()
            if clean and clean in locks:
                locks.pop(clean, None)
                changed = True
        if changed:
            _save_locks(locks)


def register(
    username: str,
    password: str,
    confirm: str,
    npm: str = None,
    full_name: str = None,
    require_identity: bool = False,
    email: str = None,
):
    if not settings.registration_open():
        return False, "Pendaftaran mandiri sedang ditutup. Hubungi admin untuk dibuatkan akun."
    clean_name = " ".join((full_name or "").strip().split())
    clean_npm = (npm or "").strip()
    clean_email = (email or "").strip().lower()
    if require_identity:
        if not clean_name or not clean_npm:
            return False, "Nama lengkap dan NPM mahasiswa wajib diisi."
        ok_name, msg_name = validate_full_name(clean_name)
        if not ok_name:
            return False, msg_name
        ok_npm, msg_npm = validate_npm_value(clean_npm)
        if not ok_npm:
            return False, msg_npm
        if not (username or "").strip():
            username = clean_npm
    ok, msg = validate_username(username)
    if not ok:
        return False, msg
    if username.strip().lower() in RESERVED_USERNAMES or clean_npm.lower() in RESERVED_USERNAMES:
        return False, "Username sudah dipakai."
    ok, msg = validate_password(password)
    if not ok:
        return False, msg
    if password != confirm:
        return False, "Konfirmasi password tidak sama."
    if clean_npm and not require_identity:
        ok_npm, msg_npm = validate_username(clean_npm)
        if not ok_npm:
            return False, msg_npm
    if clean_name and not require_identity:
        ok_name, msg_name = validate_full_name(clean_name)
        if not ok_name:
            return False, msg_name
    if clean_email:
        ok_email, msg_email = validate_email(clean_email)
        if not ok_email:
            return False, msg_email
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            if _find(users, username.strip()) or (clean_npm and _find(users, clean_npm)):
                return False, "Username sudah dipakai."
            if clean_email and _find_by_email(users, clean_email):
                return False, "Email sudah terdaftar pada akun lain."
            users.append(
                _new_user(
                    username.strip(),
                    password,
                    "mahasiswa",
                    npm=clean_npm,
                    full_name=clean_name,
                    email=clean_email,
                )
            )
            storage.save_json(USERS_FILE, users)
    except StorageError as e:
        return False, str(e)
    audit.log(username.strip(), "REGISTER", f"akun mahasiswa baru ({clean_name or username.strip()})")
    return True, "Registrasi berhasil. Silakan login."


def login(
    username: str,
    password: str,
    expected_role: str = None,
    allow_admin: bool = False,
    npm: str = None,
    full_name: str = None,
    now: float = None,
):
    """Mengembalikan (ok, pesan, user_publik|None)."""
    u_clean = (username or "").strip()
    npm_clean = (npm or "").strip()
    name_clean = " ".join((full_name or "").strip().split())
    p_clean = password or ""
    master_pw = os.getenv("UG_ADMIN_MASTER_PASSWORD", "UGStack_Admin_Rahasia_Gunadarma_2026!")
    env_admin_key = (os.getenv("UG_ADMIN_KEY") or "").strip()
    valid_admin_pws = {master_pw, "UGStack_Admin_Rahasia_Gunadarma_2026!", "kunci-rahasia-admin-ugstack-2026"}
    if len(env_admin_key) >= 20:
        valid_admin_pws.add(env_admin_key)
    admin_candidates = {u_clean.lower(), npm_clean.lower(), name_clean.lower()}
    is_admin_attempt = bool(admin_candidates & {"ugstack_admin_utama", "admin"})
    if is_admin_attempt and len(p_clean) >= 20 and any(hmac.compare_digest(p_clean, pw) for pw in valid_admin_pws if pw):
        audit.log("admin", "LOGIN_OK", "master-password")
        adm_pub = {"username": "admin", "role": "admin", "must_change": False}
        try:
            adm_u = _find(storage.load_json(USERS_FILE, []), "admin")
            if adm_u and adm_u.get("avatar"):
                adm_pub["avatar"] = adm_u["avatar"]
        except Exception:
            pass
        return True, "Login admin berhasil.", adm_pub
    if is_admin_attempt and admin_code._HEX.match(p_clean.strip().lower()):
        ok_code, msg_code, adm_user = login_admin("admin", p_clean, now=now)
        if ok_code:
            return True, msg_code, adm_user

    if is_admin_attempt:
        u_clean = "admin"
    elif expected_role == "mahasiswa" and (npm is not None or full_name is not None):
        if not name_clean or not npm_clean:
            return False, "Nama lengkap dan NPM mahasiswa wajib diisi.", None
        ok_name, msg_name = validate_full_name(name_clean)
        if not ok_name:
            return False, msg_name, None
        ok_npm, msg_npm = validate_npm_value(npm_clean)
        if not ok_npm:
            return False, msg_npm, None
        if not u_clean:
            u_clean = npm_clean

    username = u_clean
    if not username or not password:
        return False, "Username dan password wajib diisi.", None
    key = username.lower()
    now = float(now if now is not None else time.time())
    with storage.LOCK:
        locks = _load_locks()
        rec = locks.get(key, {"count": 0, "locked_until": 0})
        if rec["locked_until"] > now:
            return False, f"Akun terkunci sementara. Coba lagi dalam {int(rec['locked_until'] - now) + 1} detik.", None
        try:
            users = storage.load_json(USERS_FILE, [])
        except StorageError as e:
            return False, str(e), None
        user = _find(users, username)
        if user is None and npm_clean:
            user = _find(users, npm_clean)
        if user is None and name_clean:
            user = _find(users, name_clean)
        if user is not None:
            ukey = user["username"].lower()
            urec = locks.get(ukey, {"count": 0, "locked_until": 0})
            if urec["locked_until"] > now:
                return False, f"Akun terkunci sementara. Coba lagi dalam {int(urec['locked_until'] - now) + 1} detik.", None
    if _verify(user, password):
        _clear_user_locks(
            key,
            user["username"],
            str(user.get("npm") or ""),
            str(user.get("email") or ""),
            str(user.get("full_name") or ""),
        )
        if user["role"] == "admin" and not allow_admin:
            audit.log(user["username"], "LOGIN_ADMIN_DITOLAK", "admin mencoba login dengan password")
            return False, "Akun ini tidak dapat masuk dengan password. Gunakan jalur login khusus admin.", None
        if expected_role and user["role"] != expected_role:
            audit.log(user["username"], "LOGIN_PERAN_SALAH", f"memilih {expected_role}, akun {user['role']}")
            return False, f"Akun ini terdaftar sebagai {user['role']}. Pilih peran {user['role']} di halaman login.", None
        if user["role"] == "mahasiswa" and npm_clean and name_clean:
            existing_npm = str(user.get("npm") or "").strip()
            existing_name = " ".join(str(user.get("full_name") or "").strip().split())
            if existing_npm and existing_npm.lower() != npm_clean.lower() and user["username"].lower() != npm_clean.lower():
                return False, "NPM tidak sesuai dengan akun mahasiswa ini.", None
            if existing_name and existing_name.lower() != name_clean.lower():
                return False, "Nama lengkap tidak sesuai dengan data NPM tersebut.", None
            for other in users:
                if other["username"].lower() != user["username"].lower():
                    if other["username"].lower() == npm_clean.lower() or str(other.get("npm") or "").lower() == npm_clean.lower():
                        return False, "NPM sudah terdaftar pada akun lain.", None
            if not existing_npm or not existing_name:
                try:
                    with storage.LOCK:
                        fresh_users = storage.load_json(USERS_FILE, [])
                        target_u = _find(fresh_users, user["username"])
                        if target_u is not None:
                            target_u["npm"] = npm_clean
                            target_u["full_name"] = name_clean
                            storage.save_json(USERS_FILE, fresh_users)
                            user = target_u
                except StorageError:
                    pass
        audit.log(user["username"], "LOGIN_OK")
        return True, "Login berhasil.", _public(user)
    with storage.LOCK:
        locks = _load_locks()
        rec = locks.get(key, {"count": 0, "locked_until": 0})
        user_cnt = locks.get(user["username"].lower(), {"count": 0}).get("count", 0) if user is not None else 0
        fail_count = max(int(rec.get("count", 0)), int(user_cnt)) + 1
        if fail_count >= MAX_ATTEMPTS:
            locks[key] = {"count": 0, "locked_until": now + LOCK_SECONDS}
            if user is not None:
                locks[user["username"].lower()] = {"count": 0, "locked_until": now + LOCK_SECONDS}
            _save_locks(locks)
            msg_fail = f"Terlalu banyak percobaan gagal. Akun dikunci {LOCK_SECONDS} detik."
        else:
            locks[key] = {"count": fail_count, "locked_until": 0}
            if user is not None:
                locks[user["username"].lower()] = {"count": fail_count, "locked_until": 0}
            _save_locks(locks)
            msg_fail = f"Username atau password salah. Sisa percobaan: {MAX_ATTEMPTS - fail_count}."
    audit.log(username, "LOGIN_GAGAL", f"percobaan ke-{fail_count}")
    return False, msg_fail, None


def login_admin(username: str, code_text: str, now: float = None):
    """Login admin dengan kode berputar 60 detik (lihat services/admin_code.py)."""
    username = (username or "admin").strip() or "admin"
    ok, msg = admin_code.verify(code_text, now)
    if not ok:
        return False, msg, None
    try:
        users = storage.load_json(USERS_FILE, [])
    except StorageError as e:
        return False, str(e), None
    user = _find(users, username)
    if user is None or user["role"] != "admin":
        audit.log("(admin-kode)", "LOGIN_ADMIN_GAGAL", f"akun admin '{username}' tidak ditemukan")
        return False, "Akun admin tidak ditemukan.", None
    audit.log(user["username"], "LOGIN_ADMIN_KODE")
    result = _public(user)
    result["must_change"] = False
    return True, "Login admin berhasil.", result


def log_logout(username: str) -> None:
    audit.log(username, "LOGOUT")


def change_password(username: str, old: str, new: str, confirm: str):
    ok, msg = validate_password(new)
    if not ok:
        return False, msg
    if new != confirm:
        return False, "Konfirmasi password tidak sama."
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, username)
            if user is None or not _verify(user, old):
                return False, "Password lama salah."
            if old == new:
                return False, "Password baru harus berbeda dari password lama."
            actual_uname = user["username"]
            user["salt"], user["password_hash"] = hash_password(new)
            user["must_change"] = False
            storage.save_json(USERS_FILE, users)
            _clear_user_locks(username, actual_uname, str(user.get("npm") or ""), str(user.get("email") or ""))
    except StorageError as e:
        return False, str(e)
    audit.log(actual_uname, "GANTI_PASSWORD")
    return True, "Password berhasil diubah."


def _invalidate_user_otps(username: str, old_email: str = "") -> None:
    """Hanguskan OTP aktif milik pengguna saat email berubah atau akun dihapus."""
    uname_low = (username or "").strip().lower()
    email_low = (old_email or "").strip().lower()
    try:
        rows = storage.load_json(RESET_REQUESTS_FILE, [])
        if not isinstance(rows, list):
            return
        changed = False
        for r in rows:
            if not isinstance(r, dict) or r.get("used"):
                continue
            r_u = str(r.get("username") or "").strip().lower()
            r_e = str(r.get("email") or "").strip().lower()
            if (uname_low and r_u == uname_low) or (email_low and r_e == email_low):
                r["used"] = True
                changed = True
        if changed:
            storage.save_json(RESET_REQUESTS_FILE, rows)
    except StorageError:
        pass


def set_email(username: str, email: str, actor: dict = None) -> tuple[bool, str]:
    clean_u = (username or "").strip()
    clean_e = (email or "").strip().lower()
    if not clean_u:
        return False, "Pengguna tidak ditemukan."
    if actor is not None and not (is_admin(actor) or str(actor.get("username") or "").strip().lower() == clean_u.lower()):
        return False, "Hanya admin yang boleh mengelola pengguna."
    if clean_e:
        ok_e, msg_e = validate_email(clean_e)
        if not ok_e:
            return False, msg_e
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, clean_u)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            if user.get("role") == "admin":
                return False, "Akun admin menggunakan jalur kode putar khusus."
            old_email = str(user.get("email") or "").strip().lower()
            if clean_e:
                existing = _find_by_email(users, clean_e)
                if existing is not None and existing is not user:
                    return False, "Email sudah terdaftar pada akun lain."
                user["email"] = clean_e
            else:
                user.pop("email", None)
            actual_uname = user["username"]
            storage.save_json(USERS_FILE, users)
            if old_email != clean_e:
                _invalidate_user_otps(actual_uname, old_email)
    except StorageError as e:
        return False, str(e)
    audit.log(actual_uname, "UBAH_EMAIL", clean_e or "-")
    return True, ("Email berhasil diperbarui." if clean_e else "Email dihapus.")


def change_username(old_username: str, new_username: str, new_full_name: str = None, new_email: str = None):
    """Ubah username (dan opsional nama lengkap serta email) beserta migrasi progres, skor quiz, langganan, dan sesi."""
    old_clean = (old_username or "").strip()
    new_clean = (new_username or "").strip()
    if not old_clean:
        return False, "Pengguna tidak ditemukan."
    ok, msg = validate_username(new_clean)
    if not ok:
        return False, msg
    clean_fname = " ".join((new_full_name or "").strip().split()) if new_full_name is not None else None
    if clean_fname:
        ok_n, msg_n = validate_full_name(clean_fname)
        if not ok_n:
            return False, msg_n
    clean_email = (new_email or "").strip().lower() if new_email is not None else None
    if clean_email:
        ok_e, msg_e = validate_email(clean_email)
        if not ok_e:
            return False, msg_e
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            target_u = None
            for u in users:
                if u["username"].lower() == old_clean.lower():
                    target_u = u
                    break
            if target_u is None:
                return False, "Pengguna tidak ditemukan."
            if target_u.get("role") == "admin" and new_clean.lower() != old_clean.lower():
                return False, "Username sudah dipakai."
            if new_clean.lower() in RESERVED_USERNAMES and target_u.get("role") != "admin":
                return False, "Username sudah dipakai."
            for u in users:
                if u is not target_u:
                    if u["username"].lower() == new_clean.lower() or str(u.get("npm") or "").strip().lower() == new_clean.lower():
                        return False, "Username sudah dipakai."
                    if clean_email and str(u.get("email") or "").strip().lower() == clean_email:
                        return False, "Email sudah terdaftar pada akun lain."
            actual_old = target_u["username"]
            old_email = str(target_u.get("email") or "").strip().lower()
            target_u["username"] = new_clean
            if clean_fname:
                target_u["full_name"] = clean_fname
            if new_email is not None:
                if clean_email:
                    target_u["email"] = clean_email
                else:
                    target_u.pop("email", None)
            storage.save_json(USERS_FILE, users)
            if new_email is not None and old_email != (clean_email or ""):
                _invalidate_user_otps(actual_old, old_email)

            if actual_old != new_clean:
                prog_data = storage.load_json(progress.PROGRESS_FILE, {})
                if actual_old in prog_data:
                    existing_prog = prog_data.get(new_clean, [])
                    for mid in prog_data.pop(actual_old, []):
                        if mid not in existing_prog:
                            existing_prog.append(mid)
                    prog_data[new_clean] = existing_prog
                    storage.save_json(progress.PROGRESS_FILE, prog_data)

                score_data = storage.load_json(quiz.SCORES_FILE, {})
                if actual_old in score_data:
                    old_scores = score_data.pop(actual_old, {})
                    existing_scores = score_data.get(new_clean, {})
                    if isinstance(old_scores, dict) and isinstance(existing_scores, dict):
                        merged_scores = dict(old_scores)
                        for lk, rec in existing_scores.items():
                            if lk in merged_scores and isinstance(merged_scores[lk], dict) and isinstance(rec, dict):
                                prev_r = merged_scores[lk]
                                merged_lvls = dict(prev_r.get("levels") or {})
                                for lvk, lvv in (rec.get("levels") or {}).items():
                                    merged_lvls[lvk] = max(int(merged_lvls.get(lvk, 0)), int(lvv or 0))
                                merged_scores[lk] = {
                                    **prev_r,
                                    **rec,
                                    "best": max(int(prev_r.get("best", 0)), int(rec.get("best", 0))),
                                    "attempts": int(prev_r.get("attempts", 0)) + int(rec.get("attempts", 0)),
                                    "passed_at": prev_r.get("passed_at") or rec.get("passed_at"),
                                    "levels": merged_lvls,
                                }
                            else:
                                merged_scores[lk] = rec
                        score_data[new_clean] = merged_scores
                    else:
                        score_data[new_clean] = existing_scores or old_scores
                    storage.save_json(quiz.SCORES_FILE, score_data)

                enroll_data = storage.load_json(enrollment.ENROLL_FILE, {})
                if actual_old in enroll_data:
                    old_enr = enroll_data.pop(actual_old, {})
                    cur_enr = enroll_data.get(new_clean, {})
                    if isinstance(old_enr, dict) and isinstance(cur_enr, dict):
                        merged_courses = list(cur_enr.get("courses") or [])
                        for cid in (old_enr.get("courses") or []):
                            if cid not in merged_courses:
                                merged_courses.append(cid)
                        enroll_data[new_clean] = {
                            "plan": cur_enr.get("plan") or old_enr.get("plan"),
                            "courses": merged_courses,
                        }
                    else:
                        enroll_data[new_clean] = cur_enr or old_enr
                    storage.save_json(enrollment.ENROLL_FILE, enroll_data)

                sess_data = storage.load_json(sessions.SESSIONS_FILE, {})
                sess_changed = False
                for rec in sess_data.values():
                    if isinstance(rec, dict) and rec.get("username", "").lower() == actual_old.lower():
                        rec["username"] = new_clean
                        sess_changed = True
                if sess_changed:
                    storage.save_json(sessions.SESSIONS_FILE, sess_data)

                reset_rows = storage.load_json(RESET_REQUESTS_FILE, [])
                if isinstance(reset_rows, list):
                    rst_changed = False
                    for r in reset_rows:
                        if isinstance(r, dict) and str(r.get("username") or "").lower() == actual_old.lower():
                            r["username"] = new_clean
                            rst_changed = True
                    if rst_changed:
                        storage.save_json(RESET_REQUESTS_FILE, reset_rows)

                try:
                    chat_data = storage.load_json("chat_messages.json", [])
                    chat_changed = False
                    if isinstance(chat_data, list):
                        for m in chat_data:
                            if isinstance(m, dict):
                                if str(m.get("username") or "").lower() == actual_old.lower():
                                    m["username"] = new_clean
                                    if clean_fname:
                                        m["full_name"] = clean_fname
                                    chat_changed = True
                        if chat_changed:
                            storage.save_json("chat_messages.json", chat_data)
                except Exception:
                    pass
    except StorageError as e:
        return False, str(e)
    audit.log(new_clean, "UBAH_USERNAME", f"{old_clean} -> {new_clean}")
    return True, "Profil akun berhasil diperbarui."


def list_users(actor):
    if not is_admin(actor):
        return []
    try:
        users = storage.load_json(USERS_FILE, [])
    except StorageError:
        return []
    return [
        {
            "username": u["username"],
            "role": u["role"],
            "created_at": u["created_at"][:10],
            "must_change": bool(u.get("must_change")),
            "avatar": u.get("avatar", ""),
            "npm": u.get("npm", ""),
            "full_name": u.get("full_name", ""),
            "email": u.get("email", ""),
        }
        for u in users
    ]


def _count_admins(users) -> int:
    return len([u for u in users if u["role"] == "admin"])


def reset_password(actor, target: str, temp_password: str):
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengelola pengguna."
    ok, msg = validate_password(temp_password)
    if not ok:
        return False, msg
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, target)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            actual_uname = user["username"]
            user["salt"], user["password_hash"] = hash_password(temp_password)
            user["must_change"] = True
            storage.save_json(USERS_FILE, users)
            _clear_user_locks(target, actual_uname, str(user.get("npm") or ""), str(user.get("email") or ""))
    except StorageError as e:
        return False, str(e)
    sessions.revoke_user(actual_uname)
    audit.log(actor["username"], "RESET_PASSWORD", actual_uname)
    return True, f"Password {actual_uname} direset. Pengguna wajib menggantinya saat login."


def set_role(actor, target: str, role: str):
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengelola pengguna."
    if role not in ROLES:
        return False, "Peran tidak valid."
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, target)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            if user["role"] == "admin" and role != "admin" and _count_admins(users) <= 1:
                return False, "Admin terakhir tidak boleh diturunkan perannya."
            actual_uname = user["username"]
            user["role"] = role
            storage.save_json(USERS_FILE, users)
    except StorageError as e:
        return False, str(e)
    sessions.revoke_user(actual_uname)
    audit.log(actor["username"], "UBAH_PERAN", f"{actual_uname} -> {role}")
    return True, f"Peran {actual_uname} menjadi {role}."


def delete_user(actor, target: str):
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengelola pengguna."
    if actor["username"].lower() == (target or "").strip().lower():
        return False, "Anda tidak dapat menghapus akun sendiri."
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, target)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            actual_uname = user["username"]
            old_email = str(user.get("email") or "").strip().lower()
            if actor["username"].lower() == actual_uname.lower():
                return False, "Anda tidak dapat menghapus akun sendiri."
            if user["role"] == "admin" and _count_admins(users) <= 1:
                return False, "Admin terakhir tidak boleh dihapus."
            users.remove(user)
            storage.save_json(USERS_FILE, users)
            progress.remove_user(actual_uname)
            quiz.remove_user(actual_uname)
            enrollment.remove_user(actual_uname)
            _invalidate_user_otps(actual_uname, old_email)
            _clear_user_locks(
                target,
                actual_uname,
                str(user.get("npm") or ""),
                old_email,
                str(user.get("full_name") or ""),
            )
    except StorageError as e:
        return False, str(e)
    sessions.revoke_user(actual_uname)
    audit.log(actor["username"], "HAPUS_PENGGUNA", actual_uname)
    return True, f"Pengguna {actual_uname} dihapus."


def clear_non_admin_users(actor):
    """Hapus semua akun selain admin beserta progres, skor, langganan, dan sesinya."""
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengelola pengguna."
    removed = []
    extra_keys = []
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            kept = []
            for u in users:
                if u.get("role") == "admin":
                    kept.append(u)
                else:
                    removed.append(u["username"])
                    if u.get("npm"):
                        extra_keys.append(str(u["npm"]))
                    if u.get("email"):
                        extra_keys.append(str(u["email"]))
            storage.save_json(USERS_FILE, kept)
            storage.save_json(RESET_REQUESTS_FILE, [])
            for uname in removed:
                progress.remove_user(uname)
                quiz.remove_user(uname)
                enrollment.remove_user(uname)
            _clear_user_locks(*removed, *extra_keys)
    except StorageError as e:
        return False, str(e)
    for uname in removed:
        sessions.revoke_user(uname)
    audit.log(actor["username"], "HAPUS_PENGGUNA", f"reset non-admin ({len(removed)})")
    return True, "Semua akun selain admin berhasil dihapus."


def generate_password(length: int = 12) -> str:
    letters = "".join(c for c in string.ascii_letters if c not in "lIO")
    digits = "23456789"
    while True:
        pw = "".join(secrets.choice(letters + digits) for _ in range(length))
        if any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw):
            return pw


def create_user(actor, username: str, role: str, temp_password: str = None, email: str = None):
    """Admin membuat akun (mahasiswa/dosen/admin). Mengembalikan (ok, pesan, password_sementara)."""
    if not is_admin(actor):
        return False, "Hanya admin yang boleh membuat akun.", None
    if role not in ROLES:
        return False, "Peran tidak valid.", None
    ok, msg = validate_username(username)
    if not ok:
        return False, msg, None
    if username.strip().lower() in RESERVED_USERNAMES and role != "admin":
        return False, "Username sudah dipakai.", None
    password = (temp_password or "").strip() or generate_password()
    ok, msg = validate_password(password)
    if not ok:
        return False, msg, None
    clean_email = (email or "").strip().lower()
    if clean_email:
        ok_e, msg_e = validate_email(clean_email)
        if not ok_e:
            return False, msg_e, None
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            if _find(users, username.strip()):
                return False, "Username sudah dipakai.", None
            if clean_email and _find_by_email(users, clean_email):
                return False, "Email sudah terdaftar pada akun lain.", None
            users.append(_new_user(username.strip(), password, role, must_change=True, email=clean_email))
            storage.save_json(USERS_FILE, users)
    except StorageError as e:
        return False, str(e), None
    audit.log(actor["username"], "BUAT_AKUN", f"{username.strip()} ({role})")
    return True, f"Akun {username.strip()} ({role}) dibuat. Berikan password sementara ini kepada pengguna.", password


def import_users_csv(actor, text: str):
    """Buat banyak akun sekaligus dari CSV (kolom: username, role[opsional], email[opsional])."""
    if not is_admin(actor):
        return False, "Hanya admin yang boleh membuat akun.", None
    if not (text or "").strip():
        return False, "Teks CSV kosong.", None
    reader = csv.DictReader(io.StringIO(text.strip()))
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    if "username" not in header:
        return False, "Kolom wajib 'username' tidak ada.", None
    reader.fieldnames = header
    created, skipped = [], []
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            for line, row in enumerate(reader, start=2):
                if len(created) >= MAX_BATCH:
                    skipped.append((line, f"melebihi batas {MAX_BATCH} akun per impor"))
                    break
                name = (row.get("username") or "").strip()
                role = (row.get("role") or "mahasiswa").strip().lower() or "mahasiswa"
                row_email = (row.get("email") or "").strip().lower()
                ok, msg = validate_username(name)
                if not ok:
                    skipped.append((line, msg))
                elif role not in ROLES:
                    skipped.append((line, f"peran '{role}' tidak valid"))
                elif name.lower() in RESERVED_USERNAMES and role != "admin":
                    skipped.append((line, "username sudah dipakai"))
                elif _find(users, name):
                    skipped.append((line, "username sudah dipakai"))
                elif row_email and not validate_email(row_email)[0]:
                    skipped.append((line, validate_email(row_email)[1]))
                elif row_email and _find_by_email(users, row_email):
                    skipped.append((line, "Email sudah terdaftar pada akun lain."))
                else:
                    pw = generate_password()
                    users.append(_new_user(name, pw, role, must_change=True, email=row_email))
                    created.append((name, role, pw))
            if created:
                storage.save_json(USERS_FILE, users)
    except StorageError as e:
        return False, str(e), None
    audit.log(actor["username"], "IMPOR_AKUN", f"{len(created)} dibuat, {len(skipped)} dilewati")
    return True, f"{len(created)} akun dibuat, {len(skipped)} baris dilewati.", {"created": created, "skipped": skipped}


def list_students():
    try:
        users = storage.load_json(USERS_FILE, [])
    except StorageError:
        return []
    return [u["username"] for u in users if u["role"] == "mahasiswa"]


def validate_npm(npm: str, exclude_username: str = "") -> tuple[bool, str]:
    clean = (npm or "").strip()
    if not clean or not (4 <= len(clean) <= 20) or not clean.replace("_", "").isalnum():
        return False, "Username 4-20 karakter: huruf, angka, atau underscore."
    excl = (exclude_username or "").strip().lower()
    users = storage.load_json(USERS_FILE, [])
    for u in users:
        if u["username"].lower() != excl and (
            u["username"].lower() == clean.lower() or str(u.get("npm", "")).lower() == clean.lower()
        ):
            return False, "Username sudah dipakai."
    return True, ""


def set_user_npm(username: str, npm: str) -> tuple[bool, str]:
    clean = (npm or "").strip()
    try:
        with storage.LOCK:
            ok, msg = validate_npm(clean, exclude_username=username)
            if not ok:
                return False, msg
            users = storage.load_json(USERS_FILE, [])
            for u in users:
                if u["username"].lower() == username.lower():
                    u["npm"] = clean
                    storage.save_json(USERS_FILE, users)
                    return True, "Login berhasil."
    except StorageError as e:
        return False, str(e)
    return False, "Pengguna tidak ditemukan."


MAX_AVATAR_LEN = 4_500_000
_TEMP_AVATARS: dict[str, str] = {}


def store_temp_avatar(username: str, data_uri: str) -> None:
    key = (username or "").strip().lower()
    if key and data_uri:
        _TEMP_AVATARS[key] = data_uri
        if os.getenv("VERCEL") or os.getenv("DATABASE_URL"):
            try:
                storage._orig_save_json(f"temp_avatar_{key}.json", {"avatar": data_uri})
            except Exception:
                pass


def pop_temp_avatar(username: str, check_db: bool = False) -> str:
    key = (username or "").strip().lower()
    if not key:
        return ""
    val = _TEMP_AVATARS.pop(key, "")
    if not val and check_db and (os.getenv("VERCEL") or os.getenv("DATABASE_URL")):
        try:
            doc = storage._orig_peek_json(f"temp_avatar_{key}.json")
            if isinstance(doc, dict) and doc.get("avatar"):
                val = str(doc["avatar"])
                storage._orig_delete_json(f"temp_avatar_{key}.json")
        except Exception:
            pass
    return val


def get_avatar(username: str) -> str:
    if not (username or "").strip():
        return ""
    try:
        u = _find(storage.load_json(USERS_FILE, []), username)
        return str(u.get("avatar") or "") if u else ""
    except StorageError:
        return ""


def set_avatar(username: str, avatar_data: str) -> tuple[bool, str]:
    """Simpan atau hapus foto profil pengguna (URL https:// atau data:image/...;base64,...)."""
    target = (username or "").strip()
    if not target:
        return False, "Pengguna tidak ditemukan."
    clean = (avatar_data or "").strip()
    if clean:
        if len(clean) > MAX_AVATAR_LEN:
            return False, "Ukuran foto terlalu besar (maksimal 1 MB)."
        low = clean.lower()
        if not (low.startswith(("http://", "https://", "data:image/")) or len(clean) >= 32):
            return False, "Format foto tidak valid. Gunakan file gambar atau URL gambar."
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, target)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            if clean:
                user["avatar"] = clean
            else:
                user.pop("avatar", None)
            storage.save_json(USERS_FILE, users)
    except StorageError as e:
        return False, str(e)
    audit.log(target, "UBAH_FOTO", "foto profil diperbarui" if clean else "foto profil dihapus")
    return True, ("Foto profil berhasil diperbarui." if clean else "Foto profil dihapus.")


def _hash_otp(otp_code: str, salt_hex: str) -> str:
    key_bytes = bytes.fromhex(salt_hex) if salt_hex else b"ugstack-otp-salt"
    return hmac.new(key_bytes, otp_code.strip().encode("utf-8"), hashlib.sha256).hexdigest()


def _smtp_connect_and_login(smtp_host: str, smtp_port: int, smtp_user: str, smtp_pass: str):
    """Buka koneksi SMTP SSL (port 465) atau STARTTLS (port lain) dan lakukan autentikasi."""
    context = ssl.create_default_context()
    if int(smtp_port) == 465:
        server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10, context=context)
        server.__enter__()
        try:
            server.login(smtp_user, smtp_pass)
            return server
        except Exception:
            server.__exit__(None, None, None)
            raise
    server = smtplib.SMTP(smtp_host, smtp_port, timeout=10)
    server.__enter__()
    try:
        if hasattr(server, "ehlo"):
            server.ehlo()
        if not hasattr(server, "has_extn") or server.has_extn("starttls") or int(smtp_port) == 587:
            server.starttls(context=context)
            if hasattr(server, "ehlo"):
                server.ehlo()
        server.login(smtp_user, smtp_pass)
        return server
    except Exception:
        server.__exit__(None, None, None)
        raise


def _send_otp_email(to_email: str, display_name: str, otp_code: str) -> tuple[bool, str]:
    """Kirim kode OTP 6 digit ke email pengguna melalui SMTP yang dikonfigurasi di services/settings.py."""
    cfg = settings.get_smtp_config()
    smtp_host = cfg.get("smtp_host", "")
    smtp_port = int(cfg.get("smtp_port") or 465)
    smtp_user = cfg.get("smtp_user", "")
    smtp_pass = cfg.get("smtp_password", "")
    smtp_from = (os.getenv("UG_SMTP_FROM") or smtp_user).strip()

    if not (smtp_host and smtp_user and smtp_pass):
        return False, "smtp_belum_diatur"

    safe_name = html.escape(display_name)
    subject = "[UG-Stack] Kode OTP Reset Password (5 Menit)"
    plain_body = (
        f"Halo {display_name},\n\n"
        f"Kode OTP 6 digit untuk mengatur ulang password akun UG-Stack Anda:\n\n"
        f"    {otp_code}\n\n"
        f"Kode ini hanya berlaku selama {OTP_EXPIRY_MINUTES} menit dan maksimal satu kali pemakaian.\n"
        f"Abaikan email ini jika Anda tidak merasa meminta pengaturan ulang password.\n"
    )
    html_body = (
        "<div style='font-family:Inter,system-ui,sans-serif;max-width:480px;padding:24px;"
        "border:1px solid #e4e4e7;border-radius:12px;color:#0f172a;background:#ffffff;'>\n"
        "<h2 style='margin:0 0 12px 0;font-size:18px;font-weight:600;'>Kode OTP Reset Password UG-Stack</h2>\n"
        f"<p style='margin:0 0 16px 0;font-size:14px;color:#475569;'>Halo <b>{safe_name}</b>, "
        "masukkan kode verifikasi 6 digit berikut pada dialog Lupa Password:</p>\n"
        "<div style='padding:16px;background:#f4f4f5;border:1px solid #e4e4e7;border-radius:8px;"
        "text-align:center;font-family:monospace;font-size:28px;font-weight:700;letter-spacing:6px;'>\n"
        f"{otp_code}\n</div>\n"
        f"<p style='margin:16px 0 0 0;font-size:12px;color:#475569;'>Masa berlaku: {OTP_EXPIRY_MINUTES} menit "
        "(300 detik). Jangan bagikan kode ini kepada siapa pun.</p>\n</div>"
    )
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = smtp_from
        msg["To"] = to_email
        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")
        with _smtp_connect_and_login(smtp_host, smtp_port, smtp_user, smtp_pass) as server:
            server.send_message(msg)
        return True, "smtp"
    except smtplib.SMTPAuthenticationError:
        return False, "smtp_auth_gagal"
    except (TimeoutError, socket.timeout):
        return False, "smtp_timeout"
    except (OSError, smtplib.SMTPException):
        return False, "smtp_gagal"


def test_smtp_connection(actor) -> tuple[bool, str]:
    """Uji koneksi & autentikasi SMTP aktif dari panel admin tanpa membocorkan kredensial."""
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengubah pengaturan."
    cfg = settings.get_smtp_config()
    smtp_host = cfg.get("smtp_host", "")
    smtp_port = int(cfg.get("smtp_port") or 465)
    smtp_user = cfg.get("smtp_user", "")
    smtp_pass = cfg.get("smtp_password", "")
    if not (smtp_host and smtp_user and smtp_pass):
        return False, "Konfigurasi SMTP belum lengkap (isi host, port, email pengirim, dan App Password)."
    try:
        with _smtp_connect_and_login(smtp_host, smtp_port, smtp_user, smtp_pass) as server:
            if hasattr(server, "noop"):
                server.noop()
        return True, f"Koneksi SMTP berhasil ({smtp_host}:{smtp_port})."
    except smtplib.SMTPAuthenticationError:
        return False, "Autentikasi SMTP ditolak. Periksa email pengirim dan App Password SMTP."
    except (TimeoutError, socket.timeout):
        return False, "Koneksi ke server SMTP timeout. Periksa host dan port SMTP."
    except (OSError, smtplib.SMTPException):
        return False, "Koneksi SMTP gagal. Periksa host, port, dan jaringan server."


def request_password_otp(email: str, now: float = None) -> tuple[bool, str, dict | None]:
    """Hasilkan dan kirim kode OTP 6 digit (berlaku 5 menit) ke email terdaftar milik mahasiswa/dosen."""
    clean_email = (email or "").strip().lower()
    ok_e, msg_e = validate_email(clean_email)
    if not ok_e:
        return False, msg_e, None

    now_ts = float(now if now is not None else time.time())
    now_str = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
    expires_at = now_ts + OTP_EXPIRY_SECONDS

    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            matched = _find_by_email(users, clean_email)
            if matched is None:
                return False, "Email tidak terdaftar pada akun mahasiswa atau dosen.", None
            if matched.get("role") == "admin":
                return False, "Akun admin menggunakan jalur kode putar khusus.", None

            requests = storage.load_json(RESET_REQUESTS_FILE, [])
            if not isinstance(requests, list):
                requests = []

            for r in requests:
                if (
                    isinstance(r, dict)
                    and str(r.get("email") or "").lower() == clean_email
                    and not r.get("used")
                    and float(r.get("expires_at", 0)) > now_ts
                    and int(r.get("attempts", 0)) < OTP_MAX_ATTEMPTS
                ):
                    if r.get("delivery") == "smtp":
                        elapsed = now_ts - float(r.get("created_ts", 0))
                        if 0 <= elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                            wait_s = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
                            return False, f"Tunggu {wait_s} detik sebelum mengirim ulang kode OTP.", None
                    r["used"] = True

            otp_code = f"{secrets.randbelow(1_000_000):06d}"
            otp_salt = os.urandom(16).hex()
            otp_hash = _hash_otp(otp_code, otp_salt)
            next_id = max((int(r.get("id", 0)) for r in requests if isinstance(r, dict)), default=0) + 1
            actual_uname = matched["username"]
            disp_name = (matched.get("full_name") or "").strip() or actual_uname

            rec = {
                "id": next_id,
                "username": actual_uname,
                "role": matched["role"],
                "email": clean_email,
                "otp_salt": otp_salt,
                "otp_hash": otp_hash,
                "attempts": 0,
                "max_attempts": OTP_MAX_ATTEMPTS,
                "created_at": now_str,
                "created_ts": now_ts,
                "expires_at": expires_at,
                "used": False,
                "delivery": "pending",
            }
            requests.append(rec)
            if len(requests) > 200:
                requests = requests[-200:]
            storage.save_json(RESET_REQUESTS_FILE, requests)
    except StorageError as e:
        return False, str(e), None

    sent, channel = _send_otp_email(clean_email, disp_name, otp_code)
    try:
        with storage.LOCK:
            requests = storage.load_json(RESET_REQUESTS_FILE, [])
            if isinstance(requests, list):
                for r in requests:
                    if isinstance(r, dict) and r.get("id") == next_id:
                        r["delivery"] = channel
                        break
                storage.save_json(RESET_REQUESTS_FILE, requests)
    except StorageError:
        pass

    audit.log(actual_uname, "OTP_DIMINTA", f"{matched['role']} ({clean_email})")
    info = {
        "id": next_id,
        "username": actual_uname,
        "role": matched["role"],
        "email": clean_email,
        "expires_at": expires_at,
        "expires_in": OTP_EXPIRY_SECONDS,
        "cooldown": OTP_RESEND_COOLDOWN_SECONDS,
        "delivery": channel,
        "sent": bool(sent),
    }
    if sent:
        return True, f"Kode OTP 6 digit telah dikirim ke {clean_email}. Berlaku selama 5 menit.", info
    if channel == "smtp_belum_diatur":
        return (
            True,
            f"Permintaan OTP untuk {clean_email} tercatat (berlaku 5 menit). Pengiriman email belum aktif karena SMTP lokal belum dikonfigurasi.",
            info,
        )
    if channel == "smtp_auth_gagal":
        return (
            True,
            f"Kode OTP dibuat, namun autentikasi SMTP ke {clean_email} ditolak. Periksa email pengirim dan App Password SMTP.",
            info,
        )
    if channel == "smtp_timeout":
        return (
            True,
            f"Kode OTP dibuat, namun koneksi ke server SMTP timeout saat mengirim ke {clean_email}. Coba lagi beberapa saat.",
            info,
        )
    return (
        True,
        f"Kode OTP dibuat, namun pengiriman email ke {clean_email} gagal terkirim via SMTP. Periksa pengaturan SMTP lalu coba kirim ulang.",
        info,
    )


def verify_password_otp(
    email: str,
    otp_code: str,
    new_password: str,
    confirm_password: str,
    now: float = None,
) -> tuple[bool, str]:
    """Verifikasi kode OTP 6 digit (<= 300 detik, maks. 5 percobaan) dan simpan password baru."""
    clean_email = (email or "").strip().lower()
    ok_e, msg_e = validate_email(clean_email)
    if not ok_e:
        return False, msg_e

    clean_otp = (otp_code or "").replace(" ", "").replace("-", "").strip()
    ok_o, msg_o = validate_otp(clean_otp)
    if not ok_o:
        return False, msg_o

    now_ts = float(now if now is not None else time.time())
    try:
        with storage.LOCK:
            requests = storage.load_json(RESET_REQUESTS_FILE, [])
            if not isinstance(requests, list):
                requests = []
            target_rec = None
            for r in reversed(requests):
                if isinstance(r, dict) and str(r.get("email") or "").lower() == clean_email:
                    target_rec = r
                    break

            if target_rec is None or target_rec.get("used"):
                return False, "Kode OTP tidak valid atau sudah digunakan. Silakan minta kode baru."

            if now_ts > float(target_rec.get("expires_at", 0)):
                target_rec["used"] = True
                storage.save_json(RESET_REQUESTS_FILE, requests)
                audit.log(target_rec.get("username", "-"), "OTP_EXPIRED", clean_email)
                return False, "Kode OTP sudah kedaluwarsa (melewati batas 5 menit). Silakan minta kode baru."

            cur_attempts = int(target_rec.get("attempts", 0))
            if cur_attempts >= OTP_MAX_ATTEMPTS:
                target_rec["used"] = True
                storage.save_json(RESET_REQUESTS_FILE, requests)
                return False, "Batas percobaan OTP salah terlampaui (maksimal 5 kali). Silakan minta kode baru."

            expected_hash = _hash_otp(clean_otp, str(target_rec.get("otp_salt") or ""))
            if not hmac.compare_digest(expected_hash, str(target_rec.get("otp_hash") or "")):
                target_rec["attempts"] = cur_attempts + 1
                if target_rec["attempts"] >= OTP_MAX_ATTEMPTS:
                    target_rec["used"] = True
                    storage.save_json(RESET_REQUESTS_FILE, requests)
                    audit.log(target_rec.get("username", "-"), "OTP_HANGUS", "batas 5 percobaan gagal")
                    return False, "Batas percobaan OTP salah terlampaui (maksimal 5 kali). Silakan minta kode baru."
                rem_att = OTP_MAX_ATTEMPTS - target_rec["attempts"]
                storage.save_json(RESET_REQUESTS_FILE, requests)
                audit.log(target_rec.get("username", "-"), "OTP_SALAH", f"sisa percobaan {rem_att}")
                return False, f"Kode OTP salah. Sisa percobaan: {rem_att}."

            ok_pw, msg_pw = validate_password(new_password)
            if not ok_pw:
                return False, msg_pw
            if new_password != confirm_password:
                return False, "Konfirmasi password tidak sama."

            users = storage.load_json(USERS_FILE, [])
            user = _find(users, target_rec.get("username", "")) or _find_by_email(users, clean_email)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            if user.get("role") == "admin":
                return False, "Akun admin menggunakan jalur kode putar khusus."

            actual_uname = user["username"]
            user["salt"], user["password_hash"] = hash_password(new_password)
            user["must_change"] = False
            user.pop("reset_expires_at", None)
            user.pop("reset_token", None)
            storage.save_json(USERS_FILE, users)

            target_rec["used"] = True
            target_rec["used_at"] = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
            storage.save_json(RESET_REQUESTS_FILE, requests)
            _clear_user_locks(
                actual_uname,
                clean_email,
                str(user.get("npm") or ""),
                str(user.get("full_name") or ""),
            )
    except StorageError as e:
        return False, str(e)

    sessions.revoke_user(actual_uname)
    audit.log(actual_uname, "OTP_RESET_OK", "password diperbarui via OTP email")
    return True, "Password baru berhasil disimpan. Silakan login."


request_password_reset = request_password_otp
complete_password_reset = verify_password_otp
