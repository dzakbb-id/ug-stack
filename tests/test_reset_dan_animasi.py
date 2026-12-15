"""Pengujian menyeluruh fitur reset password OTP/SMTP, sinkronisasi cache Neon/PostgreSQL, dan endpoint HTMX + PWA."""
import json
import os
import re
import shutil
import smtplib
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from services import admin_code, auth, progress, quiz, sessions, settings, storage
from tests.test_akun_server import FakeConnection


class TestResetDanAnimasi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["FLET_APP_STORAGE_DATA"] = self.tmp
        os.environ["UG_ADMIN_KEY"] = "kunci-uji-admin-123"
        storage.reset_backend()
        main._INIT_MARKERS.clear()
        auth.init_data()
        auth.reset_lock()

    def tearDown(self):
        storage.reset_backend()
        main._INIT_MARKERS.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("FLET_APP_STORAGE_DATA", None)
        os.environ.pop("UG_ADMIN_KEY", None)
        os.environ.pop("VERCEL", None)

    def test_T83_reset_password_lengkap_smtp_starttls_cache_dan_htmx(self):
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
        self.assertTrue(settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "", smtp_host="smtp.office365.com", smtp_port=587)[0])
        cfg = settings.get_smtp_config()
        self.assertEqual(cfg["smtp_host"], "smtp.office365.com")
        self.assertEqual(cfg["smtp_port"], 587)
        self.assertEqual(cfg["smtp_password"], "abcdefghijklmnop")

        # 3. Pengujian SMTP STARTTLS (port 587) memanggil ehlo -> starttls -> ehlo -> login -> send_message
        smtp_events = []
        sent_otps = []

        class FakeSMTP:
            def __init__(self, host, port, timeout=15, context=None):
                smtp_events.append(("init", host, port))

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def ehlo(self):
                smtp_events.append("ehlo")

            def starttls(self, context=None):
                smtp_events.append("starttls")

            def login(self, user, password):
                smtp_events.append(("login", user, password))

            def send_message(self, msg):
                part = msg.get_body(preferencelist=("plain", "html")) if msg.is_multipart() else msg
                body = part.get_content() if part else str(msg)
                m = re.search(r"(\d{6})", body)
                self.assert_body_otp = m.group(1) if m else ""
                sent_otps.append(self.assert_body_otp)
                smtp_events.append(("send", msg["To"]))

        with patch("services.auth.smtplib.SMTP", FakeSMTP):
            ok_req, msg_req, extra = auth.request_password_otp("RINA@student.gunadarma.ac.id", now=1_850_000_000.0)
            self.assertTrue(ok_req, msg_req)
            self.assertEqual(extra["delivery"], "smtp")
            self.assertEqual(len(sent_otps), 1)
            self.assertEqual(len(sent_otps[0]), 6)
            self.assertEqual(smtp_events.count("ehlo"), 2)
            self.assertIn("starttls", smtp_events)

            # 4. Verifikasi OTP sukses membuka lockout, mencabut sesi, & memperbarui password
            tok = sessions.create(mhs_actor, now=1_850_000_010.0)
            for _ in range(3):
                auth.login("50421888", "SalahTerus1", now=1_850_000_020.0)
            ok_ver, msg_ver = auth.verify_password_otp(
                "rina@student.gunadarma.ac.id",
                sent_otps[0],
                "BaruLagi99",
                "BaruLagi99",
                now=1_850_000_050.0,
            )
            self.assertTrue(ok_ver, msg_ver)
            self.assertIsNone(sessions.restore(tok, now=1_850_000_055.0))
            self.assertTrue(auth.login("50421888", "BaruLagi99", now=1_850_000_060.0)[0])

        # 5. Gagal autentikasi SMTP tidak memulai cooldown kirim ulang & mengembalikan diagnostik
        class FailAuthSMTP(FakeSMTP):
            def login(self, user, password):
                raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

        settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "SecretSSL465", smtp_host="smtp.gmail.com", smtp_port=465)
        with patch("services.auth.smtplib.SMTP_SSL", FailAuthSMTP):
            ok_fail, msg_fail, extra_fail = auth.request_password_otp("rina@student.gunadarma.ac.id", now=1_850_000_200.0)
            self.assertFalse((extra_fail or {}).get("sent"))
            self.assertIn("autentikasi SMTP", msg_fail)

        with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
            ok_retry, _, _ = auth.request_password_otp("rina@student.gunadarma.ac.id", now=1_850_000_202.0)
            self.assertTrue(ok_retry)

        # 6. Sinkronisasi cache PostgreSQL Neon
        store = {}
        fake_pg = storage.PostgresBackend(lambda: FakeConnection(store))
        storage.set_backend(fake_pg)
        os.environ["VERCEL"] = "1"
        auth.init_data()
        auth.register("siti_neon", "Rahasia123", "Rahasia123", email="siti@student.gunadarma.ac.id")
        settings.set_smtp_config(admin_actor, "mailer@kampus.ac.id", "AppPassNeon99", smtp_host="smtp.gmail.com", smtp_port=465)
        with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
            ok_n1, _, _ = auth.request_password_otp("siti@student.gunadarma.ac.id", now=1_900_000_200.0)
            self.assertTrue(ok_n1)
            raw_resets = json.loads(store[auth.RESET_REQUESTS_FILE])
            self.assertEqual(len(raw_resets), 1)
            raw_resets[0]["used"] = True
            store[auth.RESET_REQUESTS_FILE] = json.dumps(raw_resets)
            self.assertFalse(auth.verify_password_otp("siti@student.gunadarma.ac.id", sent_otps[-1], "PassBaru123", "PassBaru123", now=1_900_000_210.0)[0])
        os.environ.pop("VERCEL", None)

        # 7. Pengujian endpoint FastAPI + HTMX untuk Admin SMTP & Reset Password 2 langkah
        storage.reset_backend()
        main._INIT_MARKERS.clear()
        auth.init_data()
        auth.register("rina_ui", "Rahasia123", "Rahasia123", npm="50421999", full_name="Rina UI", require_identity=True, email="rina_ui@student.gunadarma.ac.id")
        settings.set_smtp_config(admin_actor, "noreply@kampus.ac.id", "RahasiaSmtp77", smtp_host="smtp.gmail.com", smtp_port=465)

        client = TestClient(main.app)
        adm_code = admin_code.current_code("kunci-uji-admin-123")
        client.get(f"/ruang-admin?key={adm_code}")

        # Password SMTP tersimpan tidak dibocorkan ke atribut value di HTML
        users_tab = client.get("/admin/tab/pengguna", headers={"HX-Request": "true"})
        self.assertEqual(users_tab.status_code, 200)
        self.assertNotIn("RahasiaSmtp77", users_tab.text)

        # Tombol Tes SMTP via HTMX
        with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
            smtp_test = client.post("/admin/settings/smtp-test", headers={"HX-Request": "true"})
            self.assertEqual(smtp_test.status_code, 200)
            self.assertIn("Koneksi SMTP berhasil", smtp_test.text)

        client.post("/logout")

        # Alur Lupa Password 2 langkah via HTMX (/forgot-password/request -> /forgot-password/verify)
        fp_page = client.get("/forgot-password")
        self.assertEqual(fp_page.status_code, 200)
        self.assertIn("OTP 6 DIGIT", fp_page.text)

        with patch("services.auth.smtplib.SMTP_SSL", FailAuthSMTP):
            fail_step1 = client.post("/forgot-password/request", data={"email": "rina_ui@student.gunadarma.ac.id"}, headers={"HX-Request": "true"})
            self.assertEqual(fail_step1.status_code, 400)
            self.assertIn("autentikasi SMTP", fail_step1.text)

        with patch("services.auth.smtplib.SMTP_SSL", FakeSMTP):
            ok_step1 = client.post("/forgot-password/request", data={"email": "rina_ui@student.gunadarma.ac.id"}, headers={"HX-Request": "true"})
            self.assertEqual(ok_step1.status_code, 200)
            self.assertIn("Ubah email", ok_step1.text)
            self.assertIn("data-cooldown=", ok_step1.text)

            ok_step2 = client.post(
                "/forgot-password/verify",
                data={
                    "email": "rina_ui@student.gunadarma.ac.id",
                    "otp_code": sent_otps[-1],
                    "new_password": "PasswordBaru99",
                    "confirm_password": "PasswordBaru99",
                },
                headers={"HX-Request": "true"},
            )
            self.assertEqual(ok_step2.status_code, 200)
            self.assertIn("Masuk dengan Password Baru", ok_step2.text)

        # Login langsung dengan password baru bekerja
        login_res = client.post(
            "/login",
            data={"role": "mahasiswa", "full_name": "Rina UI", "npm": "50421999", "password": "PasswordBaru99"},
            follow_redirects=False,
        )
        self.assertEqual(login_res.status_code, 303)
        self.assertEqual(login_res.headers["location"], "/dashboard")

    def test_T84_css_animasi_reduced_motion_dan_anti_slop(self):
        client = TestClient(main.app)
        css = client.get("/static/css/app.css").text
        for token in (
            "--bg:",
            '[data-theme="dark"]',
            "cubic-bezier(0.22, 1, 0.36, 1)",
            "@view-transition",
            "data-reveal",
            "skeleton-sweep",
            "cursor-blink",
            "btn-spinner",
            "global-loader",
            "reading-progress-bar",
            "level-seg",
            "prefers-reduced-motion: reduce",
        ):
            self.assertIn(token, css)
        self.assertEqual(css.count("{"), css.count("}"))

        js = client.get("/static/js/app.js").text
        for token in (
            "serviceWorker",
            "initQuizWorkspace",
            "IntersectionObserver",
            "initScrollReveal",
            "initReadingProgress",
            "initGlobalLoader",
            "initExerciseLevelCards",
        ):
            self.assertIn(token, js)
        self.assertEqual(js.count("{"), js.count("}"))

        # Verifikasi skeleton, reading progress, dan spinner muncul di HTML halaman terkait
        home_html = client.get("/").text
        self.assertIn("data-reveal", home_html)
        self.assertIn("skeleton-line", home_html)
        lesson_html = client.get("/lesson/python/0").text
        self.assertIn('data-reading-progress="1"', lesson_html)
        tryit_html = client.get("/tryit").text
        self.assertIn("data-loading-btn", tryit_html)
        self.assertIn("btn-spinner", tryit_html)

        # Pastikan halaman auth tidak mempublikasikan tautan admin tersembunyi (/ruang-admin)
        login_html = client.get("/login").text
        self.assertNotIn("/ruang-admin", login_html)

        # StorageError ditangani ramah tanpa crash
        class BrokenBackend:
            label = "rusak"
            def read(self, name): raise storage.StorageError("disk rusak")
            def write(self, name, text): raise storage.StorageError("disk rusak")
            def delete(self, name): raise storage.StorageError("disk rusak")
            def names(self): raise storage.StorageError("disk rusak")

        storage.set_backend(BrokenBackend())
        self.assertEqual(progress.get_done("u"), [])
        self.assertEqual(quiz.get_results("u"), {})
        self.assertIsNone(quiz.verify_certificate("1234567890"))
        self.assertFalse(auth.set_user_npm("u", "50421001")[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
