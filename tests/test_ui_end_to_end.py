"""Pengujian end-to-end seluruh halaman, HTMX partial, autentikasi cookie, quiz, dasbor, panel admin, dan i18n via FastAPI TestClient."""
import html
import json
import os
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from content.languages import LANGS
from routes.deps import verify_quiz_attempt
from services import admin_code, auth, modules as module_service, quiz, quiz_admin, simulator, storage

ADMIN_CODE_KEY = "kunci-uji-e2e-ugstack-2026"


class TestEndToEndWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["FLET_APP_STORAGE_DATA"] = self.tmp
        os.environ["UG_ADMIN_KEY"] = ADMIN_CODE_KEY
        storage.reset_backend()
        main._INIT_MARKERS.clear()
        auth.init_data()
        auth.reset_lock()
        self.client = TestClient(main.app)

    def tearDown(self):
        storage.reset_backend()
        main._INIT_MARKERS.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("FLET_APP_STORAGE_DATA", None)
        os.environ.pop("UG_ADMIN_KEY", None)

    def test_T76_halaman_publik_htmx_pwa_dan_aset_statis(self):
        for path in (
            "/",
            "/tutorials",
            "/lesson/python/0",
            "/references/python",
            "/exercises",
            "/roadmap",
            "/search?q=python",
            "/info/tentang",
            "/tryit",
            "/chat",
            "/certificates",
            "/static/css/app.css",
            "/static/js/app.js",
            "/static/js/htmx.min.js",
            "/manifest.json",
            "/sw.js",
        ):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"Gagal buka {path}")

        home_html = self.client.get("/").text
        self.assertIn("Katalog Bahasa &amp; Materi", home_html)
        self.assertIn("jQuery", home_html)
        self.assertIn('hx-get="/partials/community"', home_html)

        # Partial preview kode HTMX
        pv = self.client.get("/partials/code-preview?tab=Python")
        self.assertEqual(pv.status_code, 200)
        self.assertIn("ug_stack_welcome", pv.text)

        # Partial filter referensi real-time HTMX
        rf = self.client.get("/partials/ref-filter/python?q=def")
        self.assertEqual(rf.status_code, 200)
        self.assertIn("def", rf.text.lower())

        # Partial simulator kode & algoritma
        tr_out = self.client.post("/tryit/run", data={"lang": "Python", "code": "print('halo_web')"})
        self.assertEqual(tr_out.status_code, 200)
        self.assertIn("halo_web", tr_out.text)

        algo_out = self.client.post("/tryit/algo", data={"algo": "binary_search", "nums": "1, 4, 7, 9, 12", "target": "9"})
        self.assertEqual(algo_out.status_code, 200)
        self.assertIn("DITEMUKAN", algo_out.text)

        # PWA Manifest valid JSON & has 192/512 icons
        manifest = json.loads(self.client.get("/manifest.json").text)
        self.assertEqual(manifest["display"], "standalone")
        self.assertGreaterEqual(len(manifest["icons"]), 2)

        # Web partials dengan mock offline aman tidak crash
        with patch("services.web_sources.wikipedia_summary", return_value=({"title": "Python", "extract": "Bahasa pemrograman", "url": "https://example.org"}, "mock")), \
             patch("services.web_sources.mdn_search", return_value=([], "offline")), \
             patch("services.web_sources.stackoverflow_top", return_value=([], "offline")), \
             patch("services.web_sources.devto_articles", return_value=([], "offline")), \
             patch("services.web_sources.github_repos", return_value=([], "offline")):
            comm = self.client.get("/partials/community")
            self.assertEqual(comm.status_code, 200)
            lw = self.client.get("/partials/lesson-web/python")
            self.assertEqual(lw.status_code, 200)
            rw = self.client.get("/partials/ref-web/python")
            self.assertEqual(rw.status_code, 200)

    def test_T77_alur_mahasiswa_cookie_dasbor_profil_dan_chat(self):
        # Daftar mahasiswa via /register
        reg = self.client.post(
            "/register",
            data={
                "full_name": "Budi Santoso",
                "npm": "50421001",
                "email": "budi@student.gunadarma.ac.id",
                "password": "Password123",
                "confirm": "Password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(reg.status_code, 200)

        # Login mahasiswa membutuhkan nama lengkap + NPM + password
        login_bad = self.client.post(
            "/login",
            data={"role": "mahasiswa", "full_name": "Budi Santoso", "npm": "50421001", "password": "Salah123"},
        )
        self.assertEqual(login_bad.status_code, 400)

        login_ok = self.client.post(
            "/login",
            data={"role": "mahasiswa", "full_name": "Budi Santoso", "npm": "50421001", "password": "Password123"},
            follow_redirects=False,
        )
        self.assertEqual(login_ok.status_code, 303)
        self.assertEqual(login_ok.headers["location"], "/dashboard")
        self.assertIn("ug_session", self.client.cookies)

        # Akses dasbor, toggle modul selesai, ubah profil
        dash = self.client.get("/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn("Budi Santoso", dash.text)
        mods = module_service.list_modules()
        tog = self.client.post(
            f"/dashboard/modules/{mods[0]['id']}/toggle",
            headers={"HX-Request": "true"},
        )
        self.assertEqual(tog.status_code, 200)
        self.assertIn("Selesai", tog.text)

        # Mahasiswa dilarang mengakses /admin atau menambah modul
        adm_deny = self.client.get("/admin", follow_redirects=False)
        self.assertEqual(adm_deny.status_code, 303)
        self.assertEqual(adm_deny.headers["location"], "/dashboard")
        add_deny = self.client.post(
            "/dashboard/modules/add",
            data={"judul": "Ilegal", "bahasa": "Python", "level": "Beginner", "durasi": "30", "deskripsi": "x"},
            headers={"HX-Request": "true"},
        )
        self.assertIn("Hanya admin atau dosen", add_deny.text)

        # Kirim chat & terima balasan CS Bot otomatis via HTMX
        chat_res = self.client.post(
            "/chat/send",
            data={"channel": "umum", "text": "Bagaimana Binary Search bekerja?"},
            headers={"HX-Request": "true"},
        )
        self.assertEqual(chat_res.status_code, 200)
        self.assertIn("Binary Search bekerja", chat_res.text)

        # Logout menghapus sesi
        out = self.client.post("/logout", follow_redirects=False)
        self.assertEqual(out.status_code, 303)
        dash_after = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(dash_after.status_code, 303)
        self.assertEqual(dash_after.headers["location"], "/login")

    def test_T78_quiz_workspace_level_submit_dan_verifikasi_sertifikat(self):
        auth.register("50421002", "Rahasia123", "Rahasia123", npm="50421002", full_name="Ani Putri", require_identity=True, email="ani@student.gunadarma.ac.id")
        self.client.post("/login", data={"role": "mahasiswa", "full_name": "Ani Putri", "npm": "50421002", "password": "Rahasia123"})

        qz_page = self.client.get("/quiz/python?level=intermediate")
        self.assertEqual(qz_page.status_code, 200)
        self.assertIn('id="quiz-workspace"', qz_page.text)
        m = re.search(r'name="attempt_token"\s+value="([^"]+)"', qz_page.text)
        self.assertIsNotNone(m)
        token = m.group(1)
        lvl, questions = verify_quiz_attempt(token, "python")
        self.assertEqual(lvl, "intermediate")
        self.assertEqual(len(questions), 20)

        # Jawab seluruh 20 soal dengan kunci benar
        payload = {"attempt_token": token, "level_key": lvl}
        for i, q in enumerate(questions):
            payload[f"q_{i}"] = str(q["answer"])
        sub = self.client.post("/quiz/python/submit", data=payload)
        self.assertEqual(sub.status_code, 200)
        self.assertIn("LULUS", sub.text)
        self.assertIn("20 / 20 (100%)", sub.text)

        # Cek halaman sertifikat & verifikasi kode 10 karakter
        cert_detail = self.client.get("/certificate/python")
        self.assertEqual(cert_detail.status_code, 200)
        cert_rec = quiz.certificate("50421002", "python")
        self.assertIsNotNone(cert_rec)
        self.assertIn(cert_rec["id"], cert_detail.text)

        verify_res = self.client.post("/certificates/verify", data={"code": cert_rec["id"]})
        self.assertEqual(verify_res.status_code, 200)
        self.assertIn("Sertifikat Valid", verify_res.text)

    def test_T79_dosen_dan_admin_ruang_admin_60_detik_serta_i18n_3_bahasa(self):
        admin_actor = {"username": "admin", "role": "admin"}
        auth.create_user(admin_actor, "dosen_satu", "dosen", "DosenPass123", email="dosen1@gunadarma.ac.id")

        # 1. Login admin via hidden /ruang-admin dengan kode 60 detik
        code = admin_code.current_code(ADMIN_CODE_KEY)
        adm_login = self.client.get(f"/ruang-admin?key={code}", follow_redirects=False)
        self.assertEqual(adm_login.status_code, 303)
        self.assertEqual(adm_login.headers["location"], "/admin")

        # Uji semua 7 tab admin via HTMX
        for tab_name in ("ringkasan", "laporan", "pengguna", "akun", "soal", "log", "data"):
            r = self.client.get(f"/admin/tab/{tab_name}", headers={"HX-Request": "true"})
            self.assertEqual(r.status_code, 200, f"Tab {tab_name} gagal")

        # Buat akun, tambah soal, ekspor CSV, buat cadangan
        mk_u = self.client.post(
            "/admin/users/create",
            data={"username": "mhs_baru", "role": "mahasiswa", "temp_password": "TempPass123", "email": "baru@kampus.ac.id"},
            headers={"HX-Request": "true"},
        )
        self.assertEqual(mk_u.status_code, 200)
        self.assertIn("TempPass123", mk_u.text)

        csv_res = self.client.get("/admin/csv/export")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("judul,bahasa,level,durasi,deskripsi", csv_res.text)

        bkp = self.client.post("/admin/backup/create", headers={"HX-Request": "true"})
        self.assertEqual(bkp.status_code, 200)

        self.client.post("/logout")

        # 2. Login Dosen via /login & cek otorisasi terbatas (laporan & soal boleh, pengguna dilarang)
        self.client.post("/login", data={"role": "dosen", "username": "dosen_satu", "password": "DosenPass123"})
        # Karena must_change=True, alur dapat ganti password lalu akses /admin?tab=laporan
        self.client.post(
            "/change-password",
            data={"old_password": "DosenPass123", "new_password": "DosenBaru123", "confirm_password": "DosenBaru123"},
        )
        rep = self.client.get("/admin?tab=laporan")
        self.assertEqual(rep.status_code, 200)
        usr_tab = self.client.get("/admin/tab/pengguna")
        # Dosen otomatis dibatasi ke allowed_tabs[0] ('laporan') dan dilarang ke endpoint admin mutasi
        self.assertNotIn("Hapus Semua Non-Admin", usr_tab.text)
        deny_del = self.client.post("/admin/users/clear-non-admin", follow_redirects=False)
        self.assertEqual(deny_del.status_code, 303)

        # 3. Switch bahasa ID -> EN -> JA dan pastikan HTML menerjemahkan
        self.client.get("/prefs/lang/en", follow_redirects=False)
        en_home = self.client.get("/").text
        self.assertIn("Structured Programming Reference", en_home)

        self.client.get("/prefs/lang/ja", follow_redirects=False)
        ja_home = self.client.get("/").text
        self.assertIn("チュートリアル", ja_home)

        self.client.get("/prefs/lang/id", follow_redirects=False)
        id_home = self.client.get("/").text
        self.assertIn("Katalog Bahasa &amp; Materi", id_home)

    def test_T80_simulator_safety_dan_validators(self):
        out = simulator.run_code("Python", "import os\nprint(os.getcwd())")
        self.assertIn("keamanan sandbox", out.lower())
        res_sql = simulator.run_sql_safe("SELECT nama FROM mahasiswa;")
        self.assertIn("budi santoso", res_sql.lower())

    def test_T81_exercises_pemilih_level_per_kartu_dan_quiz_levels(self):
        ex_html = self.client.get("/exercises").text
        self.assertIn("Pilih Tingkat Kesulitan", ex_html)
        for lang in LANGS:
            k = lang["key"]
            for lvl in ("beginner", "intermediate", "professional"):
                self.assertIn(f"/quiz/{k}?level={lvl}", ex_html)

        # Setiap level pada /quiz/{lang} merespons 200 OK dengan indikator level aktif
        for lvl, label in (("beginner", "Beginner"), ("intermediate", "Intermediate"), ("professional", "Professional")):
            qz = self.client.get(f"/quiz/python?level={lvl}")
            self.assertEqual(qz.status_code, 200)
            self.assertIn(f": {label}", qz.text)

        # Login lalu submit quiz level professional -> skor tampil di /exercises?level=professional
        auth.register("50421009", "Rahasia123", "Rahasia123", npm="50421009", full_name="Dian Pro", require_identity=True, email="dian@student.gunadarma.ac.id")
        self.client.post("/login", data={"role": "mahasiswa", "full_name": "Dian Pro", "npm": "50421009", "password": "Rahasia123"})
        qz_pro = self.client.get("/quiz/python?level=professional").text
        m = re.search(r'name="attempt_token"\s+value="([^"]+)"', qz_pro)
        self.assertIsNotNone(m)
        lvl, questions = verify_quiz_attempt(m.group(1), "python")
        self.assertEqual(lvl, "professional")
        payload = {"attempt_token": m.group(1), "level_key": "professional"}
        for i, q in enumerate(questions):
            payload[f"q_{i}"] = str(q["answer"])
        self.client.post("/quiz/python/submit", data=payload)

        ex_pro = html.unescape(self.client.get("/exercises?level=professional").text)
        self.assertIn('"professional": 100', ex_pro)
        self.assertIn("Lulus · 100%", ex_pro)


if __name__ == "__main__":
    unittest.main(verbosity=2)
