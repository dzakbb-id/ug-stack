"""Code sandbox simulator and step-by-step algorithm visualizer routes."""
from fastapi import APIRouter, Form, Request

from routes.deps import (
    ALGO_OPTIONS,
    SAMPLES_ID,
    current_lang,
    render,
    resolve_lang_name,
    samples_for,
    tr_lines,
)
from services import simulator

router = APIRouter()


@router.get("/tryit")
async def tryit_page(request: Request, lang: str = "Python", code: str = ""):
    ui_lang = current_lang(request)
    chosen = resolve_lang_name(lang)
    samples = samples_for(ui_lang)
    initial_code = code if code else samples.get(chosen, samples["Python"])
    output = tr_lines(simulator.run_code(chosen, initial_code), ui_lang)
    algo_steps, algo_summary = simulator.simulate_algorithm("binary_search", "12, 4, 7, 1, 9, 15, 22", "9")
    return render(
        request,
        "tryit.html",
        {
            "title": "Simulasi Kode & Algoritma",
            "chosen_lang": chosen,
            "sample_langs": list(SAMPLES_ID.keys()),
            "code": initial_code,
            "output": output,
            "algo_options": ALGO_OPTIONS,
            "algo": "binary_search",
            "nums": "12, 4, 7, 1, 9, 15, 22",
            "target": "9",
            "algo_steps": [tr_lines(s, ui_lang) for s in algo_steps],
            "algo_summary": tr_lines(algo_summary, ui_lang),
        },
    )


@router.get("/tryit/sample")
async def tryit_sample(request: Request, lang: str = "Python"):
    ui_lang = current_lang(request)
    chosen = resolve_lang_name(lang)
    samples = samples_for(ui_lang)
    code = samples.get(chosen, samples["Python"])
    output = tr_lines(simulator.run_code(chosen, code), ui_lang)
    return render(
        request,
        "partials/tryit_editor_inner.html",
        {
            "chosen_lang": chosen,
            "sample_langs": list(SAMPLES_ID.keys()),
            "code": code,
            "output": output,
        },
    )


@router.post("/tryit/run")
async def tryit_run(request: Request, lang: str = Form("Python"), code: str = Form("")):
    ui_lang = current_lang(request)
    chosen = resolve_lang_name(lang)
    output = tr_lines(simulator.run_code(chosen, code or ""), ui_lang)
    return render(request, "partials/tryit_output.html", {"output": output})


@router.post("/tryit/algo")
async def tryit_algo(
    request: Request,
    algo: str = Form("binary_search"),
    nums: str = Form("12, 4, 7, 1, 9, 15, 22"),
    target: str = Form("9"),
):
    ui_lang = current_lang(request)
    steps, summary = simulator.simulate_algorithm(algo, nums, target)
    return render(
        request,
        "partials/algo_output.html",
        {
            "algo_steps": [tr_lines(s, ui_lang) for s in steps],
            "algo_summary": tr_lines(summary, ui_lang),
        },
    )
