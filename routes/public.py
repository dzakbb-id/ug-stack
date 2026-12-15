"""Public pages: home, tutorials, roadmap, search, info, and async web feed partials."""
from datetime import date
import urllib.parse

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from content.languages import BY_KEY, INFO, LANGS, ROADMAP, find_lang
from content.lessons import LESSONS
from routes.deps import (
    COURSES,
    HOME_TABS,
    SUGGESTIONS,
    current_lang,
    current_user,
    render,
    samples_for,
)
from services import content_search, modules as module_service, progress, web_sources as ws
from services.storage import StorageError

router = APIRouter()


@router.get("/")
async def home_page(request: Request):
    user = current_user(request)
    lang = current_lang(request)
    prog_text = ""
    if user and user.get("role") != "admin":
        try:
            ids = [m["id"] for m in module_service.list_modules()]
            pct = progress.percent(progress.get_done(user["username"]), ids)
            prog_text = f"{pct:.0f}% progres"
        except StorageError:
            prog_text = ""

    items = [(k, i, l) for k, ls in LESSONS.items() for i, l in enumerate(ls)]
    s_key, s_idx, s_lesson = items[date.today().toordinal() % len(items)]
    samples = samples_for(lang)
    return render(
        request,
        "home.html",
        {
            "title": "UG-Stack - Belajar Coding",
            "courses": COURSES,
            "home_tabs": HOME_TABS,
            "active_tab": "HTML",
            "sample_code": samples["HTML"],
            "progress_text": prog_text,
            "snippet": {
                "lang_key": s_key,
                "lang": BY_KEY[s_key],
                "index": s_idx,
                "lesson": s_lesson,
            },
        },
    )


@router.get("/partials/code-preview")
async def partial_code_preview(request: Request, tab: str = "HTML"):
    lang = current_lang(request)
    samples = samples_for(lang)
    chosen = tab if tab in HOME_TABS else "HTML"
    return render(
        request,
        "partials/code_preview.html",
        {
            "home_tabs": HOME_TABS,
            "active_tab": chosen,
            "sample_code": samples.get(chosen, samples["HTML"]),
            "encoded_code": urllib.parse.quote(samples.get(chosen, samples["HTML"])),
        },
    )


@router.get("/partials/community")
async def partial_community(request: Request):
    articles, art_src = ws.devto_articles(top=30, n=5)
    repos, repo_src = ws.github_repos("programming language", n=5)
    return render(
        request,
        "partials/community.html",
        {
            "articles": articles,
            "art_src": art_src,
            "repos": repos,
            "repo_src": repo_src,
        },
    )


@router.get("/tutorials")
async def tutorials_page(request: Request):
    return render(
        request,
        "tutorials.html",
        {
            "title": "Tutorial UG-Stack",
            "active_nav": "tutorials",
            "lessons_map": LESSONS,
        },
    )


@router.get("/roadmap")
async def roadmap_page(request: Request):
    return render(
        request,
        "roadmap.html",
        {
            "title": "Alur Belajar Pemrograman",
            "active_nav": "roadmap",
            "roadmap": ROADMAP,
        },
    )


@router.get("/search")
async def search_page(request: Request, q: str = ""):
    clean_q = (q or "").strip()
    if clean_q:
        found = find_lang(clean_q)
        if found and request.query_params.get("direct") == "1":
            return RedirectResponse(url=f"/lesson/{found['key']}/0", status_code=303)
    res = content_search.search_content(clean_q) if len(clean_q) >= 2 else {"languages": [], "lessons": [], "reference": []}
    total = len(res["languages"]) + len(res["lessons"]) + len(res["reference"])
    return render(
        request,
        "search.html",
        {
            "title": "Pencarian",
            "query": clean_q,
            "suggestions": SUGGESTIONS,
            "res": res,
            "total": total,
        },
    )


@router.get("/partials/search-web")
async def partial_search_web(request: Request, q: str = ""):
    clean_q = (q or "").strip()
    mdn_items, mdn_src = ws.mdn_search(clean_q, n=5) if len(clean_q) >= 2 else ([], "offline")
    so_items, so_src = ws.stackoverflow_search(clean_q, n=5) if len(clean_q) >= 2 else ([], "offline")
    return render(
        request,
        "partials/search_web.html",
        {
            "query": clean_q,
            "mdn_items": mdn_items,
            "mdn_src": mdn_src,
            "so_items": so_items,
            "so_src": so_src,
        },
    )


@router.get("/info/{key}")
async def info_page(request: Request, key: str):
    data = INFO.get(key) or INFO["tentang"]
    return render(
        request,
        "info.html",
        {
            "title": data["title"],
            "info_key": key,
            "info": data,
        },
    )
