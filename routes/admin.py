"""Admin and Dosen management routes across all 7 tabs."""
from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from fastapi.responses import RedirectResponse

from content.languages import LANGS
from routes.deps import current_user, redirect_with_flash, render
from services import (
    audit,
    auth,
    backup,
    csv_io,
    quiz_admin,
    reports,
    roles,
    settings,
)
from services.storage import StorageError

router = APIRouter()

TABS = [
    ("ringkasan", "Ringkasan"),
    ("laporan", "Progres Mahasiswa & Dosen"),
    ("pengguna", "Pengguna"),
    ("akun", "Buat Akun"),
    ("soal", "Soal Quiz"),
    ("log", "Log Aktivitas"),
    ("data", "Data (Cadangan/CSV)"),
]
DOSEN_TABS = ("laporan", "soal")


def _allowed_tabs(user: dict) -> list[str]:
    return [k for k, _ in TABS] if roles.is_admin(user) else list(DOSEN_TABS)


def _tab_context(
    user: dict,
    tab: str,
    kw: str = "",
    sort_by: str = "persen",
    desc: int = 1,
    role_filter: str = "semua",
    log_page: int = 1,
    log_kw: str = "",
    smtp_test_msg: str = "",
    smtp_test_ok: bool | None = None,
) -> dict:
    allowed = _allowed_tabs(user)
    if tab not in allowed:
        tab = allowed[0]
    ctx = {
        "title": "Panel Admin & Pengajar",
        "tab": tab,
        "tabs": [(k, lbl) for k, lbl in TABS if k in allowed],
        "kw": kw,
        "sort_by": sort_by,
        "desc": desc,
        "role_filter": role_filter,
        "log_page": log_page,
        "log_kw": log_kw,
        "smtp_test_msg": smtp_test_msg,
        "smtp_test_ok": smtp_test_ok,
    }
    try:
        if tab == "ringkasan":
            ctx["stats"] = reports.system_stats(user)
        elif tab == "laporan":
            ctx["report_rows"] = reports.progress_overview(
                user, keyword=kw, sort_by=sort_by, descending=bool(desc), role_filter=role_filter
            )
        elif tab == "pengguna":
            ctx["users_list"] = auth.list_users(user)
            ctx["reg_open"] = settings.registration_open()
            ctx["smtp_cfg"] = settings.get_smtp_config()
            ctx["roles_list"] = roles.ROLES
        elif tab == "soal":
            ctx["custom_questions"] = quiz_admin.list_custom()
        elif tab == "log":
            logs, total_p, total_count = audit.list_logs(page=log_page, per_page=10, keyword=log_kw)
            ctx["logs"] = logs
            ctx["cur_page"] = max(1, min(log_page, total_p))
            ctx["total_pages"] = total_p
            ctx["total_logs"] = total_count
        elif tab == "data":
            ctx["backups"] = backup.list_backups()
    except StorageError as e:
        ctx["storage_err"] = str(e)
    return ctx


def _guard_staff(request: Request):
    user = current_user(request)
    if not user:
        return None, redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    if not roles.can_manage_content(user):
        return None, redirect_with_flash("/dashboard", "Halaman ini hanya untuk admin atau dosen.", "err")
    return user, None


def _guard_admin(request: Request):
    user, resp = _guard_staff(request)
    if resp:
        return None, resp
    if not roles.is_admin(user):
        return None, redirect_with_flash("/admin?tab=laporan", "Hanya admin yang berhak mengakses fitur ini.", "err")
    return user, None


@router.get("/admin")
async def admin_page(
    request: Request,
    tab: str = "ringkasan",
    kw: str = "",
    sort_by: str = "persen",
    desc: int = 1,
    role_filter: str = "semua",
    log_page: int = 1,
    log_kw: str = "",
):
    user, err_resp = _guard_staff(request)
    if err_resp:
        return err_resp
    ctx = _tab_context(
        user, tab, kw=kw, sort_by=sort_by, desc=desc, role_filter=role_filter, log_page=log_page, log_kw=log_kw
    )
    return render(request, "admin.html", ctx)


@router.get("/admin/tab/{tab}")
async def admin_tab_partial(
    request: Request,
    tab: str,
    kw: str = "",
    sort_by: str = "persen",
    desc: int = 1,
    role_filter: str = "semua",
    log_page: int = 1,
    log_kw: str = "",
):
    user, err_resp = _guard_staff(request)
    if err_resp:
        return err_resp
    allowed = _allowed_tabs(user)
    if tab not in allowed:
        tab = allowed[0]
    ctx = _tab_context(
        user, tab, kw=kw, sort_by=sort_by, desc=desc, role_filter=role_filter, log_page=log_page, log_kw=log_kw
    )
    tpl_map = {
        "ringkasan": "partials/admin_overview.html",
        "laporan": "partials/admin_report.html",
        "pengguna": "partials/admin_users.html",
        "akun": "partials/admin_accounts.html",
        "soal": "partials/admin_quiz.html",
        "log": "partials/admin_logs.html",
        "data": "partials/admin_data.html",
    }
    return render(request, tpl_map[tab], ctx)


@router.post("/admin/users/role")
async def admin_set_role(request: Request, target: str = Form(""), role: str = Form("mahasiswa")):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = auth.set_role(user, target, role)
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_users.html", _tab_context(user, "pengguna"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/users/reset")
async def admin_reset_password(request: Request, target: str = Form(""), temp_password: str = Form("")):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = auth.reset_password(user, target, temp_password or "Sementara123")
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_users.html", _tab_context(user, "pengguna"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/users/delete")
async def admin_delete_user(request: Request, target: str = Form("")):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = auth.delete_user(user, target)
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_users.html", _tab_context(user, "pengguna"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/users/clear-non-admin")
async def admin_clear_non_admin(request: Request):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = auth.clear_non_admin_users(user)
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_users.html", _tab_context(user, "pengguna"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/settings/registration")
async def admin_toggle_registration(request: Request, reg_open: str = Form("0")):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = settings.set_registration_open(user, reg_open in ("1", "true", "on"))
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_users.html", _tab_context(user, "pengguna"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/settings/smtp")
async def admin_save_smtp(
    request: Request,
    smtp_host: str = Form("smtp.gmail.com"),
    smtp_port: str = Form("465"),
    smtp_user: str = Form(""),
    smtp_password: str = Form(""),
):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = settings.set_smtp_config(user, smtp_user, smtp_password, smtp_host=smtp_host, smtp_port=smtp_port)
    if request.headers.get("HX-Request") == "true":
        ctx = _tab_context(user, "pengguna", smtp_test_msg=msg, smtp_test_ok=ok)
        return render(request, "partials/admin_users.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/settings/smtp-test")
async def admin_test_smtp(request: Request):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = auth.test_smtp_connection(user)
    if request.headers.get("HX-Request") == "true":
        ctx = _tab_context(user, "pengguna", smtp_test_msg=msg, smtp_test_ok=ok)
        return render(request, "partials/admin_users.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=pengguna", msg, kind="ok" if ok else "err")


@router.post("/admin/users/create")
async def admin_create_user(
    request: Request,
    username: str = Form(""),
    role: str = Form("mahasiswa"),
    temp_password: str = Form(""),
    email: str = Form(""),
):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg, temp_pw = auth.create_user(user, username, role, temp_password=temp_password or None, email=email or None)
    if request.headers.get("HX-Request") == "true":
        ctx = _tab_context(user, "akun")
        ctx["create_msg"] = msg
        ctx["create_ok"] = ok
        ctx["created_pw"] = temp_pw if ok else ""
        return render(request, "partials/admin_accounts.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=akun", msg, kind="ok" if ok else "err")


@router.post("/admin/users/import-csv")
async def admin_import_users_csv(
    request: Request,
    csv_text: str = Form(""),
    csv_file: UploadFile | None = File(default=None),
):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    payload = csv_text
    if csv_file and csv_file.filename:
        raw = await csv_file.read()
        payload = raw.decode("utf-8", errors="replace")
    ok, msg = auth.import_users_csv(user, payload)
    if request.headers.get("HX-Request") == "true":
        ctx = _tab_context(user, "akun")
        ctx["csv_msg"] = msg
        ctx["csv_ok"] = ok
        return render(request, "partials/admin_accounts.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=akun", msg, kind="ok" if ok else "err")


@router.post("/admin/quiz/add")
async def admin_add_question(
    request: Request,
    lang_key: str = Form("python"),
    q: str = Form(""),
    opt_a: str = Form(""),
    opt_b: str = Form(""),
    opt_c: str = Form(""),
    opt_d: str = Form(""),
    answer: int = Form(0),
    explain: str = Form(""),
):
    user, err_resp = _guard_staff(request)
    if err_resp:
        return err_resp
    ok, msg = quiz_admin.add_question(
        user,
        lang_key,
        {"q": q, "options": [opt_a, opt_b, opt_c, opt_d], "answer": answer, "explain": explain},
    )
    if request.headers.get("HX-Request") == "true":
        ctx = _tab_context(user, "soal")
        return render(request, "partials/admin_quiz.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=soal", msg, kind="ok" if ok else "err")


@router.post("/admin/quiz/delete")
async def admin_delete_question(request: Request, lang_key: str = Form(""), qid: int = Form(0)):
    user, err_resp = _guard_staff(request)
    if err_resp:
        return err_resp
    ok, msg = quiz_admin.delete_question(user, lang_key, qid)
    if request.headers.get("HX-Request") == "true":
        ctx = _tab_context(user, "soal")
        return render(request, "partials/admin_quiz.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=soal", msg, kind="ok" if ok else "err")


@router.post("/admin/backup/create")
async def admin_create_backup(request: Request):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = backup.create_backup(user)
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_data.html", _tab_context(user, "data"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=data", msg, kind="ok" if ok else "err")


@router.post("/admin/backup/restore")
async def admin_restore_backup(request: Request, name: str = Form("")):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    ok, msg = backup.restore_backup(user, name)
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_data.html", _tab_context(user, "data"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=data", msg, kind="ok" if ok else "err")


@router.get("/admin/csv/export")
async def admin_export_csv(request: Request):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    csv_data = csv_io.export_modules_csv()
    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="ugstack_modules.csv"'},
    )


@router.post("/admin/csv/import")
async def admin_import_modules_csv(
    request: Request,
    csv_text: str = Form(""),
    csv_file: UploadFile | None = File(default=None),
):
    user, err_resp = _guard_admin(request)
    if err_resp:
        return err_resp
    payload = csv_text
    if csv_file and csv_file.filename:
        raw = await csv_file.read()
        payload = raw.decode("utf-8", errors="replace")
    ok, msg = csv_io.import_modules_csv(user, payload)
    if request.headers.get("HX-Request") == "true":
        return render(request, "partials/admin_data.html", _tab_context(user, "data"), toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/admin?tab=data", msg, kind="ok" if ok else "err")
