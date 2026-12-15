"""Shared dependencies, session cookies, templates, and domain constants for FastAPI routes."""
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.parse
import zlib
from typing import Any

from fastapi import Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from content.languages import BY_KEY, LANGS
from services import auth, i18n, roles, sessions, storage

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(ROOT_DIR, "templates")
TEMPLATES = Jinja2Templates(directory=TEMPLATES_DIR)

COOKIE_SESSION = "ug_session"
COOKIE_BACKUP = "ug_user_backup"
COOKIE_LANG = "ug_lang"
COOKIE_THEME = "ug_theme"
COOKIE_FLASH = "ug_flash"

NAV_ITEMS = [
    ("Tutorial", "tutorials", "/tutorials"),
    ("Referensi", "references", "/references/python"),
    ("Latihan", "exercises", "/exercises"),
    ("Diskusi", "chat", "/chat"),
    ("Sertifikat", "certificates", "/certificates"),
    ("Alur Belajar", "roadmap", "/roadmap"),
]

LOGO_URLS = {
    "HTML": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/html5/html5-original.svg",
    "html": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/html5/html5-original.svg",
    "CSS": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/css3/css3-original.svg",
    "css": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/css3/css3-original.svg",
    "JavaScript": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg",
    "javascript": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg",
    "Python": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg",
    "python": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg",
    "SQL": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/sqldeveloper/sqldeveloper-original.svg",
    "sql": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/sqldeveloper/sqldeveloper-original.svg",
    "PHP": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/php/php-original.svg",
    "php": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/php/php-original.svg",
    "jQuery": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/jquery/jquery-original.svg",
    "jquery": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/jquery/jquery-original.svg",
    "Java": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg",
    "java": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg",
    "C": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/c/c-original.svg",
    "c": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/c/c-original.svg",
    "C++": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/cplusplus/cplusplus-original.svg",
    "cpp": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/cplusplus/cplusplus-original.svg",
    "C#": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/csharp/csharp-original.svg",
    "csharp": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/csharp/csharp-original.svg",
    "React": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg",
    "react": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg",
    "MySQL": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg",
    "mysql": "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg",
}

COURSES = [
    ("HTML", "Struktur dokumen dan elemen dasar halaman web", "html"),
    ("CSS", "Tata letak, tipografi, Flexbox, dan desain responsif", "css"),
    ("JavaScript", "Logika interaktif, manipulasi DOM, dan pemrograman asinkron", "javascript"),
    ("Python", "Pemrograman serbaguna untuk web, analisis data, dan otomasi", "python"),
    ("SQL", "Kueri terstruktur untuk pengelolaan dan relasi basis data", "sql"),
    ("Java", "Pemrograman berorientasi objek untuk sistem lintas platform", "java"),
    ("PHP", "Pemrosesan sisi server untuk aplikasi web dinamis", "php"),
    ("C", "Dasar pemrograman sistem, alokasi memori, dan pointer", "c"),
    ("C++", "Pemrograman sistem berkinerja tinggi dengan OOP dan STL", "cpp"),
    ("C#", "Pengembangan aplikasi modern di ekosistem .NET dan desktop", "csharp"),
    ("React", "Arsitektur antarmuka web deklaratif berbasis komponen", "react"),
    ("MySQL", "Perancangan tabel, kunci relasional, dan optimasi basis data", "mysql"),
    ("jQuery", "Pustaka JavaScript ringkas untuk selektor DOM dan event web", "jquery"),
]

SAMPLES_ID = {
    "HTML": "<!DOCTYPE html>\n<html>\n<head>\n  <title>Tutorial HTML</title>\n</head>\n<body>\n  <h1>Ini adalah Judul Utama</h1>\n  <p>Ini adalah paragraf pertama di UG-Stack.</p>\n</body>\n</html>",
    "CSS": "body {\n  background-color: lightblue;\n}\nh1 {\n  color: navy;\n  text-align: center;\n}",
    "JavaScript": "function sapaPengguna() {\n  console.log('Halo dari JavaScript UG-Stack!');\n}\nsapaPengguna();",
    "Python": "def ug_stack_welcome(user):\n    print(f'Selamat Datang {user} di UG-Stack!')\n\nug_stack_welcome('Mahasiswa Gunadarma')",
    "SQL": "SELECT nama, prodi, ipk FROM mahasiswa\nWHERE ipk >= 3.5\nORDER BY ipk DESC;",
    "PHP": "<?php\n$nama = \"Mahasiswa Gunadarma\";\necho \"Halo, \" . $nama . \"!\";\n?>",
    "Java": "public class Main {\n  public static void main(String[] args) {\n    System.out.println(\"Halo dari Java UG-Stack!\");\n  }\n}",
    "C": "#include <stdio.h>\n\nint main(void) {\n  printf(\"Halo dari C UG-Stack!\\n\");\n  return 0;\n}",
    "C++": "#include <iostream>\nusing namespace std;\n\nint main() {\n  cout << \"Halo dari C++ UG-Stack!\" << endl;\n  return 0;\n}",
    "C#": "using System;\n\nclass Program {\n  static void Main() {\n    Console.WriteLine(\"Halo dari C# UG-Stack!\");\n  }\n}",
    "React": "function App() {\n  return <h1>Halo dari React UG-Stack!</h1>;\n}\nexport default App;",
    "MySQL": "SELECT nama, prodi, ipk FROM mahasiswa\nWHERE ipk >= 3.5\nORDER BY ipk DESC;",
}

SAMPLES_EN = {
    "HTML": "<!DOCTYPE html>\n<html>\n<head>\n  <title>HTML Tutorial</title>\n</head>\n<body>\n  <h1>This is a Heading</h1>\n  <p>This is a paragraph.</p>\n</body>\n</html>",
    "CSS": "body {\n  background-color: lightblue;\n}\nh1 {\n  color: navy;\n  text-align: center;\n}",
    "JavaScript": "function myFunction() {\n  console.log('Hello from UG-Stack JavaScript!');\n}\nmyFunction();",
    "Python": "def ug_stack_welcome(user):\n    print(f'Welcome {user} to UG-Stack!')\n\nug_stack_welcome('Gunadarma Student')",
    "SQL": "SELECT CustomerName, City, Country FROM Customers\nWHERE Country='Indonesia'\nORDER BY CustomerName;",
    "PHP": "<?php\n$name = \"Gunadarma Student\";\necho \"Hello, \" . $name . \"!\";\n?>",
    "Java": "public class Main {\n  public static void main(String[] args) {\n    System.out.println(\"Hello from UG-Stack Java!\");\n  }\n}",
    "C": "#include <stdio.h>\n\nint main(void) {\n  printf(\"Hello from UG-Stack C!\\n\");\n  return 0;\n}",
    "C++": "#include <iostream>\nusing namespace std;\n\nint main() {\n  cout << \"Hello from UG-Stack C++!\" << endl;\n  return 0;\n}",
    "C#": "using System;\n\nclass Program {\n  static void Main() {\n    Console.WriteLine(\"Hello from UG-Stack C#!\");\n  }\n}",
    "React": "function App() {\n  return <h1>Hello from UG-Stack React!</h1>;\n}\nexport default App;",
    "MySQL": "SELECT CustomerName, City, Country FROM Customers\nWHERE Country='Indonesia'\nORDER BY CustomerName;",
}

HOME_TABS = ("HTML", "CSS", "JavaScript", "Python", "SQL")
SUGGESTIONS = ["flexbox", "list comprehension", "JOIN", "pointer", "useState", "async", "class", "array"]

LEVEL_META = [
    ("beginner", "Beginner"),
    ("intermediate", "Intermediate"),
    ("professional", "Professional"),
]

ALGO_OPTIONS = [
    ("binary_search", "Binary Search"),
    ("linear_search", "Linear Search"),
    ("insertion_sort", "Insertion Sort"),
    ("merge_sort", "Merge Sort"),
]


def _svg_avatar(bg: str, initials: str) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<rect width="64" height="64" rx="16" fill="{bg}"/>'
        f'<text x="32" y="40" text-anchor="middle" font-family="monospace" font-size="24" '
        f'font-weight="700" fill="#FFFFFF">{initials}</text></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


QUICK_AVATARS = [
    ("graphite", "Graphite", _svg_avatar("#18181B", "UG")),
    ("blue", "Cobalt", _svg_avatar("#2563EB", "CS")),
    ("emerald", "Emerald", _svg_avatar("#059669", "PY")),
    ("slate", "Slate", _svg_avatar("#475569", "JS")),
]


def tr(text: Any, lang: str = "id") -> Any:
    if not isinstance(text, str) or not text:
        return text
    if "\n" in text:
        parts = text.split("\n\n")
        return "\n\n".join(i18n.translate(p.strip(), lang) if p.strip() else "" for p in parts)
    return i18n.translate(text, lang)


def tr_lines(text: str, lang: str = "id") -> str:
    if not text:
        return text
    return "\n".join(i18n.translate(line, lang) for line in text.splitlines())


def logo_for(name_or_key: str) -> str:
    return LOGO_URLS.get(name_or_key) or LOGO_URLS.get(str(name_or_key or "").lower()) or LOGO_URLS["Python"]


def resolve_lang_name(lang_name: str) -> str:
    if not lang_name:
        return "Python"
    if lang_name in SAMPLES_ID:
        return lang_name
    low = str(lang_name).strip().lower()
    for k in SAMPLES_ID:
        if k.lower() == low:
            return k
    if low in BY_KEY and BY_KEY[low]["name"] in SAMPLES_ID:
        return BY_KEY[low]["name"]
    return "Python"


def samples_for(lang: str = "id") -> dict:
    return SAMPLES_EN if lang == "en" else SAMPLES_ID


def is_https(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


def set_session_cookies(response: Response, request: Request, user: dict, token: str) -> None:
    secure = is_https(request)
    max_age = 1800 if roles.is_admin(user) else 12 * 3600
    response.set_cookie(
        COOKIE_SESSION,
        token or "",
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
    backup = sessions.sign_user_backup(user)
    if backup:
        response.set_cookie(
            COOKIE_BACKUP,
            backup,
            max_age=14 * 86400,
            httponly=True,
            samesite="lax",
            secure=secure,
            path="/",
        )


def clear_session_cookies(response: Response) -> None:
    for name in (COOKIE_SESSION, COOKIE_BACKUP):
        response.delete_cookie(name, path="/")


def set_flash(response: Response, text: str, kind: str = "info") -> None:
    payload = json.dumps({"text": text, "kind": kind}, ensure_ascii=False)
    response.set_cookie(COOKIE_FLASH, urllib.parse.quote(payload), max_age=30, httponly=True, samesite="lax", path="/")


def pop_flash(request: Request) -> dict | None:
    raw = request.cookies.get(COOKIE_FLASH)
    if not raw:
        return None
    try:
        return json.loads(urllib.parse.unquote(raw))
    except Exception:
        return None


def resolve_user(request: Request) -> tuple[dict | None, str, bool]:
    """Return (user_dict, active_token, refreshed_from_backup)."""
    tok = request.cookies.get(COOKIE_SESSION) or ""
    if tok:
        u = sessions.restore(tok)
        if u:
            sessions.touch(tok)
            return u, tok, False
    backup = request.cookies.get(COOKIE_BACKUP) or ""
    if backup:
        u = sessions.verify_user_backup(backup)
        if u:
            new_tok = sessions.create(u) or ""
            return u, new_tok, True
    return None, "", False


def current_user(request: Request) -> dict | None:
    return getattr(request.state, "user", None)


def current_lang(request: Request) -> str:
    lang = getattr(request.state, "lang", i18n.DEFAULT_LANG)
    return lang if lang in i18n.LANGUAGES else i18n.DEFAULT_LANG


def current_theme(request: Request) -> str:
    theme = getattr(request.state, "theme", "light")
    return "dark" if theme == "dark" else "light"


def header_display_name(user: dict | None) -> str:
    if not user:
        return ""
    uname = str(user.get("username") or "").strip()
    npm = str(user.get("npm") or "").strip()
    fname = str(user.get("full_name") or "").strip()
    return uname if (uname and npm and uname.lower() != npm.lower()) else (fname or uname)


def sign_quiz_attempt(lang_key: str, level: str, questions: list[dict]) -> str:
    payload = {
        "lang": lang_key,
        "level": level,
        "questions": questions,
        "exp": int(time.time()) + 7200,
    }
    compressed = zlib.compress(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6)
    body = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
    secret = (os.getenv("FLET_SECRET_KEY") or os.getenv("UG_ADMIN_KEY") or "ugstack-session-secret-2026").encode("utf-8")
    sig = hmac.new(secret, body.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    return f"{body}.{sig}"


def verify_quiz_attempt(token: str, expected_lang: str) -> tuple[str, list[dict]] | None:
    if not token or "." not in token:
        return None
    body, sig = token.rsplit(".", 1)
    secret = (os.getenv("FLET_SECRET_KEY") or os.getenv("UG_ADMIN_KEY") or "ugstack-session-secret-2026").encode("utf-8")
    want = hmac.new(secret, body.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(sig, want):
        return None
    try:
        padded = body + "=" * (-len(body) % 4)
        data = json.loads(zlib.decompress(base64.urlsafe_b64decode(padded)).decode("utf-8"))
        if data.get("lang") != expected_lang or int(data.get("exp", 0)) < int(time.time()):
            return None
        qs = data.get("questions") or []
        if not isinstance(qs, list) or not qs:
            return None
        return str(data.get("level") or "beginner"), qs
    except Exception:
        return None


def redirect_with_flash(url: str, text: str, kind: str = "info", status_code: int = 303) -> RedirectResponse:
    resp = RedirectResponse(url=url, status_code=status_code)
    set_flash(resp, text, kind=kind)
    return resp


def render(
    request: Request,
    template_name: str,
    context: dict | None = None,
    status_code: int = 200,
    toast: str | None = None,
    toast_kind: str = "info",
    hx_trigger: str | None = None,
) -> HTMLResponse:
    lang = current_lang(request)
    user = current_user(request)
    avatar = ""
    if user:
        try:
            avatar = auth.get_avatar(user["username"])
        except storage.StorageError:
            avatar = ""
    flash = getattr(request.state, "flash", None)
    if toast:
        flash = {"text": toast, "kind": toast_kind}
    ctx = {
        "request": request,
        "t": lambda text: tr(text, lang),
        "tl": lambda text: tr_lines(text, lang),
        "lang": lang,
        "theme": current_theme(request),
        "user": user,
        "user_label": header_display_name(user),
        "avatar_url": avatar,
        "is_admin": roles.is_admin(user),
        "can_manage": roles.can_manage_content(user),
        "langs": LANGS,
        "by_key": BY_KEY,
        "logo_for": logo_for,
        "nav_items": NAV_ITEMS,
        "active_nav": "",
        "active_lang": "",
        "is_htmx": request.headers.get("HX-Request") == "true",
        "flash": flash,
        "quick_avatars": QUICK_AVATARS,
        "title": "UG-Stack - Belajar Coding",
    }
    if context:
        ctx.update(context)
    resp = TEMPLATES.TemplateResponse(request, template_name, ctx, status_code=status_code)
    if getattr(request.state, "flash", None):
        resp.delete_cookie(COOKIE_FLASH, path="/")
    if hx_trigger:
        resp.headers["HX-Trigger"] = hx_trigger
    return resp
