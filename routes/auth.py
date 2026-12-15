"""Authentication routes: login, registration, 6-digit OTP password reset, hidden admin code, logout."""
from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import RedirectResponse

from routes.deps import (
    clear_session_cookies,
    current_user,
    redirect_with_flash,
    render,
    set_flash,
    set_session_cookies,
)
from services import auth, roles, sessions, settings
from services.storage import StorageError

router = APIRouter()


def _finish_login(request: Request, user: dict, flash_msg: str | None = None):
    token = sessions.create(user) or ""
    target = "/admin" if roles.is_admin(user) else ("/change-password" if user.get("must_change") else "/dashboard")
    resp = RedirectResponse(url=target, status_code=303)
    set_session_cookies(resp, request, user, token)
    msg = flash_msg or f"Selamat datang, {auth.greeting_name(user)}!"
    set_flash(resp, msg, kind="ok")
    return resp


@router.get("/login")
async def login_page(request: Request, role: str = "mahasiswa"):
    if current_user(request):
        return RedirectResponse(url="/admin" if roles.is_admin(current_user(request)) else "/dashboard", status_code=303)
    chosen_role = role if role in ("mahasiswa", "dosen") else "mahasiswa"
    return render(
        request,
        "login.html",
        {
            "title": "Login Mahasiswa" if chosen_role == "mahasiswa" else "Login Dosen",
            "role": chosen_role,
            "reg_open": settings.registration_open(),
            "error": "",
            "form_data": {},
        },
    )


@router.post("/login")
async def login_submit(
    request: Request,
    role: str = Form("mahasiswa"),
    full_name: str = Form(""),
    npm: str = Form(""),
    username: str = Form(""),
    password: str = Form(""),
):
    chosen_role = role if role in ("mahasiswa", "dosen") else "mahasiswa"
    if chosen_role == "mahasiswa":
        raw_name = (full_name or "").strip()
        raw_npm = (npm or "").strip()
        ok, msg, user = auth.login(
            raw_npm or raw_name,
            password,
            expected_role="mahasiswa",
            npm=raw_npm,
            full_name=raw_name,
        )
    else:
        ok, msg, user = auth.login((username or "").strip(), password, expected_role="dosen")

    if ok and user:
        return _finish_login(request, user)

    return render(
        request,
        "login.html",
        {
            "title": "Login Mahasiswa" if chosen_role == "mahasiswa" else "Login Dosen",
            "role": chosen_role,
            "reg_open": settings.registration_open(),
            "error": msg,
            "form_data": {"full_name": full_name, "npm": npm, "username": username},
        },
        status_code=400,
    )


@router.get("/register")
async def register_page(request: Request):
    if current_user(request):
        return RedirectResponse(url="/dashboard", status_code=303)
    return render(
        request,
        "register.html",
        {
            "title": "Daftar Akun Mahasiswa",
            "reg_open": settings.registration_open(),
            "error": "",
            "form_data": {},
        },
    )


@router.post("/register")
async def register_submit(
    request: Request,
    full_name: str = Form(""),
    npm: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    confirm: str = Form(""),
):
    if not settings.registration_open():
        return render(
            request,
            "register.html",
            {
                "title": "Daftar Akun Mahasiswa",
                "reg_open": False,
                "error": "Pendaftaran mandiri sedang ditutup oleh admin.",
                "form_data": {"full_name": full_name, "npm": npm, "email": email},
            },
            status_code=403,
        )

    ok, msg = auth.register(
        npm,
        password,
        confirm,
        npm=npm,
        full_name=full_name,
        require_identity=True,
        email=email,
    )
    if ok:
        return redirect_with_flash("/login?role=mahasiswa", msg, kind="ok")

    return render(
        request,
        "register.html",
        {
            "title": "Daftar Akun Mahasiswa",
            "reg_open": settings.registration_open(),
            "error": msg,
            "form_data": {"full_name": full_name, "npm": npm, "email": email},
        },
        status_code=400,
    )


@router.get("/forgot-password")
async def forgot_password_page(request: Request, email: str = "", step: int = 1):
    ctx = {
        "title": "Reset Password via OTP Email",
        "email": (email or "").strip(),
        "error": "",
        "status_msg": "",
        "cooldown": 0,
    }
    if request.headers.get("HX-Request") == "true":
        tpl = "partials/forgot_step2.html" if step == 2 else "partials/forgot_step1.html"
        return render(request, tpl, ctx)
    ctx["step"] = 2 if step == 2 else 1
    return render(request, "forgot_password.html", ctx)


@router.post("/forgot-password/request")
async def forgot_password_request(request: Request, email: str = Form("")):
    clean = (email or "").strip()
    ok, msg, extra = auth.request_password_otp(clean)
    if ok and (extra or {}).get("sent"):
        ctx = {
            "email": (extra or {}).get("email") or clean,
            "status_msg": msg,
            "error": "",
            "cooldown": auth.OTP_RESEND_COOLDOWN_SECONDS,
        }
        return render(request, "partials/forgot_step2.html", ctx)

    cooldown = 0 if ok else int((extra or {}).get("cooldown") or 0)
    return render(
        request,
        "partials/forgot_step1.html",
        {
            "email": clean,
            "error": msg,
            "status_msg": "",
            "cooldown": cooldown,
        },
        status_code=400,
    )


@router.post("/forgot-password/verify")
async def forgot_password_verify(
    request: Request,
    email: str = Form(""),
    otp_code: str = Form(""),
    new_password: str = Form(""),
    confirm_password: str = Form(""),
):
    clean = (email or "").strip()
    ok, msg = auth.verify_password_otp(clean, otp_code, new_password, confirm_password)
    if ok:
        return render(
            request,
            "partials/forgot_done.html",
            {
                "email": clean,
                "status_msg": msg,
            },
        )
    return render(
        request,
        "partials/forgot_step2.html",
        {
            "email": clean,
            "error": msg,
            "status_msg": "",
            "cooldown": 0,
        },
        status_code=400,
    )


@router.get("/ruang-admin")
async def ruang_admin_page(request: Request, key: str = Query(default="")):
    if key:
        ok, msg, user = auth.login_admin("admin", key)
        if ok and user:
            return _finish_login(request, user)
        return render(
            request,
            "ruang_admin.html",
            {"title": "Ruang Admin", "error": msg},
            status_code=401,
        )
    return render(request, "ruang_admin.html", {"title": "Ruang Admin", "error": ""})


@router.post("/ruang-admin")
async def ruang_admin_submit(request: Request, code: str = Form("")):
    ok, msg, user = auth.login_admin("admin", code)
    if ok and user:
        return _finish_login(request, user)
    return render(
        request,
        "ruang_admin.html",
        {"title": "Ruang Admin", "error": msg},
        status_code=401,
    )


@router.get("/change-password")
async def change_password_page(request: Request):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    return render(
        request,
        "change_password.html",
        {
            "title": "Ganti Password",
            "forced": bool(user.get("must_change")),
            "error": "",
        },
    )


@router.post("/change-password")
async def change_password_submit(
    request: Request,
    old_password: str = Form(""),
    new_password: str = Form(""),
    confirm_password: str = Form(""),
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    ok, msg = auth.change_password(user["username"], old_password, new_password, confirm_password)
    if ok:
        target = "/admin" if roles.is_admin(user) else "/dashboard"
        return redirect_with_flash(target, msg, kind="ok")
    return render(
        request,
        "change_password.html",
        {
            "title": "Ganti Password",
            "forced": bool(user.get("must_change")),
            "error": msg,
        },
        status_code=400,
    )


@router.post("/logout")
@router.get("/logout")
async def logout_route(request: Request):
    user = current_user(request)
    tok = getattr(request.state, "session_token", "") or request.cookies.get("ug_session") or ""
    if user:
        try:
            auth.log_logout(user["username"])
        except StorageError:
            pass
    if tok:
        try:
            sessions.revoke(tok)
        except StorageError:
            pass
    resp = RedirectResponse(url="/", status_code=303)
    clear_session_cookies(resp)
    return resp
