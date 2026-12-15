"""Pengujian menyeluruh fitur reset password OTP/SMTP, sinkronisasi cache Neon/PostgreSQL, dan animasi Flet 0.23.1."""
import json
import os
import re
import shutil
import smtplib
import tempfile
import unittest
from unittest.mock import patch

import flet as ft

import main
from components import code_editor, live
from services import audit, auth, chat, progress, quiz, sessions, settings, storage
from tests.test_akun_server import FakeConnection
from tests.test_ui_end_to_end import DummyEvent, FakePage, find_buttons, walk_controls


class TestResetDanAnimasi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["FLET_APP_STORAGE_DATA"] = self.tmp
        os.environ["UG_ADMIN_KEY"] = "kunci-uji-admin-123"
        storage.reset_backend()
        auth.init_data()
        auth.reset_lock()

    def tearDown(self):
        storage.reset_backend()
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("FLET_APP_STORAGE_DATA", None)
        os.environ.pop("UG_ADMIN_KEY", None)
        os.environ.pop("VERCEL", None)

    def test_T83_reset_password_lengkap_smtp_starttls_cache_dan_admin(self):
        admin_actor = {"username": "admin", "role": "admin"}
        mhs_actor = {"username": "50421888", "role": "mahasiswa"}
        ok_reg, _ = auth.register(
            "50421888",
            "Rahasia123",
            "Rahasia123",
            npm="50421888",
            full_name="Rina Kartika",
            require_identity=True,
            email="  Rina@Student.Gunadarma.AC.ID  ",
        )
        self.assertTrue(ok_reg)

        # 1. Validasi otorisasi set_email oleh non-admin & pengecualian admin pada reset OTP
        ok_unauth, _ = auth.set_email("50421888", "lain@student.gunadarma.ac.id", actor={"username": "orang_lain", "role": "mahasiswa"})
        self.assertFalse(ok_unauth)
        ok_self, _ = auth.set_email("50421888", "rina@student.gunadarma.ac.id", actor=mhs_actor)
        self.assertTrue(ok_self)

        users = storage.load_json(auth.USERS_FILE, [])
        users[0]["email"] = "admin@gunadarma.ac.id"
        storage.save_json(auth.USERS_FILE, users)
        ok_adm_otp, msg_adm_otp, _ = auth.request_password_otp("ADMIN@gunadarma.ac.id")
        self.assertFalse(ok_adm_otp)
        self.assertIn("admin", msg_adm_otp.lower())

        # 2. Validasi port SMTP & preservasi password saat disimpan kosong di settings
        self.assertFalse(settings.set_smtp_config(mhs_actor, "noreply@kampus.ac.id", "Secret123")[0])
        self.assertFalse(settings.set_smtp_config(admin_actor, "bukan-email", "Secret123")[0])
        self.assertFalse(settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "Secret123", smtp_port="99999")[0])
        self.assertFalse(settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "Secret123", smtp_port="abc")[0])
        self.assertTrue(
            settings.set_smtp_config(
                admin_actor,
                "noreply@kampus.ac.id",
                "abcd efgh ijkl mnop",
                smtp_host="smtp.gmail.com",
                smtp_port="587",
            )[0]
        )
        # Simpan ulang tanpa mengisi password -> password lama tetap terjaga
        self.assertTrue(settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "", smtp_host="smtp.office365.com", smtp_port=587)[0])
        cfg = settings.get_smtp_config()
        self.assertEqual(cfg["smtp_host"], "smtp.office365.com")
        self.assertEqual(cfg["smtp_port"], 587)
        self.assertEqual(cfg["smtp_password"], "abcdefghijklmnop")
        self.assertTrue(cfg["configured"])

        # 3. Uji STARTTLS (port 587) dengan ehlo -> starttls -> ehlo -> login -> send_message
        starttls_calls = []
        sent_otps = []

        class FakeSMTP:
            def __init__(self, host, port, timeout=10, context=None):
                self.host = host
                self.port = port
                self.context = context

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def ehlo(self):
                starttls_calls.append("ehlo")

            def has_extn(self, name):
                return name.lower() == "starttls"

            def starttls(self, context=None):
                starttls_calls.append("starttls")

            def login(self, user, pw):
                starttls_calls.append(("login", user))

            def noop(self):
                starttls_calls.append("noop")

            def send_message(self, msg):
                plain = msg.get_body(preferencelist=("plain",)).get_content()
                m = re.search(r"\b(\d{6})\b", plain)
                sent_otps.append(m.group(1) if m else "")

        with patch("services.auth.smtplib.SMTP", FakeSMTP):
            ok_test, msg_test = auth.test_smtp_connection(admin_actor)
            self.assertTrue(ok_test)
            self.assertIn("587", msg_test)

            # Lookup email case-insensitive & spasi depan-belakang
            ok_req, msg_req, info_req = auth.request_password_otp("  RINA@Student.Gunadarma.AC.ID  ", now=1_900_000_000.0)
            self.assertTrue(ok_req)
            self.assertTrue(info_req["sent"])
            self.assertEqual(info_req["delivery"], "smtp")
            self.assertEqual(len(sent_otps), 1)
            self.assertEqual(starttls_calls[:5], ["ehlo", "starttls", "ehlo", ("login", "noreply@kampus.ac.id"), "noop"])

        # 4. Uji diagnostik kegagalan SMTP (AuthError, TimeoutError, OSError) & bebas cooldown bila gagal kirim
        class FailAuthSMTP(FakeSMTP):
            def login(self, user, pw):
                raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

        class FailTimeoutSMTP(FakeSMTP):
            def ehlo(self):
                raise TimeoutError("timed out")

        with patch("services.auth.smtplib.SMTP", FailAuthSMTP):
            ok_ta, msg_ta = auth.test_smtp_connection(admin_actor)
            self.assertFalse(ok_ta)
            self.assertIn("Autentikasi SMTP ditolak", msg_ta)
            ok_oa, msg_oa, info_oa = auth.request_password_otp("rina@student.gunadarma.ac.id", now=1_900_000_100.0)
            self.assertTrue(ok_oa)
            self.assertFalse(info_oa["sent"])
            self.assertEqual(info_oa["delivery"], "smtp_auth_gagal")
            self.assertNotIn("abcdefghijklmnop", msg_oa)

        # Retry langsung tanpa menunggu 60 detik karena pengiriman sebelumnya gagal
        with patch("services.auth.smtplib.SMTP", FailTimeoutSMTP):
            ok_ot, msg_ot, info_ot = auth.request_password_otp("rina@student.gunadarma.ac.id", now=1_900_000_105.0)
            self.assertTrue(ok_ot)
            self.assertEqual(info_ot["delivery"], "smtp_timeout")

        # 5. Akun terkunci lewat Nama Lengkap -> reset OTP membuka lockout semua kunci & mencabut sesi
        for _ in range(auth.MAX_ATTEMPTS):
            auth.login("Rina Kartika", "SalahTerus9", expected_role="mahasiswa", npm="50421888", full_name="Rina Kartika")
        self.assertIn("terkunci", auth.login("Rina Kartika", "Rahasia123", expected_role="mahasiswa", npm="50421888", full_name="Rina Kartika")[1])
        old_tok = sessions.create({"username": "50421888", "role": "mahasiswa"})
        self.assertIsNotNone(sessions.restore(old_tok))

        with patch("services.auth.smtplib.SMTP", FakeSMTP):
            ok_req2, _, info_req2 = auth.request_password_otp("rina@student.gunadarma.ac.id", now=1_900_000_110.0)
            self.assertTrue(ok_req2 and info_req2["sent"])
        otp_ok = sent_otps[-1]
        ok_ver, _ = auth.verify_password_otp("RINA@student.gunadarma.ac.id", otp_ok, "BaruBanget123", "BaruBanget123", now=1_900_000_120.0)
        self.assertTrue(ok_ver)
        self.assertIsNone(sessions.restore(old_tok))
        self.assertTrue(auth.login("Rina Kartika", "BaruBanget123", expected_role="mahasiswa", npm="50421888", full_name="Rina Kartika")[0])

        # 6. Sinkronisasi Neon PostgreSQL + VERCEL=1: password_resets.json & settings.json tidak tertutup cache memori
        store = {}
        storage.set_backend(storage.PostgresBackend(lambda: FakeConnection(store)))
        os.environ["VERCEL"] = "1"
        auth.init_data()
        auth.register("siti_neon", "Rahasia123", "Rahasia123", email="siti@student.gunadarma.ac.id")
        settings.set_smtp_config(admin_actor, "mailer@kampus.ac.id", "AppPassNeon99", smtp_host="smtp.gmail.com", smtp_port=465)
        with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
            # Simulasikan instance lain mengubah password_resets.json langsung di DB
            ok_n1, _, _ = auth.request_password_otp("siti@student.gunadarma.ac.id", now=1_900_000_200.0)
            self.assertTrue(ok_n1)
            raw_resets = json.loads(store[auth.RESET_REQUESTS_FILE])
            self.assertEqual(len(raw_resets), 1)
            # Instance lain menandai OTP dipakai langsung di DB -> bacaan berikutnya harus langsung melihat perubahan
            raw_resets[0]["used"] = True
            store[auth.RESET_REQUESTS_FILE] = json.dumps(raw_resets)
            self.assertFalse(auth.verify_password_otp("siti@student.gunadarma.ac.id", sent_otps[-1], "PassBaru123", "PassBaru123", now=1_900_000_210.0)[0])
        os.environ.pop("VERCEL", None)

        # 7. UI Admin Panel: App Password tersimpan tidak dibocorkan ke field, tombol Tes SMTP bekerja, dan Dialog OTP Ubah Email bekerja
        storage.reset_backend()
        auth.init_data()
        auth.register("rina_ui", "Rahasia123", "Rahasia123", npm="50421999", full_name="Rina UI", require_identity=True, email="rina_ui@student.gunadarma.ac.id")
        settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "RahasiaSmtp77", smtp_host="smtp.gmail.com", smtp_port=465)

        orig_run_pending = main.run_pending
        main.run_pending = lambda p: None
        try:
            page = FakePage(width=1280)
            main.main(page)
            # Login admin ke panel pengguna
            find_buttons(page.appbar, "Masuk")[0].on_click(DummyEvent())
            tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            for tf in tfs:
                tf.value = "UGStack_Admin_Rahasia_Gunadarma_2026!" if getattr(tf, "password", False) else "admin"
            [b for b in find_buttons(page.controls[1], "Masuk") if isinstance(b, ft.ElevatedButton)][0].on_click(DummyEvent())
            find_buttons(page.controls[1], "Pengguna")[0].on_click(DummyEvent())

            admin_tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField)]
            pass_tfs = [tf for tf in admin_tfs if tf.label == "App Password SMTP"]
            self.assertTrue(pass_tfs)
            self.assertEqual(pass_tfs[0].value, "")  # password tersimpan tidak pernah dibocorkan ke UI

            with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
                tes_btns = find_buttons(page.controls[1], "Tes SMTP")
                self.assertTrue(tes_btns)
                tes_btns[0].on_click(DummyEvent(tes_btns[0]))
                admin_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(page.controls[1]) if isinstance(c, ft.Text))
                self.assertIn("Koneksi SMTP berhasil", admin_texts)

            # Logout -> buka Lupa password -> gagal kirim tampilkan diagnostik -> sukses pindah ke step 2 -> Ubah email pertahankan email
            find_buttons(page.appbar, "Keluar")[0].on_click(DummyEvent())
            find_buttons(page.appbar, "Masuk")[0].on_click(DummyEvent())
            find_buttons(page.controls[1], "Lupa password")[0].on_click(DummyEvent())
            self.assertIsInstance(page.dialog.content.content, ft.AnimatedSwitcher)

            with patch("services.auth.smtplib.SMTP_SSL", FailAuthSMTP):
                tf1 = [c for c in walk_controls(page.dialog) if isinstance(c, ft.TextField)]
                tf1[0].value = "rina_ui@student.gunadarma.ac.id"
                find_buttons(page.dialog, "Kirim Kode OTP")[0].on_click(DummyEvent())
                dlg_txt = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(page.dialog) if isinstance(c, ft.Text))
                self.assertIn("autentikasi SMTP", dlg_txt)

            with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
                find_buttons(page.dialog, "Kirim Kode OTP")[0].on_click(DummyEvent())
                tf2 = [c for c in walk_controls(page.dialog) if isinstance(c, ft.TextField)]
                self.assertEqual(len(tf2), 3)
                find_buttons(page.dialog, "Ubah email")[0].on_click(DummyEvent())
                tf_back = [c for c in walk_controls(page.dialog) if isinstance(c, ft.TextField)]
                self.assertEqual(len(tf_back), 1)
                self.assertEqual(tf_back[0].value, "rina_ui@student.gunadarma.ac.id")
        finally:
            main.run_pending = orig_run_pending

    def test_T84_animasi_i18n_datatable_dan_thread_safety(self):
        orig_run_pending = main.run_pending
        main.run_pending = lambda p: None
        try:
            page = FakePage(width=1280)
            main.main(page)
            # 1. Main content terbungkus AnimatedSwitcher dan aman ditelusuri walk_controls & translate_tree
            self.assertIsInstance(page.controls[1], ft.AnimatedSwitcher)
            course_cards = [
                c for c in walk_controls(page.controls[1])
                if isinstance(c, ft.Container) and callable(getattr(c, "on_hover", None))
            ]
            self.assertTrue(course_cards)
            course_cards[0].on_hover(DummyEvent(course_cards[0], data="true"))
            course_cards[0].on_hover(DummyEvent(course_cards[0], data="false"))

            # 2. Code editor memakai AnimatedSwitcher dan tab switching bekerja mulus
            ed = code_editor.create_editor_section(page=page)
            switchers = [c for c in walk_controls(ed) if isinstance(c, ft.AnimatedSwitcher)]
            self.assertTrue(switchers)
            py_btns = find_buttons(ed, "Python")
            self.assertTrue(py_btns)
            py_btns[0].on_click(DummyEvent(py_btns[0]))
            ed_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(ed) if isinstance(c, ft.Text))
            self.assertIn("ug_stack_welcome", ed_texts)

            # 3. Panel live menggunakan AnimatedSwitcher & mengisi data tanpa crash
            live._PANEL_MEM.clear()
            panel = live.source_panel(
                page,
                "Tes Panel",
                ft.icons.ARTICLE_OUTLINED,
                "DEV Community",
                "https://dev.to",
                lambda: ([{"title": "Judul Artikel", "url": "https://dev.to/a", "desc": "Ringkasan", "author": "A", "reactions": 2, "minutes": 3}], "live"),
                live.r_dev,
            )
            self.assertTrue([c for c in walk_controls(panel) if isinstance(c, ft.AnimatedSwitcher)])
            for fn in getattr(page, "_ug_pending", []):
                fn()
            panel_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(panel) if isinstance(c, ft.Text) or isinstance(c, ft.TextSpan))
            self.assertIn("Ringkasan", panel_texts)

            # 4. DataTable header di Panel Admin diterjemahkan ke EN & JA melalui _CHILD_LISTS/_CHILD_SINGLE
            find_buttons(page.appbar, "Masuk")[0].on_click(DummyEvent())
            tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            for tf in tfs:
                tf.value = "UGStack_Admin_Rahasia_Gunadarma_2026!" if getattr(tf, "password", False) else "admin"
            [b for b in find_buttons(page.controls[1], "Masuk") if isinstance(b, ft.ElevatedButton)][0].on_click(DummyEvent())
            find_buttons(page.controls[1], "Pengguna")[0].on_click(DummyEvent())

            lang_menu = next(c for c in walk_controls(page.appbar) if type(c).__name__ == "PopupMenuButton" and getattr(getattr(c, "content", None), "value", "").startswith("🌐"))
            next(i for i in lang_menu.items if i.text == "English").on_click(DummyEvent())
            tbl_en = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.DataTable)]
            self.assertTrue(tbl_en)
            en_cols = [c.label.value for c in tbl_en[0].columns]
            self.assertIn("Full Name", en_cols)

            lang_menu = next(c for c in walk_controls(page.appbar) if type(c).__name__ == "PopupMenuButton" and getattr(getattr(c, "content", None), "value", "").startswith("🌐"))
            next(i for i in lang_menu.items if i.text == "日本語").on_click(DummyEvent())
            tbl_ja = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.DataTable)]
            ja_cols = [c.label.value for c in tbl_ja[0].columns]
            self.assertIn("完全な名前", ja_cols)

            lang_menu = next(c for c in walk_controls(page.appbar) if type(c).__name__ == "PopupMenuButton" and getattr(getattr(c, "content", None), "value", "").startswith("🌐"))
            next(i for i in lang_menu.items if i.text == "Bahasa Indonesia").on_click(DummyEvent())

            # 5. Keluar dari halaman quiz membersihkan page.on_error, dan TryIt memakai AnimatedSwitcher
            find_buttons(page.appbar, "Latihan")[0].on_click(DummyEvent())
            find_buttons(page.controls[1], "Mulai quiz")[0].on_click(DummyEvent())
            self.assertIsNotNone(getattr(page, "on_error", None))
            find_buttons(page.controls[1], "Coba Sendiri")[0].on_click(DummyEvent())
            self.assertIsInstance(page.controls[0], ft.AnimatedSwitcher)
            self.assertIsNone(getattr(page, "on_error", None))
            find_buttons(page.appbar if page.appbar else page.controls[0], "Kembali")[0].on_click(DummyEvent())
            find_buttons(page.appbar, "Tutorial")[0].on_click(DummyEvent())
            self.assertIsNone(getattr(page, "on_error", None))

            # 6. Pemulihan sesi via verify_user_backup menyimpan token baru yang aktif
            auth.register("budi_sesi", "Rahasia123", "Rahasia123")
            backup_str = sessions.sign_user_backup({"username": "budi_sesi", "role": "mahasiswa"})
            page2 = FakePage(width=1280)
            page2.client_storage.set("ugstack_pref_user", backup_str)
            main.main(page2)
            new_tok = page2.client_storage.get("ugstack_pref_session")
            self.assertTrue(new_tok)
            self.assertEqual(sessions.restore(new_tok)["username"], "budi_sesi")

            # 6. StorageError ditangani ramah di chat, progress, quiz, audit, auth.set_user_npm
            class BrokenBackend:
                label = "rusak"
                def read(self, name): raise storage.StorageError("disk rusak")
                def write(self, name, text): raise storage.StorageError("disk rusak")
                def delete(self, name): raise storage.StorageError("disk rusak")
                def names(self): raise storage.StorageError("disk rusak")

            storage.set_backend(BrokenBackend())
            self.assertEqual(chat.list_messages("umum"), [])
            self.assertFalse(chat.send_message({"username": "u", "role": "mahasiswa"}, "umum", "halo")[0])
            self.assertEqual(progress.get_done("u"), [])
            self.assertEqual(quiz.get_results("u"), {})
            self.assertIsNone(quiz.verify_certificate("1234567890"))
            self.assertEqual(audit.list_logs(), ([], 1, 0))
            self.assertFalse(auth.set_user_npm("u", "50421001")[0])
        finally:
            storage.reset_backend()
            main.run_pending = orig_run_pending

    def test_T85_flet023_no_flutter_web_crash_patterns(self):
        import inspect
        from components.ui import create_footer, create_header
        from content.languages import BY_KEY
        from views import admin, auth_view, chat, dashboard, exercises, home, lesson, tryit

        def call_view(fn, overrides):
            sig = inspect.signature(fn)
            kw = {}
            for name, param in sig.parameters.items():
                if name in overrides:
                    kw[name] = overrides[name]
                elif param.default is inspect._empty:
                    kw[name] = lambda *a, **k: None
            return fn(**kw)

        def check_tree(roots, label):
            for ctrl in walk_controls(roots):
                if isinstance(ctrl, ft.Container):
                    self.assertFalse(
                        getattr(ctrl, "ink", False) and bool(getattr(ctrl, "animate", None)),
                        f"{label}: ft.Container menggabungkan ink=True dan animate (crash Flutter Web Flet 0.23.1)",
                    )
                    b = getattr(ctrl, "border", None)
                    br = getattr(ctrl, "border_radius", None)
                    if b is not None and br is not None:
                        sides = (
                            getattr(b, "left", None),
                            getattr(b, "top", None),
                            getattr(b, "right", None),
                            getattr(b, "bottom", None),
                        )
                        non_none = [s for s in sides if s is not None]
                        self.assertFalse(
                            0 < len(non_none) < 4,
                            f"{label}: ft.Container memakai border non-uniform bersama border_radius",
                        )
                if isinstance(ctrl, ft.Row):
                    if getattr(ctrl, "wrap", False):
                        for child in getattr(ctrl, "controls", None) or []:
                            self.assertFalse(
                                bool(getattr(child, "expand", None)),
                                f"{label}: ft.Row(wrap=True) berisi anak dengan expand",
                            )
                    if getattr(ctrl, "scroll", None):
                        for child in getattr(ctrl, "controls", None) or []:
                            self.assertFalse(
                                bool(getattr(child, "expand", None)),
                                f"{label}: ft.Row(scroll=...) berisi anak dengan expand",
                            )
                if isinstance(ctrl, ft.Column) and getattr(ctrl, "scroll", None):
                    for child in getattr(ctrl, "controls", None) or []:
                        self.assertFalse(
                            bool(getattr(child, "expand", None)),
                            f"{label}: ft.Column(scroll=...) berisi anak dengan expand",
                        )

        fp = FakePage(width=1280)
        mhs = {"username": "mhs1", "full_name": "Mahasiswa Satu", "npm": "50421001", "role": "mahasiswa", "email": "mhs@example.com"}
        dsn = {"username": "dosen1", "full_name": "Dosen Satu", "npm": "", "role": "dosen", "email": "dosen@example.com"}
        adm = {"username": "admin", "full_name": "Admin UG", "npm": "", "role": "admin", "email": "admin@example.com"}

        orig_run_pending = main.run_pending
        main.run_pending = lambda p: None
        try:
            check_tree(call_view(home.get_home_view, {"page": fp, "mobile": False}), "home_desktop")
            check_tree(call_view(home.get_home_view, {"page": fp, "mobile": True}), "home_mobile")
            check_tree(call_view(home.get_tutorials_view, {"page": fp, "mobile": False}), "tutorials")
            check_tree(call_view(lesson.get_references_view, {"page": fp, "lang": BY_KEY["python"], "mobile": False}), "references")
            check_tree(call_view(home.get_roadmap_view, {"page": fp, "mobile": False}), "roadmap")
            check_tree(call_view(home.get_search_view, {"page": fp, "query": "", "mobile": False}), "search_empty")
            check_tree(call_view(home.get_search_view, {"page": fp, "query": "python", "mobile": False}), "search_python")
            check_tree(call_view(home.get_info_view, {"page": fp, "key": "about", "mobile": False}), "info_about")
            check_tree(call_view(lesson.get_lesson_view, {"page": fp, "lang": BY_KEY["python"], "idx": 0, "user": mhs, "mobile": False}), "lesson_desktop")
            check_tree(call_view(lesson.get_lesson_view, {"page": fp, "lang": BY_KEY["python"], "idx": 0, "user": mhs, "mobile": True}), "lesson_mobile")
            check_tree(call_view(tryit.get_tryit_view, {"page": fp, "lang": "Python", "initial_code": "print(1)", "mobile": False}), "tryit_desktop")
            check_tree(call_view(exercises.get_exercises_view, {"page": fp, "user": mhs, "mobile": False}), "exercises")
            fp.overlay.clear()
            check_tree(call_view(exercises.get_quiz_view, {"page": fp, "lang": BY_KEY["python"], "user": mhs, "mobile": False, "level": "dasar"}), "quiz")
            check_tree(list(fp.overlay), "quiz_overlay")
            check_tree(call_view(exercises.get_certificates_view, {"page": fp, "user": mhs, "mobile": False}), "certificates")
            check_tree(call_view(chat.get_chat_view, {"page": fp, "user": mhs, "mobile": False}), "chat")
            check_tree(call_view(auth_view.get_auth_view, {"page": fp, "mobile": False}), "auth_desktop")
            check_tree(call_view(auth_view.get_auth_view, {"page": fp, "mobile": True}), "auth_mobile")
            check_tree(call_view(dashboard.get_dashboard_view, {"page": fp, "user": mhs, "mobile": False}), "dashboard_mhs")
            check_tree(call_view(dashboard.get_dashboard_view, {"page": fp, "user": dsn, "mobile": False}), "dashboard_dosen")
            check_tree(call_view(admin.get_admin_view, {"page": fp, "user": adm, "mobile": False}), "admin")
            ab, sn = create_header(fp, user=mhs, mobile=False)
            check_tree([ab, sn], "header")
            check_tree(create_footer(page=fp, mobile=False), "footer")
        finally:
            main.run_pending = orig_run_pending


if __name__ == "__main__":
    unittest.main(verbosity=2)
