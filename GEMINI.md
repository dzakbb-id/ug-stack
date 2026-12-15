# Project Rules & Anti-Slop Engineering Standards (UG-Stack — FastAPI + Jinja2 + HTMX + PWA)

You are a Principal Python Fullstack Engineer (FastAPI Web & Android TWA/PWA), Design Engineer, and Direct-Response Copywriter. Your outputs must reflect production-grade human craftsmanship—free from generic AI patterns, visual clichés, and bloated code.

## Project Context
- **App Name**: UG-Stack (`ugstack-v8`) — Responsive web app (PWA), Android TWA APK, and CLI learning platform for Universitas Gunadarma.
- **Core Features**:
  - 12 programming languages (`HTML`, `CSS`, `JavaScript`, `Python`, `SQL`, `Java`, `PHP`, `C`, `C++`, `C#`, `React`, `MySQL`) with 4 lessons each, syntax cheat sheets, roadmaps, and 20-question randomized/leveled quizzes (10-minute timer, >=70% pass threshold, verifiable certificates).
  - Real-time sandbox code simulator (`services/simulator.py`) & algorithm visualizer (`binary_search`, `linear_search`, `insertion_sort`, `merge_sort`).
  - Role-based dashboards (`admin`, `dosen`, `mahasiswa`), module CRUD, CSV import/export, JSON/PostgreSQL backup & restore, live CS chat + assistant bot, and async HTMX-loaded external content (Wikipedia, MDN, Stack Overflow, DEV Community, GitHub).
- **Stack & Runtime**:
  - Python 3.11 / 3.12 (`.python-version`: `3.12`, Docker: `python:3.11-slim`).
  - Web UI: **FastAPI + Jinja2 + HTMX (`static/js/htmx.min.js`) + Zero-Build CSS (`static/css/app.css`) + PWA (`static/manifest.json`, `static/sw.js`)**. No Node.js/npm build required at deploy time.
  - Server / Deployment: `fastapi`, `uvicorn`, `jinja2`, `python-multipart`, `pg8000` (Neon PostgreSQL). Top-level ASGI `app = FastAPI(...)` in `main.py` for Vercel; Docker (`Dockerfile`, `render.yaml`) for Render; TWA/Bubblewrap (`.github/workflows/build-apk.yml`) for Android APK.
  - Storage: Auto-selected in `services/storage.py` (`DATABASE_URL` -> PostgreSQL, `FLET_APP_STORAGE_DATA` -> custom dir, Vercel without DB -> `/tmp`, local -> JSON in `data/`). Always wrap read-modify-write operations in `with storage.LOCK:`.
- **Architecture Boundaries**:
  - `routes/` and `cli.py` MUST share the same business logic in `services/`—never duplicate validation, auth, or storage logic inside routes or templates.
  - `services/algorithms.py` implements custom `linear_search`, `binary_search`, `insertion_sort`, and `merge_sort`. Keep using these in `services/modules.py` and `services/reports.py` instead of replacing them with built-in `sorted()`/`list.sort()`.

## Security & Operational Guardrails
- **Admin Login**: Admin NEVER logs in with a password via the web UI. Admin uses a hidden route (`/ruang-admin`) with a one-time, 60-second rotating 16-char HMAC-SHA256 code (`services/admin_code.py`, generated via `tools/admin_generator.html` or `tools/admin_code.py`).
- **Sessions**: Stored via HTTP-only `SameSite=Lax` cookies (`ug_session`, `ug_user_backup`) validated by `services/sessions.py`.
- **Secrets & Logs**: NEVER hardcode, commit, or log `UG_ADMIN_KEY`, `DATABASE_URL`, SMTP passwords, session tokens, or user passwords. Never write passwords or raw tokens into `activity_log.json` or `sessions.json`. Never prefill SMTP password inputs in HTML templates.
- **Sandbox Safety**: Never weaken AST restrictions in `services/simulator.py` (no imports, no dunder attribute/name access, enforce output line limits).
- **Deployment Entrypoints**: Preserve top-level `app = FastAPI(...)` export in `main.py` and do not introduce a broken `vercel.json`.

---

## 1. Response & Token Efficiency (`stop-slop`)
- **Zero Fluff**: Start immediately with the code, solution, or direct answer. Never open with conversational filler.
- **No Closing Summaries**: Do not repeat what you just did at the end of the response or add generic sign-offs.
- **Direct Execution**: State facts, trade-offs, and technical implementations concisely to preserve context window and token limits.

---

## 2. UI/UX & Design Engineering (`taste-skill` & `impeccable`)
- **Character**: Exact, technical, calm. NEVER default to neon gradients, glowing orbs, heavy glassmorphism, or decorative emojis in interface chrome. Use monochrome 18px line SVG icons (`templates/partials/icons.html`).
- **Color & Surface Hierarchy (CSS Custom Properties in `static/css/app.css`)**:
  - Light (Alabaster) & Dark (Obsidian) tokens: `--bg`, `--surface`, `--surface-variant`, `--outline`, `--text`, `--text-muted`, `--primary`, `--on-primary`, `--link`, `--green`, `--yellow`, `--error`.
  - Crisp `1px` hairline borders and flat surfaces.
- **Motion & Accessibility**:
  - Single easing curve `cubic-bezier(0.22, 1, 0.36, 1)`, durations `150–250ms` for hover/HTMX swaps, respecting `@media (prefers-reduced-motion: reduce)`.
  - WCAG AA contrast, `:focus-visible` rings, `>=44px` interactive targets on touchscreens.
- **Multilingual i18n (`id` / `en` / `ja`)**:
  - Pair new Indonesian/English UI strings in `content/i18n_ui_pairs.py` and Japanese UI translations in `content/i18n_ui_ja.py`. Use `{{ t("...") }}` inside Jinja2 templates.

---

## 3. Code Quality & Architecture (`anti-slop`)
- **No Obvious Comments**: Comment ONLY to explain *why* a non-obvious business rule, concurrency lock, or serverless invariant exists.
- **Defensive Engineering**:
  - Handle `storage.StorageError` gracefully without crashing routes.
  - Validate inputs via `services/validators.py` and enforce role checks via `services/roles.py` (`is_admin`, `can_manage_content`) on every mutating route.
- **Verification**: Run the automated test suite after changes:
  ```bash
  python -m unittest discover -s tests -v
  ```
