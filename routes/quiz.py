"""Quiz workspace, grading, and certificate management/verification routes."""
import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from content.languages import BY_KEY, LANGS
from content.quizzes import PASS_PERCENT
from routes.deps import (
    LEVEL_META,
    current_lang,
    current_user,
    redirect_with_flash,
    render,
    samples_for,
    sign_quiz_attempt,
    verify_quiz_attempt,
)
from services import quiz, quiz_admin
from services.storage import StorageError

router = APIRouter()


@router.get("/exercises")
async def exercises_hub(request: Request, level: str = "beginner"):
    user = current_user(request)
    lvl_key = quiz_admin.normalize_quiz_level(level)
    try:
        results = quiz.get_results(user["username"]) if user else {}
    except StorageError:
        results = {}
    cards = []
    for l in LANGS:
        rec = results.get(l["key"])
        lvl_scores = dict((rec or {}).get("levels") or {})
        active_score = lvl_scores.get(lvl_key)
        cards.append({
            "lang": l,
            "rec": rec,
            "level_scores": lvl_scores,
            "level_scores_json": json.dumps(lvl_scores),
            "active_score": active_score,
            "pool_count": len(quiz_admin.get_question_pool(l["key"])),
        })
    return render(
        request,
        "exercises.html",
        {
            "title": "Latihan dan Quiz",
            "active_nav": "exercises",
            "level_meta": LEVEL_META,
            "active_level": lvl_key,
            "cards": cards,
            "pass_percent": PASS_PERCENT,
        },
    )


@router.get("/quiz/{lang_key}")
async def quiz_page(request: Request, lang_key: str, level: str = "beginner"):
    key = lang_key if lang_key in BY_KEY else "html"
    lang_obj = BY_KEY[key]
    lvl_key = quiz_admin.normalize_quiz_level(level)
    lvl_name = quiz_admin.QUIZ_LEVEL_MAP[lvl_key]
    questions = quiz_admin.get_attempt_questions(key, count=20, level=lvl_key)
    attempt_token = sign_quiz_attempt(key, lvl_key, questions)
    samples = samples_for(current_lang(request))
    return render(
        request,
        "quiz.html",
        {
            "title": f"Quiz {lang_obj['name']}",
            "active_nav": "exercises",
            "active_lang": key,
            "lang_obj": lang_obj,
            "level_key": lvl_key,
            "level_name": lvl_name,
            "level_meta": LEVEL_META,
            "questions": questions,
            "attempt_token": attempt_token,
            "letters": "ABCD",
            "sample_code": samples.get(lang_obj["name"], samples["Python"]),
        },
    )


@router.post("/quiz/{lang_key}/submit")
async def quiz_submit(request: Request, lang_key: str):
    key = lang_key if lang_key in BY_KEY else "html"
    lang_obj = BY_KEY[key]
    form = await request.form()
    token = str(form.get("attempt_token") or "")
    verified = verify_quiz_attempt(token, key)
    if verified:
        lvl_key, questions = verified
    else:
        lvl_key = quiz_admin.normalize_quiz_level(str(form.get("level_key") or "beginner"))
        questions = quiz_admin.get_questions(key)

    answers = []
    for i in range(len(questions)):
        raw = form.get(f"q_{i}")
        try:
            answers.append(int(raw) if raw is not None and str(raw).strip() != "" else None)
        except ValueError:
            answers.append(None)

    res = quiz.grade(key, answers, questions=questions, level=lvl_key)
    user = current_user(request)
    saved_error = ""
    if user:
        try:
            quiz.save_result(user["username"], key, res)
        except StorageError as e:
            saved_error = str(e)

    return render(
        request,
        "partials/quiz_result.html",
        {
            "lang_obj": lang_obj,
            "res": res,
            "questions": questions,
            "pass_percent": PASS_PERCENT,
            "saved_error": saved_error,
        },
    )


@router.get("/certificates")
async def certificates_page(request: Request):
    user = current_user(request)
    certs = {}
    if user:
        for l in LANGS:
            try:
                c = quiz.certificate(user["username"], l["key"])
            except StorageError:
                c = None
            if c:
                certs[l["key"]] = c
    return render(
        request,
        "certificates.html",
        {
            "title": "Sertifikat Kelulusan",
            "active_nav": "certificates",
            "certs": certs,
            "pass_percent": PASS_PERCENT,
        },
    )


@router.post("/certificates/verify")
async def certificates_verify(request: Request, code: str = Form("")):
    clean = (code or "").strip()
    found = None
    err = ""
    if not clean:
        err = "Kode verifikasi tidak boleh kosong."
    else:
        try:
            found = quiz.verify_certificate(clean)
        except StorageError as e:
            err = str(e)
    return render(
        request,
        "partials/cert_verify.html",
        {
            "code": clean,
            "found": found,
            "err": err,
        },
    )


@router.get("/certificate/{lang_key}")
async def certificate_detail(request: Request, lang_key: str):
    user = current_user(request)
    if not user:
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")
    key = lang_key if lang_key in BY_KEY else "html"
    try:
        cert = quiz.certificate(user["username"], key)
    except StorageError:
        cert = None
    if not cert:
        return RedirectResponse(url="/certificates", status_code=303)
    return render(
        request,
        "certificate_detail.html",
        {
            "title": f"Sertifikat {cert['lang']}",
            "active_nav": "certificates",
            "cert": cert,
            "lang_obj": BY_KEY[key],
        },
    )
