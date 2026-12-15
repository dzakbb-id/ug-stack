"""Learning routes: structured lessons and syntax cheat sheets with async web references."""
import urllib.parse

from fastapi import APIRouter, Request

from content.languages import ABOUT, BY_KEY, RESOURCES
from content.lessons import LESSONS
from content.reference import REFERENCE
from routes.deps import render
from services import web_sources as ws

router = APIRouter()


@router.get("/lesson/{lang_key}")
@router.get("/lesson/{lang_key}/{idx}")
async def lesson_page(request: Request, lang_key: str, idx: int = 0):
    key = lang_key if lang_key in BY_KEY else "html"
    lang_obj = BY_KEY[key]
    lessons = LESSONS[key]
    cur_idx = max(0, min(idx, len(lessons) - 1))
    lesson = lessons[cur_idx]
    paragraphs = [p.strip() for p in lesson["body"].split("\n\n") if p.strip()]
    return render(
        request,
        "lesson.html",
        {
            "title": f"Tutorial {lang_obj['name']} — {lesson['title']}",
            "active_nav": "tutorials",
            "active_lang": key,
            "lang_obj": lang_obj,
            "lessons": lessons,
            "idx": cur_idx,
            "lesson": lesson,
            "paragraphs": paragraphs,
            "is_last": cur_idx >= len(lessons) - 1,
            "encoded_code": urllib.parse.quote(lesson.get("code", "")),
        },
    )


@router.get("/partials/lesson-web/{lang_key}")
async def partial_lesson_web(request: Request, lang_key: str):
    key = lang_key if lang_key in BY_KEY else "html"
    lang_obj = BY_KEY[key]
    wiki, wiki_src = ws.wikipedia_summary(lang_obj.get("wiki") or lang_obj["name"])
    mdn_items, mdn_src = ws.mdn_search(lang_obj["name"], n=4)
    so_items, so_src = ws.stackoverflow_top(lang_obj.get("so") or lang_obj["key"], n=4)
    dev_items, dev_src = ws.devto_articles(tag=lang_obj.get("dev") or lang_obj["key"], n=4)
    gh_items, gh_src = ws.github_repos(lang_obj.get("gh") or f"{lang_obj['name']} language", n=4)
    about_pair = ABOUT.get(key)
    res_rows = RESOURCES.get(key, [])
    return render(
        request,
        "partials/lesson_web.html",
        {
            "lang_obj": lang_obj,
            "about_pair": about_pair,
            "res_rows": res_rows,
            "wiki": wiki,
            "wiki_src": wiki_src,
            "mdn_items": mdn_items,
            "mdn_src": mdn_src,
            "so_items": so_items,
            "so_src": so_src,
            "dev_items": dev_items,
            "dev_src": dev_src,
            "gh_items": gh_items,
            "gh_src": gh_src,
        },
    )


@router.get("/references")
@router.get("/references/{lang_key}")
async def references_page(request: Request, lang_key: str = "python", q: str = ""):
    key = lang_key if lang_key in BY_KEY else "python"
    lang_obj = BY_KEY[key]
    items = REFERENCE.get(key, [])
    low = (q or "").strip().lower()
    if low:
        items = [(s, d) for s, d in items if low in s.lower() or low in d.lower()]
    return render(
        request,
        "references.html",
        {
            "title": f"Referensi {lang_obj['name']}",
            "active_nav": "references",
            "active_lang": key,
            "lang_obj": lang_obj,
            "items": items,
            "filter_q": q,
        },
    )


@router.get("/partials/ref-filter/{lang_key}")
async def partial_ref_filter(request: Request, lang_key: str, q: str = ""):
    key = lang_key if lang_key in BY_KEY else "python"
    items = REFERENCE.get(key, [])
    low = (q or "").strip().lower()
    if low:
        items = [(s, d) for s, d in items if low in s.lower() or low in d.lower()]
    return render(
        request,
        "partials/ref_table.html",
        {
            "lang_key": key,
            "items": items,
            "filter_q": q,
        },
    )


@router.get("/partials/ref-web/{lang_key}")
async def partial_ref_web(request: Request, lang_key: str):
    key = lang_key if lang_key in BY_KEY else "python"
    lang_obj = BY_KEY[key]
    mdn_items, mdn_src = ws.mdn_search(lang_obj["name"], n=5)
    so_items, so_src = ws.stackoverflow_top(lang_obj.get("so") or lang_obj["key"], n=5)
    return render(
        request,
        "partials/ref_web.html",
        {
            "lang_obj": lang_obj,
            "mdn_items": mdn_items,
            "mdn_src": mdn_src,
            "so_items": so_items,
            "so_src": so_src,
        },
    )
