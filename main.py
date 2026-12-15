"""UG-Stack FastAPI + Jinja2 + HTMX application entrypoint."""
import os
import urllib.parse

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from routes import admin, auth as auth_routes, chat, dashboard, learn, public, quiz, tryit
from routes.deps import (
    COOKIE_LANG,
    COOKIE_THEME,
    ROOT_DIR,
    clear_session_cookies,
    is_https,
    pop_flash,
    resolve_user,
    set_session_cookies,
)
from services import admin_code, auth, i18n
from services.storage import StorageError

STATIC_DIR = os.path.join(ROOT_DIR, "static")

app = FastAPI(title="UG-Stack")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

_INIT_MARKERS: set[str] = set()


def _ensure_ready() -> None:
    marker = os.getenv("DATABASE_URL") or os.getenv("FLET_APP_STORAGE_DATA") or os.getenv("VERCEL") or "local"
    if marker in _INIT_MARKERS:
        return
    try:
        auth.init_data()
        admin_code.ensure_secret()
        _INIT_MARKERS.add(marker)
    except StorageError:
        pass


@app.middleware("http")
async def session_and_prefs_middleware(request: Request, call_next):
    _ensure_ready()
    cookie_lang = request.cookies.get(COOKIE_LANG, i18n.DEFAULT_LANG)
    request.state.lang = cookie_lang if cookie_lang in i18n.LANGUAGES else i18n.DEFAULT_LANG
    cookie_theme = request.cookies.get(COOKIE_THEME, "light")
    request.state.theme = "dark" if cookie_theme == "dark" else "light"
    request.state.flash = pop_flash(request)

    user, tok, refreshed = resolve_user(request)
    request.state.user = user
    request.state.session_token = tok

    response = await call_next(request)
    if refreshed and user and tok and "set-cookie" not in {k.lower() for k in response.headers}:
        set_session_cookies(response, request, user, tok)
    elif not user and request.cookies.get("ug_session"):
        clear_session_cookies(response)
    return response


@app.get("/manifest.json")
async def pwa_manifest():
    return FileResponse(os.path.join(STATIC_DIR, "manifest.json"), media_type="application/manifest+json")


@app.get("/sw.js")
async def pwa_service_worker():
    resp = FileResponse(os.path.join(STATIC_DIR, "sw.js"), media_type="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.post("/prefs/theme")
async def set_theme(request: Request, theme: str = Form("light")):
    clean = "dark" if theme == "dark" else "light"
    resp = RedirectResponse(url=_safe_next(request), status_code=303)
    resp.set_cookie(COOKIE_THEME, clean, max_age=365 * 86400, samesite="lax", secure=is_https(request), path="/")
    return resp


@app.get("/prefs/lang/{code}")
@app.post("/prefs/lang/{code}")
async def set_language(request: Request, code: str):
    clean = code if code in i18n.LANGUAGES else i18n.DEFAULT_LANG
    resp = RedirectResponse(url=_safe_next(request), status_code=303)
    resp.set_cookie(COOKIE_LANG, clean, max_age=365 * 86400, samesite="lax", secure=is_https(request), path="/")
    return resp


def _safe_next(request: Request) -> str:
    ref = request.query_params.get("next") or request.headers.get("referer") or "/"
    parsed = urllib.parse.urlparse(ref)
    if parsed.path and parsed.path.startswith("/"):
        return parsed.path + (f"?{parsed.query}" if parsed.query else "")
    return "/"


for _router in (
    public.router,
    learn.router,
    quiz.router,
    tryit.router,
    auth_routes.router,
    dashboard.router,
    admin.router,
    chat.router,
):
    app.include_router(_router)


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.getenv("UG_HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8550")),
        reload=False,
    )
