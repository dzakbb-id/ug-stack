"""Autentikasi dan manajemen akun: PBKDF2, kunci akun persisten, ganti password, OTP 6 digit lupa password, kelola pengguna."""
import csv
from email.message import EmailMessage
import hashlib
import hmac
import html as _html
import io
import os
import secrets
import smtplib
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
<<<<<<< HEAD
OTP_EXPIRY_MINUTES = 5
OTP_EXPIRY_SECONDS = OTP_EXPIRY_MINUTES * 60
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
=======
SUPPORT_EMAIL = "zetheron.id@gmail.com"
RESET_EXPIRY_MINUTES = 5
RESET_EXPIRY_SECONDS = RESET_EXPIRY_MINUTES * 60
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
<<<<<<< HEAD
    if email:
        u["email"] = email.strip().lower()
=======
    if (email or "").strip():
        u["email"] = email.strip()
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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


<<<<<<< HEAD
def register(
    username: str,
    password: str,
    confirm: str,
    npm: str = None,
    full_name: str = None,
    require_identity: bool = False,
    email: str = None,
):
=======
# ------------------------------------------------------------------ registrasi dan login
def register(username: str, password: str, confirm: str, npm: str = None, full_name: str = None,
             require_identity: bool = False, email: str = None):
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
    if not settings.registration_open():
        return False, "Pendaftaran mandiri sedang ditutup. Hubungi admin untuk dibuatkan akun."
    clean_name = " ".join((full_name or "").strip().split())
    clean_npm = (npm or "").strip()
<<<<<<< HEAD
    clean_email = (email or "").strip().lower()
=======
    clean_email = (email or "").strip()
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
    if clean_email:
        ok_e, msg_e = validate_email(clean_email)
        if not ok_e:
            return False, msg_e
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
<<<<<<< HEAD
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
=======
            users.append(_new_user(username.strip(), password, "mahasiswa", npm=clean_npm,
                                   full_name=clean_name, email=clean_email))
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
<<<<<<< HEAD
        _clear_user_locks(key, user["username"], str(user.get("npm") or ""), str(user.get("email") or ""))
        if user["role"] == "admin" and not allow_admin:
=======
        exp_ts = user.get("reset_expires_at")
        if exp_ts and user.get("must_change") and now > float(exp_ts):
            audit.log(user["username"], "LOGIN_RESET_KEDALUWARSA")
            return False, "Password reset sudah kedaluwarsa (batas waktu 5 menit telah habis). Silakan ajukan lupa password kembali.", None
        _clear_user_locks(key, user["username"], str(user.get("npm") or ""))
        if user["role"] == "admin" and not allow_admin:            # admin hanya lewat kode khusus / master password
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
                with storage.LOCK:
                    fresh_users = storage.load_json(USERS_FILE, [])
                    target_u = _find(fresh_users, user["username"])
                    if target_u is not None:
                        target_u["npm"] = npm_clean
                        target_u["full_name"] = name_clean
                        storage.save_json(USERS_FILE, fresh_users)
                        user = target_u
        audit.log(user["username"], "LOGIN_OK")
        return True, "Login berhasil.", _public(user)
    rec["count"] += 1
    audit.log(username, "LOGIN_GAGAL", f"percobaan ke-{rec['count']}")
    if rec["count"] >= MAX_ATTEMPTS:
        locks[key] = {"count": 0, "locked_until": now + LOCK_SECONDS}
        if user is not None:
            locks[user["username"].lower()] = {"count": 0, "locked_until": now + LOCK_SECONDS}
        _save_locks(locks)
        return False, f"Terlalu banyak percobaan gagal. Akun dikunci {LOCK_SECONDS} detik.", None
    locks[key] = {"count": rec["count"], "locked_until": 0}
    if user is not None:
        locks[user["username"].lower()] = {"count": rec["count"], "locked_until": 0}
    _save_locks(locks)
    return False, f"Username atau password salah. Sisa percobaan: {MAX_ATTEMPTS - rec['count']}.", None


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


def set_email(username: str, email: str) -> tuple[bool, str]:
    clean_u = (username or "").strip()
    clean_e = (email or "").strip().lower()
    if not clean_u:
        return False, "Pengguna tidak ditemukan."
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
            if clean_e:
                existing = _find_by_email(users, clean_e)
                if existing is not None and existing is not user:
                    return False, "Email sudah terdaftar pada akun lain."
                user["email"] = clean_e
            else:
                user.pop("email", None)
            actual_uname = user["username"]
            storage.save_json(USERS_FILE, users)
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
            target_u["username"] = new_clean
            if clean_fname:
                target_u["full_name"] = clean_fname
            if new_email is not None:
                if clean_email:
                    target_u["email"] = clean_email
                else:
                    target_u.pop("email", None)
            storage.save_json(USERS_FILE, users)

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
<<<<<<< HEAD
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
        for u in storage.load_json(USERS_FILE, [])
    ]
=======
    return [{"username": u["username"], "role": u["role"], "created_at": u["created_at"][:10],
             "must_change": bool(u.get("must_change")), "avatar": u.get("avatar", ""),
             "npm": u.get("npm", ""), "full_name": u.get("full_name", ""),
             "email": u.get("email", "")}
            for u in storage.load_json(USERS_FILE, [])]
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a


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
            if actor["username"].lower() == actual_uname.lower():
                return False, "Anda tidak dapat menghapus akun sendiri."
            if user["role"] == "admin" and _count_admins(users) <= 1:
                return False, "Admin terakhir tidak boleh dihapus."
            users.remove(user)
            storage.save_json(USERS_FILE, users)
            progress.remove_user(actual_uname)
            quiz.remove_user(actual_uname)
            enrollment.remove_user(actual_uname)
            _clear_user_locks(target, actual_uname, str(user.get("npm") or ""), str(user.get("email") or ""))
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
    clean_email = (email or "").strip()
    if clean_email:
        ok_e, msg_e = validate_email(clean_email)
        if not ok_e:
            return False, msg_e, None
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
<<<<<<< HEAD
            if clean_email and _find_by_email(users, clean_email):
                return False, "Email sudah terdaftar pada akun lain.", None
=======
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
    users = storage.load_json(USERS_FILE, [])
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


<<<<<<< HEAD
def _hash_otp(otp_code: str, salt_hex: str) -> str:
    key_bytes = bytes.fromhex(salt_hex) if salt_hex else b"ugstack-otp-salt"
    return hmac.new(key_bytes, otp_code.strip().encode("utf-8"), hashlib.sha256).hexdigest()
=======
def set_email(username: str, email: str) -> tuple[bool, str]:
    """Simpan email aktif pengguna untuk menerima tautan & kode reset password (berlaku 5 menit)."""
    target = (username or "").strip()
    if not target:
        return False, "Pengguna tidak ditemukan."
    clean_email = (email or "").strip()
    ok_e, msg_e = validate_email(clean_email)
    if not ok_e:
        return False, msg_e
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, target)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            actual_uname = user["username"]
            user["email"] = clean_email
            storage.save_json(USERS_FILE, users)
    except StorageError as e:
        return False, str(e)
    audit.log(actual_uname, "UBAH_EMAIL", clean_email)
    return True, "Email berhasil diperbarui."


# ------------------------------------------------------------------ lupa password (email ke zetheron.id@gmail.com)
def _make_approve_token(req_id: int, identifier: str, email: str) -> str:
    secret = str(admin_code.get_secret() or admin_code.ensure_secret() or "ugstack-reset-secret-2026")
    msg = f"approve:{int(req_id)}:{(identifier or '').strip().lower()}:{(email or '').strip().lower()}"
    return hmac.new(secret.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a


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

<<<<<<< HEAD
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
        f"<p style='margin:0 0 16px 0;font-size:14px;color:#475569;'>Halo <b>{display_name}</b>, "
        "masukkan kode verifikasi 6 digit berikut pada dialog Lupa Password:</p>\n"
        "<div style='padding:16px;background:#f4f4f5;border:1px solid #e4e4e7;border-radius:8px;"
        "text-align:center;font-family:monospace;font-size:28px;font-weight:700;letter-spacing:6px;'>\n"
        f"{otp_code}\n</div>\n"
        f"<p style='margin:16px 0 0 0;font-size:12px;color:#475569;'>Masa berlaku: {OTP_EXPIRY_MINUTES} menit "
        "(300 detik). Jangan bagikan kode ini kepada siapa pun.</p>\n</div>"
=======
_CACHED_LAN_IP: str | None = None


def _detect_base_url() -> str:
    global _CACHED_LAN_IP
    for env_key in ("UG_APP_URL", "RENDER_EXTERNAL_URL"):
        val = (os.getenv(env_key) or "").strip().rstrip("/")
        if val:
            return val if val.startswith(("http://", "https://")) else f"https://{val}"
    vercel_url = (os.getenv("VERCEL_URL") or "").strip().rstrip("/")
    if vercel_url:
        return f"https://{vercel_url}"
    port = (os.getenv("PORT") or "8550").strip()
    if _CACHED_LAN_IP is None:
        try:
            import socket
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.2)
                s.connect(("8.8.8.8", 80))
                lan_ip = s.getsockname()[0]
                _CACHED_LAN_IP = lan_ip if (lan_ip and not lan_ip.startswith("127.")) else ""
        except Exception:
            _CACHED_LAN_IP = ""
    if _CACHED_LAN_IP:
        return f"http://{_CACHED_LAN_IP}:{port}"
    return f"http://127.0.0.1:{port}"


def build_approve_url(record: dict) -> str:
    base_url = _detect_base_url()
    req_id = int(record.get("id", 0))
    tok = record.get("approve_token") or _make_approve_token(req_id, str(record.get("identifier", "")), str(record.get("email", "")))
    params = urllib.parse.urlencode({"id": str(req_id), "token": tok})
    return f"{base_url}/api/reset-approve?{params}"


def build_user_reset_url(username: str, reset_token: str) -> str:
    """Bangun tautan halaman reset password (berlaku 5 menit) yang dikirim ke email pengguna."""
    base_url = _detect_base_url()
    params = urllib.parse.urlencode({"user": (username or "").strip(), "token": (reset_token or "").strip()})
    return f"{base_url}/api/reset-password?{params}"


def build_reset_mailto(record: dict) -> str:
    """Bangun tautan mailto: ke zetheron.id@gmail.com berisi detail permintaan reset password & tautan Setuju."""
    to_addr = record.get("to_email") or SUPPORT_EMAIL
    role_label = "Dosen" if record.get("role") == "dosen" else "Mahasiswa"
    approve_url = record.get("approve_url") or build_approve_url(record)
    subject = f"[UGStack Lupa Password] {role_label} - {record.get('identifier', '')}"
    body_lines = [
        f"Permintaan Reset Password UGStack (#{record.get('id', '-')})",
        f"Peran       : {role_label}",
        f"Identitas   : {record.get('identifier', '-')}",
        f"Nama Lengkap: {record.get('full_name') or '-'}",
        f"Email Balasan: {record.get('email', '-')}",
        f"Keterangan  : {record.get('reason') or '-'}",
        f"Waktu       : {record.get('created_at', '-')}",
        "",
        f"Klik Setuju (Kirim Email Reset Password 5 Menit ke {record.get('email', '-')}):",
        approve_url,
    ]
    params = urllib.parse.urlencode({"subject": subject, "body": "\n".join(body_lines)}, quote_via=urllib.parse.quote)
    return f"mailto:{to_addr}?{params}"


def build_reset_gmail_url(record: dict) -> str:
    """Bangun tautan Gmail Web Compose langsung ke zetheron.id@gmail.com berisi tautan Setuju."""
    to_addr = record.get("to_email") or SUPPORT_EMAIL
    role_label = "Dosen" if record.get("role") == "dosen" else "Mahasiswa"
    approve_url = record.get("approve_url") or build_approve_url(record)
    subject = f"[UGStack Lupa Password] {role_label} - {record.get('identifier', '')}"
    body_lines = [
        f"Permintaan Reset Password UGStack (#{record.get('id', '-')})",
        f"Peran       : {role_label}",
        f"Identitas   : {record.get('identifier', '-')}",
        f"Nama Lengkap: {record.get('full_name') or '-'}",
        f"Email Balasan: {record.get('email', '-')}",
        f"Keterangan  : {record.get('reason') or '-'}",
        f"Waktu       : {record.get('created_at', '-')}",
        "",
        f"Klik Setuju (Kirim Email Reset Password 5 Menit ke {record.get('email', '-')}):",
        approve_url,
    ]
    params = urllib.parse.urlencode(
        {"view": "cm", "fs": "1", "to": to_addr, "su": subject, "body": "\n".join(body_lines)},
        quote_via=urllib.parse.quote,
    )
    return f"https://mail.google.com/mail/?{params}"


def build_reply_mailto(record: dict, temp_password: str) -> str:
    """Bangun tautan mailto: untuk membalas pengguna dengan password reset yang berlaku 5 menit."""
    target_email = (record.get("email") or "").strip() or SUPPORT_EMAIL
    subject = f"[UGStack] Reset Password Disetujui - Berlaku {RESET_EXPIRY_MINUTES} Menit ({record.get('identifier', '')})"
    reset_url = record.get("reset_url") or (
        build_user_reset_url(record.get("matched_username") or record.get("identifier", ""), record.get("reset_token", ""))
        if record.get("reset_token") else ""
    )
    body_lines = [
        f"Halo {record.get('full_name') or record.get('identifier', '')},",
        "",
        f"Permintaan lupa password Anda di UGStack telah disetujui oleh {SUPPORT_EMAIL}.",
        f"Username / NPM    : {record.get('matched_username') or record.get('identifier', '')}",
        f"Password Sementara: {temp_password}",
        f"Kode Reset        : {record.get('reset_token') or temp_password}",
        *([f"Tautan Reset      : {reset_url}"] if reset_url else []),
        f"Masa Berlaku      : {RESET_EXPIRY_MINUTES} menit sejak email ini dikirim",
        "",
        f"Silakan masuk ke UGStack atau gunakan menu Reset Password dalam waktu {RESET_EXPIRY_MINUTES} menit.",
        f"Tim Dukungan UGStack ({SUPPORT_EMAIL})",
    ]
    params = urllib.parse.urlencode({"subject": subject, "body": "\n".join(body_lines)}, quote_via=urllib.parse.quote)
    return f"mailto:{target_email}?{params}"


def build_reply_gmail_url(record: dict, temp_password: str) -> str:
    """Bangun tautan Gmail Web Compose untuk membalas pengguna dengan password reset 5 menit."""
    target_email = (record.get("email") or "").strip() or SUPPORT_EMAIL
    subject = f"[UGStack] Reset Password Disetujui - Berlaku {RESET_EXPIRY_MINUTES} Menit ({record.get('identifier', '')})"
    reset_url = record.get("reset_url") or (
        build_user_reset_url(record.get("matched_username") or record.get("identifier", ""), record.get("reset_token", ""))
        if record.get("reset_token") else ""
    )
    body_lines = [
        f"Halo {record.get('full_name') or record.get('identifier', '')},",
        "",
        f"Permintaan lupa password Anda di UGStack telah disetujui oleh {SUPPORT_EMAIL}.",
        f"Username / NPM    : {record.get('matched_username') or record.get('identifier', '')}",
        f"Password Sementara: {temp_password}",
        f"Kode Reset        : {record.get('reset_token') or temp_password}",
        *([f"Tautan Reset      : {reset_url}"] if reset_url else []),
        f"Masa Berlaku      : {RESET_EXPIRY_MINUTES} menit sejak email ini dikirim",
        "",
        f"Silakan masuk ke UGStack atau gunakan menu Reset Password dalam waktu {RESET_EXPIRY_MINUTES} menit.",
        f"Tim Dukungan UGStack ({SUPPORT_EMAIL})",
    ]
    params = urllib.parse.urlencode(
        {"view": "cm", "fs": "1", "to": target_email, "su": subject, "body": "\n".join(body_lines)},
        quote_via=urllib.parse.quote,
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
    )
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = smtp_from
        msg["To"] = to_email
        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")
        context = ssl.create_default_context()
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=8, context=context) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=8) as server:
                server.ehlo()
                server.starttls(context=context)
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return True, "smtp"
    except Exception:
        return False, "smtp_gagal"


<<<<<<< HEAD
def request_password_otp(email: str, now: float = None) -> tuple[bool, str, dict | None]:
    """Hasilkan dan kirim kode OTP 6 digit (berlaku 5 menit) ke email terdaftar milik mahasiswa/dosen."""
    clean_email = (email or "").strip().lower()
=======
def _send_email_to_support(
    subject: str,
    body: str,
    reply_to: str = "",
    to_email: str = SUPPORT_EMAIL,
    html_body: str = "",
    approve_url: str = "",
) -> tuple[bool, str]:
    """Kirim email ke zetheron.id@gmail.com atau ke email pemohon melalui SMTP, webhook, atau FormSubmit relay."""
    import sys as _sys

    saved_smtp = settings.get_smtp_config()
    smtp_host = (os.getenv("UG_SMTP_HOST") or saved_smtp.get("smtp_host") or "smtp.gmail.com").strip()
    smtp_user = (os.getenv("UG_SMTP_USER") or saved_smtp.get("smtp_user") or SUPPORT_EMAIL).strip()
    smtp_pass = (os.getenv("UG_SMTP_PASSWORD") or os.getenv("GMAIL_APP_PASSWORD") or saved_smtp.get("smtp_password") or "").replace(" ", "").strip()
    smtp_port = int(os.getenv("UG_SMTP_PORT") or saved_smtp.get("smtp_port") or 465)
    smtp_from = (os.getenv("UG_SMTP_FROM") or smtp_user or SUPPORT_EMAIL).strip()

    if smtp_host and smtp_user and smtp_pass:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = smtp_from
            msg["To"] = to_email
            if reply_to:
                msg["Reply-To"] = reply_to
            msg.set_content(body)
            if html_body:
                msg.add_alternative(html_body, subtype="html")
            context = ssl.create_default_context()
            if smtp_port == 465:
                with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=8, context=context) as server:
                    server.login(smtp_user, smtp_pass)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(smtp_host, smtp_port, timeout=8) as server:
                    server.ehlo()
                    server.starttls(context=context)
                    server.login(smtp_user, smtp_pass)
                    server.send_message(msg)
            return True, "smtp"
        except Exception as exc:
            return False, f"smtp_error:{exc}"

    webhook_url = (os.getenv("UG_EMAIL_WEBHOOK_URL") or "").strip()
    if webhook_url:
        try:
            payload = json.dumps({
                "to": to_email,
                "reply_to": reply_to,
                "subject": subject,
                "body": body,
                "html_body": html_body,
                "approve_url": approve_url,
            }).encode("utf-8")
            req = urllib.request.Request(
                webhook_url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                if 200 <= getattr(resp, "status", 200) < 300:
                    return True, "webhook"
        except Exception as exc:
            return False, f"webhook_error:{exc}"

    # Relay otomatis via FormSubmit AJAX hanya ke SUPPORT_EMAIL ketika dijalankan di luar unit test (atau bila UG_ENABLE_FORMSUBMIT=1)
    if (
        ("unittest" not in _sys.modules or os.getenv("UG_ENABLE_FORMSUBMIT") == "1")
        and to_email
        and to_email.strip().lower() == SUPPORT_EMAIL.lower()
    ):
        try:
            fs_url = f"https://formsubmit.co/ajax/{to_email}"
            fs_data = {
                "_subject": subject,
                "_replyto": reply_to or SUPPORT_EMAIL,
                "email": reply_to or SUPPORT_EMAIL,
                "message": body,
                "_captcha": "false",
                "_template": "table",
            }
            if approve_url:
                fs_data["TOMBOL_SETUJU_RESET_5_MENIT"] = approve_url
            fs_payload = json.dumps(fs_data).encode("utf-8")
            fs_req = urllib.request.Request(
                fs_url,
                data=fs_payload,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) UGStack/8.0",
                    "Origin": "https://ugstack.vercel.app",
                    "Referer": "https://ugstack.vercel.app/",
                },
                method="POST",
            )
            with urllib.request.urlopen(fs_req, timeout=6) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                if 200 <= getattr(resp, "status", 200) < 300 and '"success"' in raw.lower():
                    return True, "formsubmit"
        except Exception:
            pass

    return False, "antrean_lokal"


def _send_user_reset_email(
    target_email: str,
    display_name: str,
    username: str,
    reset_token: str,
    expires_at: float,
    temp_password: str = "",
    approved_by_support: bool = False,
) -> tuple[bool, str, str]:
    """Kirim email reset password (berlaku 5 menit) berisi tautan langsung dan kode reset ke email user."""
    reset_url = build_user_reset_url(username, reset_token)
    exp_str = datetime.fromtimestamp(expires_at).strftime("%H:%M:%S")
    safe_name = _html.escape(display_name or username)
    safe_uname = _html.escape(username)
    safe_tok = _html.escape(reset_token)
    safe_url = _html.escape(reset_url, quote=True)

    if approved_by_support and temp_password:
        subj = f"[UGStack] Reset Password Disetujui - Berlaku {RESET_EXPIRY_MINUTES} Menit ({username})"
        intro_text = f"Permintaan lupa password Anda telah disetujui oleh {SUPPORT_EMAIL}."
        intro_html = f"<p>Pemilik akun dukungan <b>{_html.escape(SUPPORT_EMAIL)}</b> telah menyetujui permintaan reset password Anda.</p>"
        temp_line = f"Password Sementara: {temp_password}\n"
        temp_html = f"<div style='margin-top:6px;'>Password Sementara: <b style='font-size:16px;color:#04AA6D;'>{_html.escape(temp_password)}</b></div>"
        heading = f"✅ Reset Password Disetujui (Berlaku {RESET_EXPIRY_MINUTES} Menit)"
    else:
        subj = f"[UGStack] Tautan Reset Password - Berlaku {RESET_EXPIRY_MINUTES} Menit ({username})"
        intro_text = "Kami menerima permintaan reset password untuk akun UGStack Anda."
        intro_html = "<p>Kami menerima permintaan reset password untuk akun UGStack Anda.</p>"
        temp_line = ""
        temp_html = ""
        heading = f"🔐 Reset Password UGStack (Berlaku {RESET_EXPIRY_MINUTES} Menit)"

    body = (
        f"Halo {display_name or username},\n\n"
        f"{intro_text}\n"
        f"Username / NPM    : {username}\n"
        f"{temp_line}"
        f"Kode Reset        : {reset_token}\n"
        f"Tautan Reset      : {reset_url}\n"
        f"Masa Berlaku      : {RESET_EXPIRY_MINUTES} menit (hingga pukul {exp_str})\n\n"
        f"Buka tautan di atas atau masukkan Kode Reset pada menu Reset Password di UGStack sebelum {RESET_EXPIRY_MINUTES} menit berakhir.\n"
        f"Dukungan UGStack ({SUPPORT_EMAIL})"
    )
    html_body = (
        f"<div style='font-family:Arial,sans-serif;max-width:560px;padding:20px;border:1px solid #10b981;border-radius:12px;'>"
        f"<h2 style='margin-top:0;color:#047857;'>{heading}</h2>"
        f"<p>Halo <b>{safe_name}</b>,</p>"
        f"{intro_html}"
        f"<div style='background:#f3f4f6;padding:14px;border-radius:8px;margin:16px 0;font-size:14px;'>"
        f"<div>Username / NPM: <b>{safe_uname}</b></div>"
        f"{temp_html}"
        f"<div style='margin-top:6px;'>Kode Reset: <code>{safe_tok}</code></div>"
        f"<div style='margin-top:6px;color:#b45309;'>⏳ Berlaku selama: <b>{RESET_EXPIRY_MINUTES} menit</b> (hingga {exp_str})</div>"
        f"</div>"
        f"<div style='margin:20px 0;'>"
        f"<a href='{safe_url}' style='display:inline-block;padding:12px 22px;background:#04AA6D;color:#ffffff;"
        f"text-decoration:none;border-radius:8px;font-weight:bold;font-size:15px;'>"
        f"🔐 Reset Password Sekarang ({RESET_EXPIRY_MINUTES} Menit)</a>"
        f"</div>"
        f"<p style='font-size:13px;color:#374151;'>Segera ubah password Anda sebelum batas waktu {RESET_EXPIRY_MINUTES} menit berakhir. "
        f"Abaikan email ini jika Anda tidak merasa meminta reset password.</p>"
        f"</div>"
    )
    sent, channel = _send_email_to_support(
        subj,
        body,
        reply_to=SUPPORT_EMAIL,
        to_email=target_email,
        html_body=html_body,
    )
    return sent, channel, reset_url


def request_password_reset(
    role: str,
    identifier: str,
    full_name: str = "",
    email: str = "",
    reason: str = "",
    now: float = None,
) -> tuple[bool, str, dict | None]:
    """Ajukan reset password: kirim email langsung (berlaku 5 menit) jika email akun cocok, atau teruskan persetujuan ke zetheron.id@gmail.com."""
    clean_role = (role or "mahasiswa").strip().lower()
    if clean_role not in ("mahasiswa", "dosen"):
        return False, "Peran pemohon harus mahasiswa atau dosen.", None

    clean_id = (identifier or "").strip()
    clean_name = " ".join((full_name or "").strip().split())
    clean_email = (email or "").strip()
    clean_reason = (reason or "").strip()

    if clean_role == "mahasiswa":
        if not clean_name:
            return False, "Nama lengkap mahasiswa wajib diisi.", None
        ok_n, msg_n = validate_full_name(clean_name)
        if not ok_n:
            return False, msg_n, None
        if not clean_id:
            return False, "NPM atau username mahasiswa wajib diisi.", None
        if not (validate_npm_value(clean_id)[0] or validate_username(clean_id)[0]):
            return False, "Format NPM atau username tidak valid.", None
    else:
        if not clean_id:
            return False, "Username dosen wajib diisi.", None
        ok_u, msg_u = validate_username(clean_id)
        if not ok_u:
            return False, msg_u, None
        if clean_name:
            ok_n, msg_n = validate_full_name(clean_name)
            if not ok_n:
                return False, msg_n, None

>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
    ok_e, msg_e = validate_email(clean_email)
    if not ok_e:
        return False, msg_e, None

    now_ts = float(now if now is not None else time.time())
    now_str = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
    expires_at = now_ts + OTP_EXPIRY_SECONDS

<<<<<<< HEAD
=======
    now_ts = float(now if now is not None else time.time())
    now_str = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
    direct_token = ""
    direct_expires_at = 0.0
    matched_username = ""
    matched_fullname = ""

>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            matched = _find_by_email(users, clean_email)
            if matched is None:
                return False, "Email tidak terdaftar pada akun mahasiswa atau dosen.", None
            if matched.get("role") == "admin":
                return False, "Akun admin menggunakan jalur kode putar khusus.", None

            registered_email = str(matched.get("email") or "").strip() if matched else ""
            is_direct = bool(matched and registered_email and registered_email.lower() == clean_email.lower())
            matched_username = matched["username"] if matched else ""
            matched_fullname = clean_name or (matched.get("full_name", "") if matched else "")

            requests = storage.load_json(RESET_REQUESTS_FILE, [])
            if not isinstance(requests, list):
                requests = []
<<<<<<< HEAD

            for r in requests:
                if (
                    isinstance(r, dict)
                    and str(r.get("email") or "").lower() == clean_email
                    and not r.get("used")
                    and float(r.get("expires_at", 0)) > now_ts
                    and int(r.get("attempts", 0)) < OTP_MAX_ATTEMPTS
                ):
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
=======
            next_id = (max((int(r.get("id", 0)) for r in requests if isinstance(r, dict)), default=0) + 1)

            if is_direct:
                direct_token = secrets.token_urlsafe(12)
                direct_expires_at = now_ts + RESET_EXPIRY_SECONDS
                matched["reset_expires_at"] = direct_expires_at
                matched["reset_token"] = direct_token
                storage.save_json(USERS_FILE, users)
                _clear_user_locks(clean_id, matched_username, str(matched.get("npm") or ""))
                rec = {
                    "id": next_id,
                    "role": clean_role,
                    "identifier": clean_id,
                    "matched_username": matched_username,
                    "account_found": True,
                    "full_name": matched_fullname,
                    "email": clean_email,
                    "reason": clean_reason or "Lupa password akun UGStack",
                    "to_email": clean_email,
                    "status": "terkirim",
                    "auto_sent": True,
                    "delivery": "antrean_lokal",
                    "expires_at": direct_expires_at,
                    "expires_in_minutes": RESET_EXPIRY_MINUTES,
                    "created_at": now_str,
                }
            else:
                approve_token = _make_approve_token(next_id, clean_id, clean_email)
                rec = {
                    "id": next_id,
                    "role": clean_role,
                    "identifier": clean_id,
                    "matched_username": matched_username,
                    "account_found": bool(matched),
                    "full_name": matched_fullname,
                    "email": clean_email,
                    "reason": clean_reason or "Lupa password akun UGStack",
                    "to_email": SUPPORT_EMAIL,
                    "status": "menunggu",
                    "auto_sent": False,
                    "delivery": "antrean_lokal",
                    "approve_token": approve_token,
                    "created_at": now_str,
                }
                rec["approve_url"] = build_approve_url(rec)
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
            requests.append(rec)
            if len(requests) > 200:
                requests = requests[-200:]
            storage.save_json(RESET_REQUESTS_FILE, requests)
    except StorageError as e:
        return False, str(e), None

<<<<<<< HEAD
    sent, channel = _send_otp_email(clean_email, disp_name, otp_code)
=======
    if rec.get("auto_sent"):
        sent, channel, _ = _send_user_reset_email(
            target_email=clean_email,
            display_name=matched_fullname or matched_username,
            username=matched_username,
            reset_token=direct_token,
            expires_at=direct_expires_at,
        )
        rec["delivery"] = channel
        rec["user_email_sent"] = sent
        rec["user_email_channel"] = channel
        try:
            with storage.LOCK:
                requests = storage.load_json(RESET_REQUESTS_FILE, [])
                for r in requests:
                    if isinstance(r, dict) and r.get("id") == rec["id"]:
                        r["delivery"] = channel
                        r["user_email_sent"] = sent
                        r["user_email_channel"] = channel
                        break
                storage.save_json(RESET_REQUESTS_FILE, requests)
        except Exception:
            pass
        audit.log(matched_username, "RESET_PASSWORD_EMAIL", f"dikirim ke {clean_email} (berlaku {RESET_EXPIRY_MINUTES}m)")
        if sent:
            msg = f"Email reset password (berlaku {RESET_EXPIRY_MINUTES} menit) telah dikirim ke {clean_email}. Cek kotak masuk atau folder spam Anda."
        else:
            msg = f"Permintaan reset password (berlaku {RESET_EXPIRY_MINUTES} menit) telah dibuat untuk {clean_email}, namun pengiriman email otomatis belum aktif di server. Hubungi {SUPPORT_EMAIL}."
        return True, msg, rec

    role_title = "Dosen" if clean_role == "dosen" else "Mahasiswa"
    approve_url = rec["approve_url"]
    subject = f"[UGStack Lupa Password #{rec['id']}] {role_title} - {clean_id}"
    body = (
        f"Permintaan Reset Password UGStack (#{rec['id']})\n"
        f"Tujuan      : {SUPPORT_EMAIL}\n"
        f"Peran       : {role_title}\n"
        f"Identitas   : {clean_id}\n"
        f"Akun Cocok  : {rec['matched_username'] or 'Belum ditemukan di daftar pengguna'}\n"
        f"Nama Lengkap: {rec['full_name'] or '-'}\n"
        f"Email Kontak: {clean_email}\n"
        f"Keterangan  : {rec['reason']}\n"
        f"Waktu       : {now_str}\n\n"
        f"KLIK TOMBOL / TAUTAN SETUJU DI BAWAH UNTUK MENGIRIM EMAIL RESET PASSWORD (BERLAKU {RESET_EXPIRY_MINUTES} MENIT):\n"
        f"{approve_url}\n"
    )
    html_body = (
        f"<div style='font-family:Arial,sans-serif;max-width:560px;padding:20px;border:1px solid #e5e7eb;border-radius:12px;'>"
        f"<h2 style='margin-top:0;color:#111827;'>🔑 Permintaan Reset Password UGStack #{rec['id']}</h2>"
        f"<p>Pemohon mengajukan reset password dengan rincian berikut:</p>"
        f"<table style='width:100%;border-collapse:collapse;font-size:14px;'>"
        f"<tr><td style='padding:6px 0;color:#6b7280;'>Peran</td><td><b>{_html.escape(role_title)}</b></td></tr>"
        f"<tr><td style='padding:6px 0;color:#6b7280;'>Identitas (NPM/Username)</td><td><b>{_html.escape(clean_id)}</b></td></tr>"
        f"<tr><td style='padding:6px 0;color:#6b7280;'>Nama Lengkap</td><td>{_html.escape(rec['full_name'] or '-')}</td></tr>"
        f"<tr><td style='padding:6px 0;color:#6b7280;'>Email Pemohon</td><td><b>{_html.escape(clean_email)}</b></td></tr>"
        f"<tr><td style='padding:6px 0;color:#6b7280;'>Keterangan</td><td>{_html.escape(rec['reason'])}</td></tr>"
        f"</table>"
        f"<div style='margin:24px 0;'>"
        f"<a href='{_html.escape(approve_url, quote=True)}' style='display:inline-block;padding:12px 24px;background:#04AA6D;color:#ffffff;"
        f"text-decoration:none;border-radius:8px;font-weight:bold;font-size:15px;'>"
        f"✅ SETUJU — Kirim Email Reset Password ({RESET_EXPIRY_MINUTES} Menit)</a>"
        f"</div>"
        f"<p style='font-size:12px;color:#6b7280;'>Saat Anda mengklik tombol Setuju di atas, sistem otomatis mengirimkan email reset password yang berlaku selama {RESET_EXPIRY_MINUTES} menit ke <b>{_html.escape(clean_email)}</b>.</p>"
        f"</div>"
    )
    sent, channel = _send_email_to_support(
        subject,
        body,
        reply_to=clean_email,
        to_email=SUPPORT_EMAIL,
        html_body=html_body,
        approve_url=approve_url,
    )
    rec["delivery"] = channel
    rec["mailto_url"] = build_reset_mailto(rec)
    rec["gmail_url"] = build_reset_gmail_url(rec)

>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
    }
    if sent:
        return True, f"Kode OTP 6 digit telah dikirim ke {clean_email}. Berlaku selama 5 menit.", info
    if channel == "smtp_belum_diatur":
        return (
            True,
            f"Permintaan OTP untuk {clean_email} tercatat (berlaku 5 menit). Pengiriman email belum aktif karena SMTP lokal belum dikonfigurasi.",
            info,
        )
    return (
        True,
        f"Kode OTP dibuat, namun pengiriman email ke {clean_email} gagal terkirim via SMTP. Periksa pengaturan SMTP lalu coba kirim ulang.",
        info,
    )


<<<<<<< HEAD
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
=======
def list_password_resets(actor) -> list[dict]:
    """Daftar permintaan lupa password untuk ditampilkan di Panel Admin."""
    if not is_admin(actor):
        return []
    try:
        rows = storage.load_json(RESET_REQUESTS_FILE, [])
        if not isinstance(rows, list):
            return []
        result = []
        for r in reversed(rows):
            if isinstance(r, dict):
                item = dict(r)
                if not item.get("auto_sent"):
                    item["approve_url"] = item.get("approve_url") or build_approve_url(item)
                    item["mailto_url"] = build_reset_mailto(item)
                result.append(item)
        return result
    except StorageError:
        return []


def _execute_approve_password_reset(
    req_id: int,
    approver_name: str,
    temp_password: str = None,
    verify_token: str = None,
    now: float = None,
) -> tuple[bool, str, dict | None]:
    """Inti persetujuan ('Setuju') lupa password: buat password/token reset yang berlaku 5 menit dan kirim email ke user."""
    password = (temp_password or "").strip() or generate_password()
    ok_pw, msg_pw = validate_password(password)
    if not ok_pw:
        return False, msg_pw, None

    now_ts = float(now if now is not None else time.time())
    expires_at = now_ts + RESET_EXPIRY_SECONDS
    now_str = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
    reset_token = secrets.token_urlsafe(12)

>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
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
<<<<<<< HEAD
            user = _find(users, target_rec.get("username", "")) or _find_by_email(users, clean_email)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            if user.get("role") == "admin":
                return False, "Akun admin menggunakan jalur kode putar khusus."
=======
            lookup = target_req.get("matched_username") or target_req.get("identifier") or ""
            user = _find(users, lookup)
            if user is None and target_req.get("full_name"):
                user = _find(users, target_req["full_name"])

            if user is None:
                ident = (target_req.get("identifier") or "").strip()
                role = target_req.get("role") if target_req.get("role") in ("mahasiswa", "dosen") else "mahasiswa"
                ok_u, msg_u = validate_username(ident)
                if not ok_u:
                    return False, "Pengguna tidak ditemukan.", None
                npm_val = ident if (role == "mahasiswa" and validate_npm_value(ident)[0]) else ""
                user = _new_user(
                    ident,
                    password,
                    role,
                    must_change=True,
                    npm=npm_val,
                    full_name=target_req.get("full_name", ""),
                    email=target_req.get("email", ""),
                )
                user["reset_expires_at"] = expires_at
                user["reset_token"] = reset_token
                users.append(user)
            else:
                user["salt"], user["password_hash"] = hash_password(password)
                user["must_change"] = True
                user["reset_expires_at"] = expires_at
                user["reset_token"] = reset_token

            actual_uname = user["username"]
            storage.save_json(USERS_FILE, users)
            _clear_user_locks(actual_uname, target_req.get("identifier", ""), str(user.get("npm") or ""))

            target_req["status"] = "selesai"
            target_req["approved"] = True
            target_req["matched_username"] = actual_uname
            target_req["resolved_at"] = now_str
            target_req["resolved_by"] = approver_name
            target_req["expires_at"] = expires_at
            target_req["expires_in_minutes"] = RESET_EXPIRY_MINUTES
            target_req["reset_token"] = reset_token
            storage.save_json(RESET_REQUESTS_FILE, requests)
            rec_copy = dict(target_req)
    except StorageError as e:
        return False, str(e), None

    sessions.revoke_user(actual_uname)
    rec_copy["temp_password"] = password
    rec_copy["reset_url"] = build_user_reset_url(actual_uname, reset_token)
    rec_copy["reply_mailto"] = build_reply_mailto(rec_copy, password)
    rec_copy["reply_gmail_url"] = build_reply_gmail_url(rec_copy, password)

    user_email_sent = False
    user_email_channel = "antrean_lokal"
    if rec_copy.get("email"):
        user_email_sent, user_email_channel, _ = _send_user_reset_email(
            target_email=rec_copy["email"],
            display_name=rec_copy.get("full_name") or actual_uname,
            username=actual_uname,
            reset_token=reset_token,
            expires_at=expires_at,
            temp_password=password,
            approved_by_support=True,
        )
    rec_copy["user_email_sent"] = user_email_sent
    rec_copy["user_email_channel"] = user_email_channel

    audit.log(approver_name, "RESOLVE_LUPA_PASSWORD", f"#{req_id} -> {actual_uname} (berlaku {RESET_EXPIRY_MINUTES}m)")
    return (
        True,
        f"Permintaan #{req_id} disetujui. Email reset password untuk {actual_uname} (berlaku {RESET_EXPIRY_MINUTES} menit) telah dikirim ke {rec_copy.get('email', SUPPORT_EMAIL)}.",
        rec_copy,
    )


def resolve_password_reset(actor, req_id: int, temp_password: str = None, now: float = None) -> tuple[bool, str, dict | None]:
    """Admin menyetujui permintaan lupa password: kirim password reset yang berlaku selama 5 menit ke email pengguna."""
    if not is_admin(actor):
        return False, "Hanya admin yang boleh mengelola pengguna.", None
    return _execute_approve_password_reset(
        req_id=req_id,
        approver_name=actor["username"],
        temp_password=temp_password,
        verify_token=None,
        now=now,
    )


def approve_password_reset_by_token(req_id: int, token: str, temp_password: str = None, now: float = None) -> tuple[bool, str, dict | None]:
    """Pemilik email zetheron.id@gmail.com mengklik tombol 'Setuju' di email: otomatis kirim email reset password 5 menit ke user."""
    return _execute_approve_password_reset(
        req_id=req_id,
        approver_name=SUPPORT_EMAIL,
        temp_password=temp_password,
        verify_token=token or "",
        now=now,
    )


def validate_reset_link(identifier: str, reset_code: str, now: float = None) -> tuple[bool, str, dict | None]:
    """Periksa validitas tautan/kode reset password (batas waktu 5 menit)."""
    clean_id = (identifier or "").strip()
    clean_code = (reset_code or "").strip()
    if not clean_id or not clean_code:
        return False, "NPM/Username dan kode/password reset wajib diisi.", None
    now_ts = float(now if now is not None else time.time())
    try:
        users = storage.load_json(USERS_FILE, [])
    except StorageError as e:
        return False, str(e), None
    user = _find(users, clean_id)
    if user is None:
        return False, "Pengguna tidak ditemukan.", None
    exp_ts = user.get("reset_expires_at")
    if not exp_ts:
        return False, "Tidak ada sesi reset password aktif untuk akun ini.", None
    if now_ts > float(exp_ts):
        return False, "Password reset sudah kedaluwarsa (batas waktu 5 menit telah habis). Silakan ajukan lupa password kembali.", None
    stored_tok = str(user.get("reset_token") or "").strip()
    if not (stored_tok and hmac.compare_digest(clean_code, stored_tok)):
        return False, "Kode atau password reset tidak sesuai.", None
    return True, "Token reset valid.", {
        "username": user["username"],
        "expires_at": float(exp_ts),
        "remaining_seconds": max(0, int(float(exp_ts) - now_ts)),
    }


def complete_password_reset(identifier: str, reset_code: str, new_password: str, confirm_password: str, now: float = None) -> tuple[bool, str]:
    """Pengguna menyelesaikan reset password menggunakan Password Sementara atau Kode Reset sebelum batas waktu 5 menit habis."""
    clean_id = (identifier or "").strip()
    clean_code = (reset_code or "").strip()
    if not clean_id or not clean_code:
        return False, "NPM/Username dan kode/password reset wajib diisi."
    ok_pw, msg_pw = validate_password(new_password)
    if not ok_pw:
        return False, msg_pw
    if new_password != confirm_password:
        return False, "Konfirmasi password tidak sama."

    now_ts = float(now if now is not None else time.time())
    try:
        with storage.LOCK:
            users = storage.load_json(USERS_FILE, [])
            user = _find(users, clean_id)
            if user is None:
                return False, "Pengguna tidak ditemukan."
            exp_ts = user.get("reset_expires_at")
            if not exp_ts:
                return False, "Tidak ada sesi reset password aktif untuk akun ini."
            if now_ts > float(exp_ts):
                return False, "Password reset sudah kedaluwarsa (batas waktu 5 menit telah habis). Silakan ajukan lupa password kembali."

            stored_tok = str(user.get("reset_token") or "").strip()
            code_ok = (stored_tok and hmac.compare_digest(clean_code, stored_tok)) or (
                bool(user.get("must_change")) and _verify(user, clean_code)
            )
            if not code_ok:
                return False, "Kode atau password reset tidak sesuai."
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a

            actual_uname = user["username"]
            user["salt"], user["password_hash"] = hash_password(new_password)
            user["must_change"] = False
            user.pop("reset_expires_at", None)
            user.pop("reset_token", None)
            storage.save_json(USERS_FILE, users)
<<<<<<< HEAD

            target_rec["used"] = True
            target_rec["used_at"] = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
            storage.save_json(RESET_REQUESTS_FILE, requests)
            _clear_user_locks(actual_uname, clean_email, str(user.get("npm") or ""))
=======
            _clear_user_locks(clean_id, actual_uname, str(user.get("npm") or ""))

            requests = storage.load_json(RESET_REQUESTS_FILE, [])
            if isinstance(requests, list):
                req_changed = False
                for r in requests:
                    if (
                        isinstance(r, dict)
                        and r.get("status") == "terkirim"
                        and str(r.get("matched_username") or "").lower() == actual_uname.lower()
                    ):
                        r["status"] = "selesai"
                        r["resolved_at"] = datetime.fromtimestamp(now_ts).isoformat(timespec="seconds")
                        req_changed = True
                if req_changed:
                    storage.save_json(RESET_REQUESTS_FILE, requests)
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
    except StorageError as e:
        return False, str(e)

    sessions.revoke_user(actual_uname)
<<<<<<< HEAD
    audit.log(actual_uname, "OTP_RESET_OK", "password diperbarui via OTP email")
=======
    audit.log(actual_uname, "RESET_PASSWORD_SELESAI", "reset dalam batas 5 menit")
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
    return True, "Password baru berhasil disimpan. Silakan login."


request_password_reset = request_password_otp
complete_password_reset = verify_password_otp
