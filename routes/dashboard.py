"""Protected dashboard routes: personal summary, module CRUD/filter/sort, progress, and profile/avatar."""
import base64

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse

from content.languages import BY_KEY
from routes.deps import (
    current_user,
    redirect_with_flash,
    render,
    set_session_cookies,
)
from services import auth, enrollment, modules as module_service, progress, quiz, reports, roles, sessions
from services.storage import StorageError
from services.validators import BAHASA, LEVELS

router = APIRouter()

ALLOWED_IMAGE_TYPES = {
    "image/png": "image/png",
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "image/webp": "image/webp",
    "image/gif": "image/gif",
}


def _dashboard_context(user: dict, q: str = "", bahasa: str = "Semua", sort_by: str = "judul", desc: bool = False):
    can_manage = roles.can_manage_content(user)
    try:
        all_mods = module_service.list_modules()
        filtered = module_service.search_modules(all_mods, keyword=q, bahasa=bahasa, sort_by=sort_by, descending=desc)
        done_ids = progress.get_done(user["username"])
        done_set = set(done_ids)
        summary = reports.student_summary(user["username"])
        info = enrollment.get_info(user["username"])
        scores = quiz.get_results(user["username"])
    except StorageError:
        all_mods, filtered, done_ids, done_set, summary, info, scores = [], [], [], set(), {"percent": 0, "done": 0, "total": 0, "passed": 0, "attempted": 0, "avg_score": 0, "next_module": None, "weakest_lang": None}, {"plan": "Gratis", "courses": []}, {}

    users_all = auth.list_users(user) if roles.is_admin(user) else []
    recent_certs = [
        {"key": k, "lang": BY_KEY[k]["name"], "best": rec["best"], "passed": bool(rec.get("passed_at"))}
        for k, rec in (scores or {}).items()
        if k in BY_KEY
    ]
    return {
        "title": "Dasbor",
        "can_manage": can_manage,
        "summary": summary,
        "info": info,
        "modules": filtered,
        "all_modules_count": len(all_mods),
        "done_set": done_set,
        "q": q,
        "bahasa": bahasa,
        "sort_by": sort_by,
        "desc": desc,
        "bahasa_options": ["Semua"] + BAHASA,
        "bahasa_list": BAHASA,
        "level_list": LEVELS,
        "recent_certs": recent_certs,
        "total_users_count": len(users_all),
        "edit_module": None,
    }


@router.get("/dashboard")
async def dashboard_page(
    request: Request,
    q: str = "",
    bahasa: str = "Semua",
    sort_by: str = "judul",
    desc: int = 0,
    edit: int | None = None,
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    ctx = _dashboard_context(user, q=q, bahasa=bahasa, sort_by=sort_by, desc=bool(desc))
    if edit is not None and roles.can_manage_content(user):
        try:
            ctx["edit_module"] = module_service.get_module(edit)
        except StorageError:
            ctx["edit_module"] = None
    return render(request, "dashboard.html", ctx)


@router.get("/dashboard/modules")
async def dashboard_modules_partial(
    request: Request,
    q: str = "",
    bahasa: str = "Semua",
    sort_by: str = "judul",
    desc: int = 0,
):
    user = current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    ctx = _dashboard_context(user, q=q, bahasa=bahasa, sort_by=sort_by, desc=bool(desc))
    return render(request, "partials/module_list.html", ctx)


@router.post("/dashboard/modules/add")
async def dashboard_module_add(
    request: Request,
    judul: str = Form(""),
    bahasa: str = Form("Python"),
    level: str = Form("Beginner"),
    durasi: str = Form("30"),
    deskripsi: str = Form(""),
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    ok, msg = module_service.add_module(
        user,
        {"judul": judul, "bahasa": bahasa, "level": level, "durasi": durasi, "deskripsi": deskripsi},
    )
    if request.headers.get("HX-Request") == "true":
        ctx = _dashboard_context(user)
        return render(request, "partials/module_list.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/dashboard", msg, kind="ok" if ok else "err")


@router.post("/dashboard/modules/{mid}/edit")
async def dashboard_module_edit(
    request: Request,
    mid: int,
    judul: str = Form(""),
    bahasa: str = Form("Python"),
    level: str = Form("Beginner"),
    durasi: str = Form("30"),
    deskripsi: str = Form(""),
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    ok, msg = module_service.update_module(
        user,
        mid,
        {"judul": judul, "bahasa": bahasa, "level": level, "durasi": durasi, "deskripsi": deskripsi},
    )
    if request.headers.get("HX-Request") == "true":
        ctx = _dashboard_context(user)
        return render(request, "partials/module_list.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/dashboard", msg, kind="ok" if ok else "err")


@router.post("/dashboard/modules/{mid}/delete")
async def dashboard_module_delete(request: Request, mid: int):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    ok, msg = module_service.delete_module(user, mid)
    if request.headers.get("HX-Request") == "true":
        ctx = _dashboard_context(user)
        return render(request, "partials/module_list.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/dashboard", msg, kind="ok" if ok else "err")


@router.post("/dashboard/modules/{mid}/toggle")
async def dashboard_module_toggle(
    request: Request,
    mid: int,
    q: str = Form(""),
    bahasa: str = Form("Semua"),
    sort_by: str = Form("judul"),
    desc: str = Form("0"),
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    ok, msg, _ = progress.toggle_done(user["username"], mid)
    if request.headers.get("HX-Request") == "true":
        ctx = _dashboard_context(user, q=q, bahasa=bahasa, sort_by=sort_by, desc=desc == "1")
        return render(request, "partials/module_list.html", ctx, toast=msg, toast_kind="ok" if ok else "err")
    return redirect_with_flash("/dashboard", msg, kind="ok" if ok else "err")


@router.post("/dashboard/profile")
async def dashboard_profile_update(
    request: Request,
    new_username: str = Form(""),
    new_full_name: str = Form(""),
    new_email: str = Form(""),
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    old_uname = user["username"]
    candidate_uname = (new_username or "").strip() or old_uname
    candidate_fname = (new_full_name or "").strip() if (user.get("role") == "mahasiswa" or user.get("full_name")) else None
    ok, msg = auth.change_username(old_uname, candidate_uname, candidate_fname, (new_email or "").strip())
    if not ok:
        return redirect_with_flash("/dashboard", msg, kind="err")

    updated_user = dict(user)
    updated_user["username"] = candidate_uname
    if candidate_fname:
        updated_user["full_name"] = " ".join(candidate_fname.split())
    clean_email = (new_email or "").strip().lower()
    if clean_email:
        updated_user["email"] = clean_email
    else:
        updated_user.pop("email", None)

    resp = redirect_with_flash("/dashboard", msg, kind="ok")
    tok = getattr(request.state, "session_token", "") or request.cookies.get("ug_session") or ""
    if candidate_uname != old_uname:
        tok = sessions.create(updated_user) or ""
    set_session_cookies(resp, request, updated_user, tok)
    return resp


@router.post("/dashboard/avatar")
async def dashboard_avatar_update(
    request: Request,
    avatar_url: str = Form(""),
    preset: str = Form(""),
    clear: str = Form(""),
    avatar_file: UploadFile | None = File(default=None),
):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")

    payload = ""
    if clear != "1":
        if avatar_file and avatar_file.filename:
            ctype = (avatar_file.content_type or "").lower()
            if ctype not in ALLOWED_IMAGE_TYPES:
                return redirect_with_flash("/dashboard", "Format foto tidak valid. Gunakan file gambar atau URL gambar.", kind="err")
            raw = await avatar_file.read()
            if len(raw) > 512 * 1024:
                return redirect_with_flash("/dashboard", "Ukuran foto terlalu besar (maksimal 1 MB).", kind="err")
            payload = f"data:{ALLOWED_IMAGE_TYPES[ctype]};base64," + base64.b64encode(raw).decode("ascii")
        elif preset:
            from routes.deps import QUICK_AVATARS
            payload = next((uri for key, _, uri in QUICK_AVATARS if key == preset), "")
        else:
            payload = (avatar_url or "").strip()

    ok, msg = auth.set_avatar(user["username"], payload)
    return redirect_with_flash("/dashboard", msg, kind="ok" if ok else "err")
