"""Pengujian terjemahan Indonesia/Inggris/Jepang (kamus, pola, pohon kontrol) dan login peran."""
import ast
import glob
import os
import re
import shutil
import tempfile
import unittest

from components.i18n_ui import translate_tree
from content import i18n_content_en as C, i18n_content_ja as J
from content.i18n_ui_ja import UI_JA_PAIRS, UI_JA_PATTERNS
from content.i18n_ui_pairs import UI_PAIRS, UI_PATTERNS
from content.languages import ABOUT, INFO, LANGS, RESOURCES, ROADMAP
from content.lessons import LESSONS
from content.quizzes import CONCEPT_QUIZZES, QUIZZES
from content.reference import REFERENCE
from services import auth, i18n, storage
from services.modules import SEED_MODULES
from services.i18n import translate


class TestTerjemahan(unittest.TestCase):
    def test_T53_terjemahan_dua_arah_dan_pola(self):
        self.assertEqual(translate("Pengenalan HTML", "en"), "Introduction to HTML")
        self.assertEqual(translate("Learn to Code", "id"), "Belajar Coding")
        self.assertEqual(translate("Pelajaran 2 dari 4", "en"), "Lesson 2 of 4")
        self.assertEqual(translate("Lesson 2 of 4", "id"), "Pelajaran 2 dari 4")
        self.assertEqual(translate("Halo, 12345678 👋", "en"), "Hello, 12345678 👋")
        self.assertEqual(translate("Paket: Pro Plus  •  Kursus: belum ada", "en"), "Plan: Pro Plus  •  Courses: none yet")
        self.assertEqual(translate("Python Tutorial", "id"), "Tutorial Python")
        self.assertEqual(translate("Beranda", "ja"), "ホーム")
        self.assertEqual(translate("Home", "ja"), "ホーム")
        self.assertEqual(translate("Pelajaran 2 dari 4", "ja"), "第2回（全4回）のレッスン")
        self.assertEqual(translate("Lesson 2 of 4", "ja"), "第2回（全4回）のレッスン")
        self.assertEqual(translate("第2回（全4回）のレッスン", "id"), "Pelajaran 2 dari 4")
        self.assertEqual(translate("第2回（全4回）のレッスン", "en"), "Lesson 2 of 4")
        self.assertEqual(translate("🌐 ID", "ja"), "🌐 JA")
        self.assertEqual(translate("ホーム", "id"), "Beranda")
        self.assertEqual(translate("ホーム", "en"), "Home")
        self.assertEqual(translate("Teks yang tidak dikenal", "en"), "Teks yang tidak dikenal")       # tidak error
        self.assertEqual(translate("Unmapped text", "ja"), "Unmapped text")
        self.assertEqual(translate("", "en"), "")
        self.assertIsNone(translate(None, "en"))
        self.assertEqual(translate("Beranda", "xx"), "Beranda")                                        # bahasa tak dikenal
        self.assertEqual(i18n.other_language("id"), "en")
        self.assertEqual(i18n.next_language("id"), "en")
        self.assertEqual(i18n.next_language("en"), "ja")
        self.assertEqual(i18n.next_language("ja"), "id")

    def test_T54_seluruh_materi_punya_terjemahan_dan_bisa_dikembalikan(self):
        for k, lessons in LESSONS.items():
            self.assertEqual(len(lessons), len(J.LESSONS_JA[k]), k)
            for les, (t_en, b_en), (t_ja, b_ja) in zip(lessons, C.LESSONS_EN[k], J.LESSONS_JA[k]):
                self.assertEqual(translate(les["title"], "en"), t_en)
                self.assertEqual(translate(t_en, "id"), les["title"])
                self.assertEqual(translate(les["title"], "ja"), t_ja)
                self.assertEqual(translate(t_ja, "id"), les["title"])
                self.assertEqual(len(les["body"].split("\n\n")), len(b_ja.split("\n\n")))
                for pa, pb in zip(les["body"].split("\n\n"), b_en.split("\n\n")):
                    self.assertEqual(translate(pa.strip(), "en"), pb.strip())
                for pa, pc in zip(les["body"].split("\n\n"), b_ja.split("\n\n")):
                    self.assertEqual(translate(pa.strip(), "ja"), pc.strip())
        for data, en_data, ja_data in (
                (QUIZZES, C.QUIZ_EN, J.QUIZ_JA),
                (CONCEPT_QUIZZES, C.CONCEPT_QUIZ_EN, J.CONCEPT_QUIZ_JA)):
            for k, qs in data.items():
                self.assertEqual(len(qs), len(ja_data[k]), k)
                for q, (q_en, opts_en, ex_en), (q_ja, opts_ja, ex_ja) in zip(
                        qs, en_data[k], ja_data[k]):
                    self.assertEqual(len(q["options"]), len(opts_ja))
                    self.assertEqual(translate(q["q"], "en"), q_en)
                    self.assertEqual(translate(q["q"], "ja"), q_ja)
                    self.assertEqual(translate(q["explain"], "en"), ex_en)
                    self.assertEqual(translate(q["explain"], "ja"), ex_ja)
                    if opts_en is None:
                        for option, option_ja in zip(q["options"], opts_ja):
                            self.assertEqual(translate(option, "ja"), option_ja)
                    else:
                        for option, option_en, option_ja in zip(q["options"], opts_en, opts_ja):
                            self.assertEqual(translate(option, "en"), option_en)
                            self.assertEqual(translate(option, "ja"), option_ja)
        for k, items in REFERENCE.items():
            self.assertEqual(len(items), len(J.REF_JA[k]), k)
            for (_, desc), d_en, d_ja in zip(items, C.REF_EN[k], J.REF_JA[k]):
                self.assertEqual(translate(desc, "en"), d_en)
                self.assertEqual(translate(desc, "ja"), d_ja)
        for lang in LANGS:
            key = lang["key"]
            self.assertEqual(translate(lang["tagline"], "ja"), J.TAGLINE_JA[key])
        for module, _, (title_ja, desc_ja) in zip(SEED_MODULES, C.SEED_EN, J.SEED_JA):
            self.assertEqual(translate(module["judul"], "ja"), title_ja)
            self.assertEqual(translate(module["deskripsi"], "ja"), desc_ja)
        for roadmap, (title_en, desc_en, notes_en), (title_ja, desc_ja, notes_ja) in zip(
                ROADMAP, C.ROADMAP_EN, J.ROADMAP_JA):
            self.assertEqual(translate(roadmap["title"], "ja"), title_ja)
            self.assertEqual(translate(roadmap["desc"], "ja"), desc_ja)
            for (_, note), note_ja in zip(roadmap["steps"], notes_ja):
                self.assertEqual(translate(note, "ja"), note_ja)
        for key, info in INFO.items():
            title, sections = info["title"], info["sections"]
            title_ja, sections_ja = J.INFO_JA[key]
            self.assertEqual(translate(title, "ja"), title_ja)
            for (heading, body), (heading_ja, body_ja) in zip(sections, sections_ja):
                self.assertEqual(translate(heading, "ja"), heading_ja)
                self.assertEqual(translate(body, "ja"), body_ja)
        for key, (id_text, en_text) in ABOUT.items():
            self.assertEqual(translate(id_text, "ja"), J.ABOUT_JA[key])
            self.assertEqual(translate(en_text, "ja"), J.ABOUT_JA[key])
        for key, rows in RESOURCES.items():
            for (_, _, id_text, en_text), ja_text in zip(rows, J.RESOURCES_JA[key]):
                self.assertEqual(translate(id_text, "ja"), ja_text)
                self.assertEqual(translate(en_text, "ja"), ja_text)

    def test_T54a_semua_pasangan_dan_pola_ui_memiliki_terjemahan_jepang(self):
        mapped_pairs = {(id_text, en_text) for id_text, en_text, _ in UI_JA_PAIRS}
        mapped_patterns = {(id_text, en_text) for id_text, en_text, _ in UI_JA_PATTERNS}
        self.assertEqual(set(UI_PAIRS) - mapped_pairs, set())
        self.assertEqual(set(UI_PATTERNS) - mapped_patterns, set())
        for language_name in (
                "HTML", "CSS", "JavaScript", "Python", "SQL", "Java", "PHP", "C", "C++", "C#", "React", "MySQL",
                "🐍 Python", "⚛️ React", "☕ Java", "🟨 JS", "🌐 HTML", "🐬 MySQL"):
            self.assertEqual(translate(language_name, "ja"), language_name)
        self.assertEqual(translate("UG-Stack", "ja"), "UG-Stack")

    def test_T55_pohon_kontrol_diterjemahkan_tanpa_menyentuh_data(self):
        class Control:
            def __init__(self, **kw):
                self.tooltip = None
                self.__dict__.update(kw)
        class Text(Control): pass
        class ElevatedButton(Control): pass
        class TextField(Control): pass
        class Dropdown(Control): pass
        class Option(Control): pass
        class Column(Control): pass
        class Container(Control): pass
        dd = Dropdown(label="Bahasa", options=[Option(key="Semua", text="Semua"), Option(key="Python", text="Python")], value="Semua")
        tf = TextField(label="Password", hint_text="Cari modul...", value="Cari modul...")       # value = isi pengguna
        tree = Column(controls=[Text(value="Latihan dan Quiz"), Container(content=ElevatedButton(text="Simpan", tooltip="Tutup")),
                                tf, dd, Text(value="print('Pengenalan HTML')")])
        translate_tree(tree, "en")
        c = tree.controls
        self.assertEqual(c[0].value, "Exercises and Quizzes")
        self.assertEqual((c[1].content.text, c[1].content.tooltip), ("Save", "Close"))
        self.assertEqual((tf.label, tf.hint_text), ("Password", "Search modules..."))
        self.assertEqual(tf.value, "Cari modul...")                                              # isi pengguna tidak diubah
        self.assertEqual([o.text for o in dd.options], ["All", "Python"])
        self.assertEqual([o.key for o in dd.options], ["Semua", "Python"])                       # kunci data tetap
        self.assertEqual(dd.value, "Semua")
        self.assertEqual(c[4].value, "print('Pengenalan HTML')")                                 # kode tidak ikut berubah
        translate_tree(tree, "ja")
        self.assertEqual(c[0].value, "練習問題とクイズ")
        self.assertEqual(c[1].content.text, "保存")
        self.assertEqual(tf.label, "パスワード")
        translate_tree(tree, "id")                                                               # kembali ke Indonesia
        self.assertEqual(c[0].value, "Latihan dan Quiz")
        self.assertEqual(c[1].content.text, "Simpan")
        translate_tree(None, "en")                                                               # aman untuk None

    def test_T56_teks_antarmuka_di_kode_terjemahannya_lengkap(self):
        """Semua teks tampilan di kode harus punya terjemahan, kecuali nama merek/teknis pada daftar di bawah."""
        allowed = {"Admin123", "Android", "App Store", "Bahasa Indonesia", "Basic", "C#", "C++", "Cheat sheet",
                   "DEV Community", "Dashboard", "English",
                   "FLET_APP_STORAGE_DATA", "GANTI_PASSWORD", "Ganti ke Bahasa Indonesia", "GitHub", "Google Play",
                   "HAPUS_PENGGUNA", "Instagram", "Java", "JavaScript", "LOGIN_PERAN_SALAH", "Level", "Lifetime", "LinkedIn",
                   "Login", "Logout", "MDN Web Docs", "MySQL", "Password", "Pro Plus", "Python", "RESET_PASSWORD", "React",
                   "Reset", "Reset password", "Roadmap", "Stack Overflow", "Switch to English", "UG-Stack",
                   "UG-Stack - Learn to Code", "UG-Stack Home", "UG-Stack Learning Platform", "UG-Stack Spaces",
                   "UG_ADMIN_PASSWORD", "UG_ADMIN_MASTER_PASSWORD", "UGStack_Admin_Rahasia_Gunadarma_2026!", "Upgrade", "Username",
                   "Wikipedia", "iOS", "jQuery", "lIO", "list comprehension", "useState", "❮ Dashboard", "💾 Data (CSV/Backup)",
                   "JAN", "MAR", "JUL", "SEP", "NOV", "Jan", "Mar", "Jul", "Sep", "Nov", "UBAH_FOTO", "UBAH_USERNAME", "data:image/{};base64,{}",
                   "avatar__{}.{}", "ugstack-upload-secret-2026",
                   "FLET_SECRET_KEY", "FLET_UPLOAD_DIR", "_FletUpload__upload_dir",
                   "_ug_avatar_on_result", "_ug_avatar_on_upload", "_ug_quiz_token", "CS-24/7",
                   "🐍 Python", "⚛️ React", "☕ Java", "🟨 JS", "🌐 HTML", "🐬 MySQL",
                   "📋 Cheat sheet", "Mode: {}", "memilih {}, akun {}", "pendaftaran mandiri {}", "percobaan ke-{}",
                   "{} dibuat, {} dilewati", "{} ditambah, {} dilewati", "ADMIN_KODE_GAGAL", "🛡️ Admin",
                   "reset non-admin ({})",
                   "LOGIN_ADMIN_DITOLAK", "LOGIN_ADMIN_GAGAL", "LOGIN_ADMIN_KODE", "admin mencoba login dengan password",
                   "akun admin '{}' tidak ditemukan", "insertion sort", "merge sort",
                   "[UG-Stack] Kunci admin dibuat di berkas admin_key.txt (jangan diunggah). Salin isinya ke tools/admin_generator.html untuk mendapatkan kode login admin.",
                   "{} {} - Cheat Sheet", "print\\((.*?)\\)",
                   "Content-Type", "From", "To", "Subject", "Reply-To",
                   "UG_EMAIL_WEBHOOK_URL", "UG_SMTP_PASSWORD", "RESOLVE_LUPA_PASSWORD", "mailto:{}?{}",
                   '"success"', "Accept", "GMAIL_APP_PASSWORD", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) UGStack/8.0",
                   "Origin", "Referer", "UG_ENABLE_FORMSUBMIT", "User-Agent", "Professional",
                   "LOGIN_RESET_KEDALUWARSA", "RESET_PASSWORD_SELESAI", "RESET_PASSWORD_EMAIL",
                   "UBAH_EMAIL", "TOMBOL_SETUJU_RESET_5_MENIT",
                   "RENDER_EXTERNAL_URL", "{}/api/reset-approve?{}", "{}/api/reset-password?{}"}
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        files = glob.glob(os.path.join(root, "views", "*.py")) + glob.glob(os.path.join(root, "components", "*.py")) + \
                [os.path.join(root, "main.py")] + glob.glob(os.path.join(root, "services", "*.py"))
        skip = {"web_sources.py", "storage.py", "algorithms.py", "simulator.py", "i18n.py", "i18n_ui.py"}

        def looks_ui(s):
            if len(s) < 2 or not re.search(r"[A-Za-z]", s) or "\n" in s or len(s) > 230:
                return False
            if re.fullmatch(r"[a-z0-9_\-./:#@%,\[\]()=<>{}|\\*+&]+", s) or s.startswith(("ft.", "http", "#", "/", "%", "<", "^")):
                return False
            return not (re.fullmatch(r"[A-Z0-9_]+", s) and len(s) < 14)
        missing, missing_ja = set(), set()
        for f in files:
            if os.path.basename(f) in skip:
                continue
            with open(f, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            inside, doc = set(), set()
            for n in ast.walk(tree):
                if isinstance(n, ast.JoinedStr):
                    for v in n.values:
                        if isinstance(v, ast.Constant):
                            inside.add(id(v))
                    t = "".join("{}" if not isinstance(v, ast.Constant) else v.value for v in n.values)
                    if looks_ui(t) and re.search(r"[A-Za-z]{3,}", t.replace("{}", "")) and \
                            translate(t, "en") == t and translate(t, "id") == t:
                        missing.add(t)
                    if looks_ui(t) and translate(t, "ja") == t:
                        missing_ja.add(t)
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) \
                        and isinstance(getattr(n.body[0], "value", None), ast.Constant):
                    doc.add(id(n.body[0].value))
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in inside and id(n) not in doc \
                        and looks_ui(n.value):
                    if translate(n.value, "en") == n.value and translate(n.value, "id") == n.value:
                        missing.add(n.value)
                    if translate(n.value, "ja") == n.value:
                        missing_ja.add(n.value)
        missing -= allowed
        missing_ja -= allowed
        self.assertEqual(sorted(missing), [], "Teks antarmuka tanpa terjemahan: tambahkan ke content/i18n_ui_pairs.py")
        self.assertEqual(sorted(missing_ja), [], "Teks antarmuka belum diterjemahkan ke Jepang")


class TestLoginPeran(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["FLET_APP_STORAGE_DATA"] = self.tmp
        os.environ["UG_ADMIN_KEY"] = "kunci-uji-admin-123"
        storage.reset_backend()
        auth.init_data()
        auth.reset_lock()
        self.admin = {"username": "admin", "role": "admin"}

    def tearDown(self):
        storage.reset_backend()
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("FLET_APP_STORAGE_DATA", None)
        os.environ.pop("UG_ADMIN_KEY", None)

    def test_T57_login_sesuai_peran_yang_dipilih(self):
        self.assertTrue(auth.register("12345678", "Rahasia123", "Rahasia123")[0])                  # NPM sebagai username
        ok, pw, = auth.create_user(self.admin, "dosen_01", "dosen", "Dosen12345")[0], "Dosen12345"
        self.assertTrue(ok)
        self.assertTrue(auth.login("12345678", "Rahasia123", expected_role="mahasiswa")[0])          # NPM + peran benar
        ok, msg, user = auth.login("12345678", "Rahasia123", expected_role="dosen")                  # mahasiswa memilih "dosen"
        self.assertFalse(ok)
        self.assertIn("terdaftar sebagai mahasiswa", msg)
        self.assertIsNone(user)
        self.assertTrue(auth.login("dosen_01", pw, expected_role="dosen")[0])
        self.assertFalse(auth.login("dosen_01", pw, expected_role="mahasiswa")[0])                   # dosen memilih "mahasiswa"
        self.assertFalse(auth.login("dosen_01", pw, expected_role="admin")[0])
        self.assertFalse(auth.login("admin", "Admin123", expected_role="admin")[0])          # admin tidak bisa lewat password
        self.assertFalse(auth.login("admin", "Admin123", expected_role="dosen")[0])
        self.assertTrue(auth.login("dosen_01", pw)[0])                                               # tanpa pilihan peran tetap bisa

    def test_T58_salah_peran_tidak_dihitung_sebagai_percobaan_gagal_tetapi_password_salah_tetap(self):
        auth.register("12345678", "Rahasia123", "Rahasia123")
        for _ in range(5):
            auth.login("12345678", "Rahasia123", expected_role="dosen")                              # password benar, peran salah
        self.assertTrue(auth.login("12345678", "Rahasia123", expected_role="mahasiswa")[0])          # tidak terkunci
        for _ in range(3):
            auth.login("12345678", "salah12345", expected_role="mahasiswa")
        self.assertIn("terkunci", auth.login("12345678", "Rahasia123", expected_role="mahasiswa")[1])

    def test_T59_dosen_tidak_bisa_mendaftar_sendiri_tetapi_mahasiswa_bisa(self):
        # registrasi mandiri selalu membuat peran mahasiswa (tidak ada parameter peran)
        self.assertTrue(auth.register("budi_01", "Rahasia123", "Rahasia123")[0])
        users = {u["username"]: u["role"] for u in auth.list_users(self.admin)}
        self.assertEqual(users["budi_01"], "mahasiswa")


if __name__ == "__main__":
    unittest.main(verbosity=2)
