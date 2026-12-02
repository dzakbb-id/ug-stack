"""Pengujian integrasi menyeluruh antarmuka (end-to-end UI): semua halaman, tombol, form, simulasi, dan peran."""
import os
import shutil
import tempfile
import unittest

import flet as ft

import main
from components.i18n_ui import _CHILD_LISTS, _CHILD_SINGLE
from content.quizzes import QUIZZES
from services import auth, modules, progress, storage


class DummyClientStorage:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value):
        self.store[key] = value
        return True

    def remove(self, key):
        self.store.pop(key, None)
        return True

    def get_keys(self, prefix=""):
        return [k for k in self.store if k.startswith(prefix)]


class DummyEvent:
    def __init__(self, control=None, data=None):
        self.control = control
        self.data = data


class FakePage:
    def __init__(self, width=1200):
        self.width = width
        self.title = ""
        self.theme = None
        self.dark_theme = None
        self.theme_mode = ft.ThemeMode.LIGHT
        self.padding = 0
        self.spacing = 0
        self.horizontal_alignment = None
        self.scroll = None
        self.controls = []
        self.overlay = []
        self.appbar = None
        self.dialog = None
        self.navigation_bar = None
        self.client_storage = DummyClientStorage()
        self.platform = "windows"
        self.platform_brightness = "light"
        self.web = False
        self.route = ""
        self.on_resize = None
        self.clipboard = ""
        self.launched_url = ""
        self._ug_pending = []

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self, *args, **kwargs):
        pass

    def set_clipboard(self, text):
        self.clipboard = text

    def launch_url(self, url, *args, **kwargs):
        self.launched_url = url

    def scroll_to(self, **kwargs):
        pass

    def get_upload_url(self, file_name, expires):
        return f"/upload?f={file_name}&e={expires}"


def walk_controls(root):
    seen = set()
    stack = [root]
    while stack:
        c = stack.pop()
        if c is None or isinstance(c, (str, int, float, bool)) or id(c) in seen:
            continue
        seen.add(id(c))
        yield c
        for attr in _CHILD_LISTS:
            v = getattr(c, attr, None)
            if isinstance(v, (list, tuple)):
                stack.extend(reversed(v))
        for attr in _CHILD_SINGLE:
            v = getattr(c, attr, None)
            if v is not None and not isinstance(v, str):
                stack.append(v)


def find_buttons(root, label_substr: str):
    matches = []
    for c in walk_controls(root):
        txt = getattr(c, "text", None) or ""
        cnt = getattr(c, "content", None)
        cnt_txt = getattr(cnt, "value", None) if cnt is not None else ""
        tooltip = getattr(c, "tooltip", None) or ""
        combined = f"{txt} {cnt_txt} {tooltip}"
        if label_substr.lower() in combined.lower() and callable(getattr(c, "on_click", None)):
            matches.append(c)
    return matches


class TestEndToEndUI(unittest.TestCase):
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

    def test_T76_navigasi_semua_halaman_dan_tombol_publik(self):
        page = FakePage(width=1200)
        orig_run_pending = main.run_pending
        main.run_pending = lambda p: None
        try:
            main.main(page)
            self.assertIsNotNone(page.appbar)
            self.assertGreaterEqual(len(page.controls), 2)

            # 1. Uji semua tombol navigasi di Header (Tutorial, Referensi, Latihan, Diskusi, Sertifikat, Alur Belajar)
            for nav_label in ("Tutorial", "Referensi", "Latihan", "Diskusi", "Sertifikat", "Alur Belajar"):
                btns = find_buttons(page.appbar, nav_label)
                self.assertTrue(btns, f"Tombol header '{nav_label}' harus ada")
                btns[0].on_click(DummyEvent(btns[0]))
                self.assertTrue(page.controls)

            # 2. Uji halaman Pencarian dan saran pencarian
            search_btns = find_buttons(page.appbar, "Cari")
            self.assertTrue(search_btns)
            search_btns[0].on_click(DummyEvent(search_btns[0]))
            sugg_btns = find_buttons(page.controls[1], "flexbox")
            self.assertTrue(sugg_btns)
            sugg_btns[0].on_click(DummyEvent(sugg_btns[0]))

            # 3. Uji halaman Referensi dan filter ringkasan sintaks (ID & EN)
            ref_btns = find_buttons(page.appbar, "Referensi")
            ref_btns[0].on_click(DummyEvent(ref_btns[0]))
            ref_tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and callable(getattr(c, "on_change", None))]
            self.assertTrue(ref_tfs)
            ref_tfs[0].value = "heading"
            ref_tfs[0].on_change(DummyEvent(ref_tfs[0]))

            # 4. Uji pemilihan bahasa langsung dan ganti tema
            language_menu = next(
                c for c in walk_controls(page.appbar)
                if type(c).__name__ == "PopupMenuButton"
                and getattr(getattr(c, "content", None), "value", "").startswith("🌐")
            )
            language_item = next(item for item in language_menu.items if item.text == "English")
            language_item.on_click(DummyEvent(language_item))
            self.assertEqual(page._ug_lang, "en")
            language_menu = next(
                c for c in walk_controls(page.appbar)
                if type(c).__name__ == "PopupMenuButton"
                and getattr(getattr(c, "content", None), "value", "").startswith("🌐")
            )
            self.assertEqual(language_menu.content.value, "🌐 EN")
            language_item = next(item for item in language_menu.items if item.text == "日本語")
            language_item.on_click(DummyEvent(language_item))
            self.assertEqual(page._ug_lang, "ja")
            self.assertEqual(page.client_storage.get("ugstack_pref_lang"), "ja")
            language_menu = next(
                c for c in walk_controls(page.appbar)
                if type(c).__name__ == "PopupMenuButton"
                and getattr(getattr(c, "content", None), "value", "").startswith("🌐")
            )
            self.assertEqual(language_menu.content.value, "🌐 JA")
            language_item = next(item for item in language_menu.items if item.text == "Bahasa Indonesia")
            language_item.on_click(DummyEvent(language_item))
            self.assertEqual(page._ug_lang, "id")

            theme_btns = find_buttons(page.appbar, "Tema")
            self.assertTrue(theme_btns)
            theme_btns[0].on_click(DummyEvent(theme_btns[0]))
            self.assertEqual(page.theme_mode, ft.ThemeMode.DARK)

            # 5. Kembali ke Beranda & uji kartu kursus (termasuk jQuery), footer, dan Try It Yourself
            home_btns = find_buttons(page.appbar, "Beranda UG-Stack")
            self.assertTrue(home_btns)
            home_btns[0].on_click(DummyEvent(home_btns[0]))

            jquery_btns = find_buttons(page.controls[1], "Pelajari jQuery") or find_buttons(page.controls[1], "jQuery")
            self.assertTrue(jquery_btns)
            jquery_btns[0].on_click(DummyEvent(jquery_btns[0]))

            # Di halaman pelajaran jQuery, klik Coba Sendiri
            tryit_btns = find_buttons(page.controls[1], "Coba Sendiri")
            self.assertTrue(tryit_btns)
            tryit_btns[0].on_click(DummyEvent(tryit_btns[0]))
            self.assertIsNone(page.appbar)  # tryit adalah fullscreen view

            # Di halaman Try It, uji simulator kode & semua algoritma lalu klik Kembali
            dds = [c for c in walk_controls(page.controls[0]) if isinstance(c, ft.Dropdown)]
            self.assertGreaterEqual(len(dds), 2)
            for lang_opt in ("Python", "SQL", "JavaScript", "HTML"):
                dds[0].value = lang_opt
                dds[0].on_change(DummyEvent(dds[0]))
            for algo_opt in ("binary_search", "linear_search", "merge_sort", "insertion_sort"):
                dds[1].value = algo_opt
                dds[1].on_change(DummyEvent(dds[1]))

            run_btns = find_buttons(page.controls[0], "Jalankan")
            self.assertGreaterEqual(len(run_btns), 2)
            for rb in run_btns:
                rb.on_click(DummyEvent(rb))
            back_btns = find_buttons(page.controls[0], "Kembali")
            self.assertTrue(back_btns)
            back_btns[0].on_click(DummyEvent(back_btns[0]))
            self.assertIsNotNone(page.appbar)

            # 6. Uji mode layar HP (mobile responsive)
            page.width = 480
            page.on_resize(DummyEvent())
            self.assertTrue(page.controls)
        finally:
            main.run_pending = orig_run_pending

    def test_T77_alur_mahasiswa_dosen_dan_panel_admin(self):
        page = FakePage(width=1280)
        orig_run_pending = main.run_pending
        main.run_pending = lambda p: None
        try:
            main.main(page)

            # Buat akun mahasiswa & dosen, tambahkan progres
            auth.register("mhs_test", "Rahasia123", "Rahasia123", npm="50421001")
            admin_actor = {"username": "admin", "role": "admin"}
            ok, _, dsn_pw = auth.create_user(admin_actor, "dosen_test", "dosen", "DosenAman123")
            self.assertTrue(ok)
            mod_ids = [m["id"] for m in modules.list_modules()]
            progress.toggle_done("mhs_test", mod_ids[0])
            progress.toggle_done("dosen_test", mod_ids[0])
            progress.toggle_done("dosen_test", mod_ids[1])

            # 1. Login sebagai Mahasiswa menggunakan Nama Lengkap & NPM, kerjakan Quiz sampai lulus, cek Sertifikat & Diskusi
            login_btns = find_buttons(page.appbar, "Masuk")
            login_btns[0].on_click(DummyEvent(login_btns[0]))
            # Uji validasi wajib Nama Lengkap & NPM saat Login Mahasiswa
            tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            tfs[0].value = ""
            tfs[1].value = "50421001"
            tfs[2].value = "Rahasia123"
            submit_btns = [b for b in find_buttons(page.controls[1], "Masuk") if isinstance(b, ft.ElevatedButton)]
            submit_btns[0].on_click(DummyEvent(submit_btns[0]))
            self.assertIsNotNone(find_buttons(page.controls[1], "Belum punya akun"))  # masih di halaman login karena nama lengkap kosong

            # Uji halaman Daftar Akun Mahasiswa (wajib Nama Lengkap & NPM)
            reg_switch_btns = find_buttons(page.controls[1], "Belum punya akun")
            reg_switch_btns[0].on_click(DummyEvent(reg_switch_btns[0]))
            reg_tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            reg_tfs[0].value = "Siti Aminah"
            reg_tfs[1].value = "50421002"
            reg_tfs[2].value = "Rahasia123"
            reg_tfs[3].value = "Rahasia123"
            reg_submit = [b for b in find_buttons(page.controls[1], "Daftar") if isinstance(b, ft.ElevatedButton)]
            reg_submit[0].on_click(DummyEvent(reg_submit[0]))

            # Sekarang login dengan Nama Lengkap + NPM
            tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            tfs[0].value = "Budi Santoso"
            tfs[1].value = "50421001"
            tfs[2].value = "Rahasia123"
            submit_btns = [b for b in find_buttons(page.controls[1], "Masuk") if isinstance(b, ft.ElevatedButton)]
            submit_btns[0].on_click(DummyEvent(submit_btns[0]))

            # Uji fitur Upload / Ubah Foto Profil di Dasbor Mahasiswa
            foto_btns = find_buttons(page.controls[1], "Foto Profil")
            self.assertTrue(foto_btns)
            foto_btns[0].on_click(DummyEvent(foto_btns[0]))
            self.assertIsNotNone(page.dialog)
            self.assertTrue(page.dialog.open)
            # Pilih salah satu avatar preset lalu klik Simpan
            preset_btns = find_buttons(page.dialog, "Python")
            self.assertTrue(preset_btns)
            preset_btns[0].on_click(DummyEvent(preset_btns[0]))
            save_avatar_btns = find_buttons(page.dialog, "Simpan")
            self.assertTrue(save_avatar_btns)
            save_avatar_btns[0].on_click(DummyEvent(save_avatar_btns[0]))
            self.assertTrue(auth.get_avatar("mhs_test").startswith("https://"))

            # Uji unggah file foto dari Browser Web (f.path = None) via FilePicker
            foto_btns = find_buttons(page.controls[1], "Foto Profil")
            foto_btns[0].on_click(DummyEvent(foto_btns[0]))
            picker = getattr(page, "_ug_avatar_picker", None)
            self.assertIsNotNone(picker)
            from views.auth_view import UPLOAD_DIR
            with open(os.path.join(UPLOAD_DIR, "avatar__mhs_test.png"), "wb") as fh:
                fh.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            fake_picked = type("FakeResult", (), {
                "files": [type("FakeFile", (), {"name": "foto_saya.png", "path": None, "size": 128})()]
            })()
            picker._FilePicker__on_result.get_handler()(DummyEvent(picker)) if False else None
            # Panggil handler on_result dan on_upload seperti saat browser memilih file
            for h in picker._FilePicker__on_result._EventHandler__handlers:
                h(fake_picked)
            with open(os.path.join(UPLOAD_DIR, "avatar__mhs_test.png"), "wb") as fh:
                fh.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            for h in picker._FilePicker__on_upload._EventHandler__handlers:
                h(type("FakeUpload", (), {"file_name": "foto_saya.png", "progress": 1.0, "error": None})())
            save_avatar_btns = find_buttons(page.dialog, "Simpan")
            save_avatar_btns[0].on_click(DummyEvent(save_avatar_btns[0]))
            self.assertTrue(auth.get_avatar("mhs_test").startswith("data:image/png;base64,"))

            # Buka Latihan -> Mulai Quiz Python -> Jawab semua benar -> Lihat Sertifikat
            ex_btns = find_buttons(page.appbar, "Latihan")
            ex_btns[0].on_click(DummyEvent(ex_btns[0]))
            start_quiz_btns = find_buttons(page.controls[1], "Mulai quiz")
            self.assertTrue(start_quiz_btns)
            start_quiz_btns[0].on_click(DummyEvent(start_quiz_btns[0]))  # HTML adalah indeks 0
            quiz_texts = " ".join(
                str(getattr(c, "value", "") or "")
                for c in walk_controls(page.controls[1])
                if isinstance(c, ft.Text)
            )
            self.assertIn("10:00", quiz_texts)
            page._ug_quiz_set_remaining(300)  # simulasi sisa waktu 05:00
            first_attempt_questions = [q["q"] for q in page._ug_quiz_questions]
            rgs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.RadioGroup)]
            for idx_q, rg in enumerate(rgs):
                rg.value = str(page._ug_quiz_questions[idx_q]["answer"])
            check_btns = find_buttons(page.controls[1], "Periksa jawaban")
            check_btns[0].on_click(DummyEvent(check_btns[0]))
            # Uji ulangi quiz (percobaan ke-2 harus mengacak soal dan pilihan jawaban)
            retry_btns = find_buttons(page.controls[1], "Ulangi quiz")
            self.assertTrue(retry_btns)
            retry_btns[0].on_click(DummyEvent(retry_btns[0]))
            second_attempt_questions = [q["q"] for q in page._ug_quiz_questions]
            self.assertNotEqual(first_attempt_questions, second_attempt_questions)
            self.assertNotEqual(first_attempt_questions[0], second_attempt_questions[0])
            rgs2 = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.RadioGroup)]
            for idx_q, rg in enumerate(rgs2):
                rg.value = str(page._ug_quiz_questions[idx_q]["answer"])
            check_btns2 = find_buttons(page.controls[1], "Periksa jawaban")
            check_btns2[0].on_click(DummyEvent(check_btns2[0]))
            cert_btns = find_buttons(page.controls[1], "Lihat sertifikat")
            self.assertTrue(cert_btns)
            cert_btns[0].on_click(DummyEvent(cert_btns[0]))
            copy_btns = find_buttons(page.controls[1], "Salin kode verifikasi")
            self.assertTrue(copy_btns)
            copy_btns[0].on_click(DummyEvent(copy_btns[0]))
            self.assertEqual(len(page.clipboard), 10)

            # Buka Diskusi dan kirim pesan ke bot
            chat_btns = find_buttons(page.appbar, "Diskusi")
            chat_btns[0].on_click(DummyEvent(chat_btns[0]))
            bot_btns = find_buttons(page.controls[1], "Tanya Bot: Pencarian Biner")
            self.assertTrue(bot_btns)
            bot_btns[0].on_click(DummyEvent(bot_btns[0]))

            # Logout mahasiswa
            logout_btns = find_buttons(page.appbar, "Keluar")
            logout_btns[0].on_click(DummyEvent(logout_btns[0]))

            # 2. Login sebagai Admin menggunakan master password
            login_btns = find_buttons(page.appbar, "Masuk")
            login_btns[0].on_click(DummyEvent(login_btns[0]))
            tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            for tf in tfs:
                if getattr(tf, "password", False):
                    tf.value = "UGStack_Admin_Rahasia_Gunadarma_2026!"
                else:
                    tf.value = "admin"
            submit_btns = [b for b in find_buttons(page.controls[1], "Masuk") if isinstance(b, ft.ElevatedButton)]
            submit_btns[0].on_click(DummyEvent(submit_btns[0]))

            # Pastikan masuk ke Panel Admin dan semua 7 tab berfungsi tanpa error
            for tab_label in ("Ringkasan", "Progres Mahasiswa & Dosen", "Pengguna", "Buat Akun", "Soal Quiz", "Log Aktivitas", "Data"):
                tab_btns = find_buttons(page.controls[1], tab_label)
                self.assertTrue(tab_btns, f"Tab admin '{tab_label}' harus ditemukan")
                tab_btns[0].on_click(DummyEvent(tab_btns[0]))

            # Buka tab Progres Mahasiswa & Dosen dan pastikan mhs_test serta dosen_test tampil
            prog_btns = find_buttons(page.controls[1], "Progres Mahasiswa & Dosen")
            prog_btns[0].on_click(DummyEvent(prog_btns[0]))
            all_texts = " ".join(
                str(getattr(c, "value", "") or "")
                for c in walk_controls(page.controls[1])
                if isinstance(c, ft.Text)
            )
            self.assertIn("mhs_test", all_texts)
            self.assertIn("dosen_test", all_texts)

            # Uji filter dropdown Peran (mahasiswa / dosen / semua) di tab Progres Mahasiswa & Dosen
            dds = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.Dropdown)]
            self.assertGreaterEqual(len(dds), 2)
            for rf in ("mahasiswa", "dosen", "semua"):
                dds[0].value = rf
                dds[0].on_change(DummyEvent(dds[0]))

            # Klik tombol "❮ Dasbor" dari Panel Admin dan pastikan membuka Dasbor Modul (bukan terjebak di Admin)
            dash_btns = find_buttons(page.controls[1], "❮ Dasbor")
            self.assertTrue(dash_btns)
            dash_btns[0].on_click(DummyEvent(dash_btns[0]))
            dash_texts = " ".join(
                str(getattr(c, "value", "") or "")
                for c in walk_controls(page.controls[1])
                if isinstance(c, ft.Text)
            )
            self.assertIn("Daftar Modul", dash_texts)
            self.assertIn("Progres mahasiswa", dash_texts)
            self.assertIn("Progres dosen", dash_texts)
        finally:
            main.run_pending = orig_run_pending

    def test_T78_soal_quiz_berubah_dan_sesi_anti_logout(self):
        from services import quiz_admin, sessions
        # 1. Pastikan setiap bahasa punya >20 soal di bank soal dan setiap percobaan menghasilkan variasi soal & opsi
        for lang_key in QUIZZES:
            pool = quiz_admin.get_question_pool(lang_key)
            self.assertGreaterEqual(len(pool), 26, f"Bank soal {lang_key} harus memiliki variasi soal konseptual tambahan")
            att1 = quiz_admin.get_attempt_questions(lang_key, count=20)
            att2 = quiz_admin.get_attempt_questions(lang_key, count=20, prev_questions=att1)
            self.assertEqual(len(att1), 20)
            self.assertEqual(len(att2), 20)
            self.assertNotEqual([q["q"] for q in att1], [q["q"] for q in att2])
            self.assertNotEqual(att1[0]["q"], att2[0]["q"])
            for q in att1 + att2:
                self.assertEqual(len(q["options"]), 4)
                self.assertIn(q["answer"], (0, 1, 2, 3))

        # 2. Pastikan sesi bertahan saat container /tmp di-reset berkat backup bertanda tangan HMAC
        auth.register("andi_npm", "Rahasia123", "Rahasia123", npm="50429999", full_name="Andi Pratama", require_identity=True)
        ok, _, u_pub = auth.login("50429999", "Rahasia123", expected_role="mahasiswa", npm="50429999", full_name="Andi Pratama")
        self.assertTrue(ok)
        self.assertEqual(u_pub.get("full_name"), "Andi Pratama")
        signed = sessions.sign_user_backup(u_pub)
        self.assertTrue(signed)
        restored = sessions.verify_user_backup(signed)
        self.assertIsNotNone(restored)
        self.assertEqual(restored["username"], "andi_npm")
        self.assertEqual(restored["npm"], "50429999")
        self.assertEqual(restored["full_name"], "Andi Pratama")

        # 3. Pastikan Admin bisa login tanpa mengisi NPM baik dengan password kunci-rahasia-admin-ugstack-2026 maupun master password
        ok_adm1, _, u_adm1 = auth.login("admin", "kunci-rahasia-admin-ugstack-2026", expected_role="mahasiswa", npm="", full_name="admin")
        self.assertTrue(ok_adm1)
        self.assertEqual(u_adm1["role"], "admin")
        ok_adm2, _, u_adm2 = auth.login("admin", "UGStack_Admin_Rahasia_Gunadarma_2026!", expected_role="mahasiswa", npm="", full_name="admin")
        self.assertTrue(ok_adm2)
        self.assertEqual(u_adm2["role"], "admin")
        # Jika password admin salah dan NPM kosong, tidak boleh meminta NPM mahasiswa
        ok_adm_bad, msg_adm_bad, _ = auth.login("admin", "salah-password", expected_role="mahasiswa", npm="", full_name="admin")
        self.assertFalse(ok_adm_bad)
        self.assertNotIn("NPM mahasiswa wajib diisi", msg_adm_bad)

        # 4. Uji sapaan menggunakan Nama Lengkap ketika username == NPM, serta fitur ubah username
        auth.register("50426261", "Rahasia123", "Rahasia123", npm="50426261", full_name="Dzakwanandra Baruna Barlianto", require_identity=True)
        _, _, u_dzak = auth.login("50426261", "Rahasia123", expected_role="mahasiswa", npm="50426261", full_name="Dzakwanandra Baruna Barlianto")
        self.assertEqual(auth.greeting_name(u_dzak), "Dzakwanandra Baruna Barlianto")
        ok_chg, _ = auth.change_username("50426261", "dzakbb", "Dzakwanandra Baruna Barlianto")
        self.assertTrue(ok_chg)
        _, _, u_dzak2 = auth.login("50426261", "Rahasia123", expected_role="mahasiswa", npm="50426261", full_name="Dzakwanandra Baruna Barlianto")
        self.assertEqual(u_dzak2["username"], "dzakbb")
        self.assertEqual(auth.greeting_name(u_dzak2), "dzakbb")

        # 5. Uji hapus semua akun selain admin (clear_non_admin_users)
        ok_clr, _ = auth.clear_non_admin_users(u_adm1)
        self.assertTrue(ok_clr)
        remaining = auth.list_users(u_adm1)
        self.assertEqual([u["username"] for u in remaining], ["admin"])

    def test_T79_lupa_password_otp_6_digit_mahasiswa_dan_dosen(self):
        """Uji penuh fitur Lupa Password berbasis OTP 6 digit via email (batas 5 menit, hash, maks 5 percobaan, sekali pakai)."""
        import json
        import re
        from unittest.mock import patch
        import cli
        from services import sessions, settings

        sent_otps = []

        class FakeSMTPSSL:
            def __init__(self, host, port, timeout=8, context=None):
                self.host = host
                self.port = port

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def login(self, user, pw):
                self.user = user
                self.pw = pw

            def send_message(self, msg):
                plain = msg.get_body(preferencelist=("plain",)).get_content()
                m = re.search(r"\b(\d{6})\b", plain)
                sent_otps.append({"to": msg["To"], "code": m.group(1) if m else "", "raw": plain})

        orig_run_pending = main.run_pending
        main.run_pending = lambda page: [fn() for fn in getattr(page, "_ug_pending", [])]
        try:
            page = FakePage(width=1280)
            main.main(page)
            admin_actor = {"username": "admin", "role": "admin"}

            # 1. Uji pendaftaran mahasiswa dengan email via UI & pembuatan akun dosen dengan email
            login_btns = find_buttons(page.appbar, "Masuk")
            login_btns[0].on_click(DummyEvent(login_btns[0]))
            reg_switch = find_buttons(page.controls[1], "Belum punya akun")
            reg_switch[0].on_click(DummyEvent(reg_switch[0]))
            reg_tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            self.assertEqual(len(reg_tfs), 5)
            reg_tfs[0].value = "Rina Kartika"
            reg_tfs[1].value = "50421888"
            reg_tfs[2].value = "Rahasia123"
            reg_tfs[3].value = "Rahasia123"
            reg_tfs[4].value = "rina@student.gunadarma.ac.id"
            reg_submit = [b for b in find_buttons(page.controls[1], "Daftar") if isinstance(b, ft.ElevatedButton)]
            reg_submit[0].on_click(DummyEvent(reg_submit[0]))

            ok_dsn_create, _, _ = auth.create_user(
                admin_actor,
                "dosen_bambang",
                "dosen",
                "DosenPass123",
                email="bambang@staff.gunadarma.ac.id",
            )
            self.assertTrue(ok_dsn_create)

<<<<<<< HEAD
            # 2. Tolak email kosong, format salah, email tidak terdaftar, dan email duplikat
            self.assertFalse(auth.request_password_otp("")[0])
            self.assertFalse(auth.request_password_otp("bukan-email")[0])
            ok_unreg, msg_unreg, _ = auth.request_password_otp("asing@student.gunadarma.ac.id")
            self.assertFalse(ok_unreg)
            self.assertIn("tidak terdaftar", msg_unreg)
            self.assertFalse(
                auth.register("50421889", "Rahasia123", "Rahasia123", npm="50421889", full_name="Budi Lain", require_identity=True, email="rina@student.gunadarma.ac.id")[0]
            )

            # 3. Fallback ramah tanpa crash bila SMTP lokal belum dikonfigurasi
            ok_local_fb, msg_local_fb, info_fb = auth.request_password_otp("bambang@staff.gunadarma.ac.id", now=1_700_000_000.0)
            self.assertTrue(ok_local_fb)
            self.assertEqual(info_fb["delivery"], "smtp_belum_diatur")
            self.assertIn("SMTP", msg_local_fb)

            # 4. Aktifkan konfigurasi SMTP dan uji alur UI 2 langkah untuk Mahasiswa (termasuk buka lockout & cabut sesi)
            ok_smtp, _ = settings.set_smtp_config(admin_actor, "noreply@gunadarma.ac.id", "SecretSmtpPass99")
            self.assertTrue(ok_smtp)
            self.assertNotIn("SecretSmtpPass99", json.dumps(storage.load_json("activity_log.json", [])))

            for _ in range(auth.MAX_ATTEMPTS):
                auth.login("50421888", "SalahPassword9", expected_role="mahasiswa", npm="50421888", full_name="Rina Kartika")
            self.assertIn("terkunci", auth.login("50421888", "Rahasia123", expected_role="mahasiswa", npm="50421888", full_name="Rina Kartika")[1])
            old_session_tok = sessions.create({"username": "50421888", "role": "mahasiswa"})
            self.assertIsNotNone(sessions.restore(old_session_tok))

            with patch("services.auth.smtplib.SMTP_SSL", FakeSMTPSSL):
                forgot_btns = find_buttons(page.controls[1], "Lupa password")
                self.assertTrue(forgot_btns)
                forgot_btns[0].on_click(DummyEvent(forgot_btns[0]))
                self.assertIsNotNone(page.dialog)
                self.assertTrue(page.dialog.open)

                # Langkah 1: masukkan email valid -> otomatis pindah ke Langkah 2
                step1_tfs = [c for c in walk_controls(page.dialog) if isinstance(c, ft.TextField)]
                self.assertEqual(len(step1_tfs), 1)
                step1_tfs[0].value = "rina@student.gunadarma.ac.id"
                send_otp_btns = find_buttons(page.dialog, "Kirim Kode OTP")
                self.assertTrue(send_otp_btns)
                send_otp_btns[0].on_click(DummyEvent(send_otp_btns[0]))

                self.assertEqual(len(sent_otps), 1)
                otp_mhs = sent_otps[-1]["code"]
                self.assertEqual(len(otp_mhs), 6)
                self.assertTrue(otp_mhs.isdigit())

                # Pastikan OTP TIDAK tersimpan polos di password_resets.json maupun activity_log.json
                raw_resets = json.dumps(storage.load_json(auth.RESET_REQUESTS_FILE, []))
                raw_logs = json.dumps(storage.load_json("activity_log.json", []))
                self.assertNotIn(otp_mhs, raw_resets)
                self.assertNotIn(otp_mhs, raw_logs)
                reset_rows = storage.load_json(auth.RESET_REQUESTS_FILE, [])
                self.assertTrue(reset_rows[-1].get("otp_hash"))
                self.assertNotEqual(reset_rows[-1]["otp_hash"], otp_mhs)

                # Uji cooldown kirim ulang kode (< 60 detik ditolak)
                resend_btns = find_buttons(page.dialog, "Kirim ulang kode")
                self.assertTrue(resend_btns)
                resend_btns[0].on_click(DummyEvent(resend_btns[0]))
                self.assertEqual(len(sent_otps), 1)

                # Langkah 2: masukkan OTP 6 digit + password baru -> dialog tertutup, sesi lama dicabut, lockout dibuka
                step2_tfs = [c for c in walk_controls(page.dialog) if isinstance(c, ft.TextField)]
                self.assertEqual(len(step2_tfs), 3)
                step2_tfs[0].value = otp_mhs
                step2_tfs[1].value = "PasswordBaru123"
                step2_tfs[2].value = "PasswordBaru123"
                verify_btns = find_buttons(page.dialog, "Verifikasi & Simpan")
                self.assertTrue(verify_btns)
                verify_btns[0].on_click(DummyEvent(verify_btns[0]))
                self.assertFalse(page.dialog.open)

                self.assertNotIn("PasswordBaru123", json.dumps(storage.load_json("activity_log.json", [])))
                self.assertIsNone(sessions.restore(old_session_tok))

                ok_new_login, _, u_rina = auth.login(
                    "50421888",
                    "PasswordBaru123",
                    expected_role="mahasiswa",
                    npm="50421888",
                    full_name="Rina Kartika",
                )
                self.assertTrue(ok_new_login)
                self.assertFalse(u_rina["must_change"])

                # Tolak pemakaian ulang OTP yang sudah dipakai
                ok_reuse, msg_reuse = auth.verify_password_otp(
                    "rina@student.gunadarma.ac.id",
                    otp_mhs,
                    "PasswordLain999",
                    "PasswordLain999",
                )
                self.assertFalse(ok_reuse)
                self.assertIn("tidak valid", msg_reuse)

                # 5. Uji batas waktu 5 menit (300 detik), OTP salah, dan batas maks 5 kali gagal pada akun Dosen
                t0 = 1_800_000_000.0
                ok_d1, _, _ = auth.request_password_otp("bambang@staff.gunadarma.ac.id", now=t0)
                self.assertTrue(ok_d1)
                otp_dsn_1 = sent_otps[-1]["code"]

                # Cooldown 60 detik: ditolak pada t0 + 30, diterima pada t0 + 61
                self.assertFalse(auth.request_password_otp("bambang@staff.gunadarma.ac.id", now=t0 + 30)[0])

                # Kedaluwarsa setelah > 300 detik (t0 + 301)
                ok_exp, msg_exp = auth.verify_password_otp(
                    "bambang@staff.gunadarma.ac.id",
                    otp_dsn_1,
                    "DosenBaru123",
                    "DosenBaru123",
                    now=t0 + 301,
                )
                self.assertFalse(ok_exp)
                self.assertIn("5 menit", msg_exp)

                # Minta OTP baru lalu gagal 5 kali berturut-turut -> OTP otomatis hangus
                ok_d2, _, _ = auth.request_password_otp("bambang@staff.gunadarma.ac.id", now=t0 + 305)
                self.assertTrue(ok_d2)
                otp_dsn_2 = sent_otps[-1]["code"]
                wrong_code = "999999" if otp_dsn_2 != "999999" else "000000"
                for _ in range(4):
                    ok_w, msg_w = auth.verify_password_otp(
                        "bambang@staff.gunadarma.ac.id",
                        wrong_code,
                        "DosenBaru123",
                        "DosenBaru123",
                        now=t0 + 310,
                    )
                    self.assertFalse(ok_w)
                    self.assertIn("Sisa percobaan", msg_w)
                ok_w5, msg_w5 = auth.verify_password_otp(
                    "bambang@staff.gunadarma.ac.id",
                    wrong_code,
                    "DosenBaru123",
                    "DosenBaru123",
                    now=t0 + 311,
                )
                self.assertFalse(ok_w5)
                self.assertIn("5 kali", msg_w5)
                # Percobaan ke-6 dengan kode benar sekalipun tetap ditolak karena sudah hangus
                self.assertFalse(
                    auth.verify_password_otp(
                        "bambang@staff.gunadarma.ac.id",
                        otp_dsn_2,
                        "DosenBaru123",
                        "DosenBaru123",
                        now=t0 + 312,
                    )[0]
                )

                # Minta OTP baru & verifikasi tepat pada batas <= 300 detik (+300s) -> berhasil, serta uji CLI menu 4
                ok_d3, _, _ = auth.request_password_otp("bambang@staff.gunadarma.ac.id", now=t0 + 400)
                self.assertTrue(ok_d3)
                otp_dsn_3 = sent_otps[-1]["code"]
                ok_exact, _ = auth.verify_password_otp(
                    "bambang@staff.gunadarma.ac.id",
                    otp_dsn_3,
                    "DosenBaru123",
                    "DosenBaru123",
                    now=t0 + 700,
                )
                self.assertTrue(ok_exact)
                ok_dsn_login, _, u_dsn = auth.login("dosen_bambang", "DosenBaru123", expected_role="dosen")
                self.assertTrue(ok_dsn_login)
                self.assertFalse(u_dsn["must_change"])

                # Uji menu 4 (Lupa password) di CLI
                cli_steps = ["4", "bambang@staff.gunadarma.ac.id", "", "DosenCli999", "DosenCli999", "0"]
                step_idx = {"i": 0}

                def cli_input(_prompt):
                    i = step_idx["i"]
                    step_idx["i"] += 1
                    if i == 2:
                        return sent_otps[-1]["code"]
                    return cli_steps[i]

                cli_out = []
                cli.run(cli.Console(cli_input, cli_out.append))
                self.assertIn("Password baru berhasil disimpan", "\n".join(cli_out))
                self.assertTrue(auth.login("dosen_bambang", "DosenCli999", expected_role="dosen")[0])
=======
            # Pastikan tercatat di daftar permintaan lupa password Admin
            reqs = auth.list_password_resets(admin_actor)
            self.assertEqual(len(reqs), 2)
            self.assertEqual({r["role"] for r in reqs}, {"mahasiswa", "dosen"})

            # 3. Login sebagai Admin, buka tab Pengguna, dan klik "Proses & Reset Password"
            tfs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.TextField) and getattr(c, "visible", True) is not False]
            for tf in tfs:
                if getattr(tf, "password", False):
                    tf.value = "UGStack_Admin_Rahasia_Gunadarma_2026!"
                else:
                    tf.value = "admin"
            submit_btns = [b for b in find_buttons(page.controls[1], "Masuk") if isinstance(b, ft.ElevatedButton)]
            submit_btns[0].on_click(DummyEvent(submit_btns[0]))

            user_tab_btns = find_buttons(page.controls[1], "Pengguna")
            user_tab_btns[0].on_click(DummyEvent(user_tab_btns[0]))
            proc_btns = find_buttons(page.controls[1], "Proses & Reset Password")
            self.assertGreaterEqual(len(proc_btns), 2)
            proc_btns[0].on_click(DummyEvent(proc_btns[0]))
            temp_pw_dsn = page.clipboard
            self.assertTrue(len(temp_pw_dsn) >= 8)

            # Dosen dapat login dengan password sementara hasil reset dalam batas waktu 5 menit
            ok_login_dsn, _, u_dsn = auth.login("dosen_bambang", temp_pw_dsn, expected_role="dosen")
            self.assertTrue(ok_login_dsn)
            self.assertTrue(u_dsn["must_change"])

            # 4. Uji klik tombol "Setuju" dari email zetheron.id@gmail.com (otomatis kirim email reset password 5 menit)
            mhs_req = next(r for r in reqs if r["role"] == "mahasiswa")
            self.assertIn("/api/reset-approve?", mhs_req["approve_url"])
            status_code, html_out = main.handle_reset_approve_html(mhs_req["id"], mhs_req["approve_token"])
            self.assertEqual(status_code, 200)
            self.assertIn("Reset Password Disetujui (Berlaku 5 Menit)", html_out)
            self.assertIn("/api/reset-password?", html_out)

            t0 = 1_700_000_000.0
            ok_app, msg_app, approved_rec = auth.approve_password_reset_by_token(
                mhs_req["id"],
                mhs_req["approve_token"],
                now=t0,
            )
            self.assertTrue(ok_app, msg_app)
            self.assertEqual(approved_rec["expires_in_minutes"], 5)
            self.assertEqual(approved_rec["expires_at"], t0 + 300)

            # Login / reset setelah 5 menit (301 detik) otomatis ditolak karena kedaluwarsa
            ok_exp_login, msg_exp_login, _ = auth.login(
                "50421888",
                approved_rec["temp_password"],
                expected_role="mahasiswa",
                npm="50421888",
                full_name="Rina Kartika",
                now=t0 + 301,
            )
            self.assertFalse(ok_exp_login)
            self.assertIn("5 menit", msg_exp_login)

            ok_exp_rst, msg_exp_rst = auth.complete_password_reset(
                "50421888",
                approved_rec["reset_token"],
                "PasswordBaru123",
                "PasswordBaru123",
                now=t0 + 301,
            )
            self.assertFalse(ok_exp_rst)
            self.assertIn("5 menit", msg_exp_rst)

            # Dalam batas 5 menit (mis. menit ke-4 / +240 detik), mahasiswa berhasil mengganti password dengan kode reset
            ok_valid_rst, msg_valid_rst = auth.complete_password_reset(
                "50421888",
                approved_rec["reset_token"],
                "PasswordBaru123",
                "PasswordBaru123",
                now=t0 + 240,
            )
            self.assertTrue(ok_valid_rst, msg_valid_rst)
            ok_new_login, _, u_mhs_new = auth.login(
                "50421888",
                "PasswordBaru123",
                expected_role="mahasiswa",
                npm="50421888",
                full_name="Rina Kartika",
                now=t0 + 5000,
            )
            self.assertTrue(ok_new_login)
            self.assertFalse(u_mhs_new["must_change"])
>>>>>>> ef0406031eaa72123ec2dba55cf6861320e6928a
        finally:
            main.run_pending = orig_run_pending

    def test_T80_perbaikan_bug_keamanan_dan_simulator(self):
        """Uji perbaikan bug: buka kunci otomatis saat reset password, username terlarang, simulator SQL/JS, dan admin_code CLI."""
        from services import simulator
        from tools import admin_code as admin_code_cli

        admin_actor = {"username": "admin", "role": "admin"}

        # 1. Reserved usernames tidak boleh didaftarkan oleh mahasiswa
        ok_res1, _ = auth.register("ugstack_admin_utama", "Rahasia123", "Rahasia123")
        self.assertFalse(ok_res1)
        ok_res2, _ = auth.register("bot_ugstack", "Rahasia123", "Rahasia123")
        self.assertFalse(ok_res2)

        # 2. Akun yang terkunci setelah 3x gagal login langsung terbuka saat di-reset password oleh admin
        auth.register("mhs_kunci", "Rahasia123", "Rahasia123")
        for _ in range(auth.MAX_ATTEMPTS):
            auth.login("mhs_kunci", "SalahTerus123")
        ok_locked, msg_locked, _ = auth.login("mhs_kunci", "Rahasia123")
        self.assertFalse(ok_locked)
        self.assertIn("terkunci", msg_locked)

        ok_rst, _ = auth.reset_password(admin_actor, "MHS_KUNCI", "BaruAman123")
        self.assertTrue(ok_rst)
        ok_unlocked, _, _ = auth.login("mhs_kunci", "BaruAman123")
        self.assertTrue(ok_unlocked)

        # 3. Simulator SQL tahan terhadap perbandingan kolom numerik vs teks tanpa TypeError
        sql_out = simulator.run_sql_safe("SELECT * FROM mahasiswa WHERE ipk > 'bukan_angka';")
        self.assertIn("0 baris ditemukan", sql_out)

        # 4. Simulator JS tahan terhadap template literal dengan variabel yang belum didefinisikan
        js_out = simulator.run_code("JavaScript", "console.log(`Halo ${variabelBelumAda}`);")
        self.assertIn("Halo variabelBelumAda", js_out)

        # 5. tools/admin_code.py memastikan secret tersedia
        self.assertIsNotNone(admin_code_cli.admin_code.get_secret())

        # 6. Ubah username tetap mempertahankan struktur dict pada scores.json dan enrollments.json tanpa merusaknya
        from services import enrollment, quiz
        quiz.save_result("mhs_kunci", "python", quiz.grade("python", [q["answer"] for q in QUIZZES["python"]]))
        enrollment.set_plan("mhs_kunci", "pro")
        enrollment.enroll("mhs_kunci", "python")
        ok_ren, _ = auth.change_username("mhs_kunci", "mhs_baru")
        self.assertTrue(ok_ren)
        res_after = quiz.get_results("mhs_baru")
        self.assertIsInstance(res_after, dict)
        self.assertEqual(res_after["python"]["best"], 100)
        self.assertIsNotNone(quiz.certificate("mhs_baru", "python"))
        enr_after = enrollment.get_info("mhs_baru")
        self.assertEqual(enr_after["plan"], "pro")
        self.assertIn("python", enr_after["courses"])

    def test_T81_fitur_quiz_level_sticky_timer_kotak_hijau_popup_kunci_dan_bonus_reload(self):
        """Uji level quiz (Beginner/Intermediate/Professional), sticky HUD timer, kotak soal kuning (sedang proses) & hijau (dijawab), bonus +5 menit reload, pop-up nilai, dan kunci jawaban."""
        from components.ui import GREEN
        from views.exercises import YELLOW

        orig_run_pending = main.run_pending
        main.run_pending = lambda page: [fn() for fn in getattr(page, "_ug_pending", [])]
        try:
            page = FakePage(width=1280)
            main.main(page)

            # Buka halaman Latihan & pilih level Intermediate lalu mulai quiz
            ex_btns = find_buttons(page.appbar, "Latihan")
            ex_btns[0].on_click(DummyEvent(ex_btns[0]))
            inter_btns = find_buttons(page.controls[1], "Intermediate")
            self.assertTrue(inter_btns)
            inter_btns[0].on_click(DummyEvent(inter_btns[0]))
            start_btns = find_buttons(page.controls[1], "Mulai quiz")
            start_btns[0].on_click(DummyEvent(start_btns[0]))

            # 1. Pastikan sticky HUD terpasang di page.overlay agar tetap terlihat saat scroll dan bisa di-minimize
            huds = [c for c in page.overlay if getattr(c, "data", None) == "ug_quiz_hud"]
            self.assertEqual(len(huds), 1)
            hud = huds[0]
            hud_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(hud) if isinstance(c, ft.Text))
            self.assertIn("10:00", hud_texts)
            self.assertIn("Intermediate", hud_texts)

            min_btns = [c for c in walk_controls(hud) if isinstance(c, ft.IconButton)]
            self.assertEqual(len(min_btns), 1)
            min_btns[0].on_click(DummyEvent(min_btns[0]))
            self.assertFalse(hud.content.controls[1].visible)
            min_btns[0].on_click(DummyEvent(min_btns[0]))
            self.assertTrue(hud.content.controls[1].visible)

            # 2. Pastikan soal ditampilkan satu per satu (Next / Sebelumnya), dan kotak nomor soal berubah dari kuning (YELLOW) ke hijau (GREEN)
            q_cards = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.Container) and str(getattr(c, "key", "")).startswith("quiz_q_")]
            self.assertEqual(len(q_cards), 20)
            self.assertEqual([c.visible for c in q_cards].count(True), 1)
            self.assertTrue(q_cards[0].visible)
            self.assertFalse(q_cards[1].visible)

            next_btns = find_buttons(page.controls[1], "Selanjutnya")
            prev_btns = find_buttons(page.controls[1], "Sebelumnya")
            self.assertTrue(next_btns and prev_btns)
            self.assertTrue(prev_btns[0].disabled)
            next_btns[0].on_click(DummyEvent(next_btns[0]))
            self.assertFalse(q_cards[0].visible)
            self.assertTrue(q_cards[1].visible)
            self.assertFalse(prev_btns[0].disabled)
            prev_btns[0].on_click(DummyEvent(prev_btns[0]))
            self.assertTrue(q_cards[0].visible)
            self.assertFalse(q_cards[1].visible)

            hud_boxes = [c for c in walk_controls(hud) if isinstance(c, ft.Container) and getattr(c, "tooltip", "") and str(c.tooltip).startswith("Soal ")]
            self.assertEqual(len(hud_boxes), 20)
            self.assertEqual(hud_boxes[0].bgcolor, YELLOW)
            self.assertEqual(hud_boxes[1].bgcolor, YELLOW)

            rgs = [c for c in walk_controls(page.controls[1]) if isinstance(c, ft.RadioGroup)]
            rgs[0].value = str(page._ug_quiz_questions[0]["answer"])
            rgs[0].on_change(DummyEvent(rgs[0]))
            self.assertEqual(hud_boxes[0].bgcolor, GREEN)
            self.assertEqual(hud_boxes[1].bgcolor, YELLOW)

            # 3. Uji waktu tambahan +5 menit (300 detik) saat web mengalami error / reload
            new_rem = page._ug_quiz_add_error_bonus()
            self.assertGreater(new_rem, 600)
            hud_texts_after_bonus = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(hud) if isinstance(c, ft.Text))
            self.assertIn("15:00", hud_texts_after_bonus)

            # 4. Jawab semua soal, periksa jawaban -> pastikan semua soal tampil beserta Kunci Jawaban & Penjelasan dan Pop-up Nilai muncul
            for idx_q, rg in enumerate(rgs):
                rg.value = str(page._ug_quiz_questions[idx_q]["answer"])
                rg.on_change(DummyEvent(rg))
            self.assertTrue(all(b.bgcolor == GREEN for b in hud_boxes))

            check_btns = find_buttons(page.controls[1], "Periksa jawaban")
            check_btns[0].on_click(DummyEvent(check_btns[0]))
            self.assertTrue(all(c.visible for c in q_cards))

            self.assertIsNotNone(page.dialog)
            self.assertTrue(page.dialog.open)
            dlg_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(page.dialog) if isinstance(c, ft.Text))
            self.assertIn("Quiz Selesai", dlg_texts)
            self.assertIn("100%", dlg_texts)

            page_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(page.controls[1]) if isinstance(c, ft.Text))
            self.assertIn("Kunci Jawaban:", page_texts)
            self.assertIn("Penjelasan:", page_texts)

            # 5. Uji navigasi pembahasan per soal pasca-submit (Lihat Kunci Jawaban & Penjelasan + toggle Tampilan Per Soal / Tampilkan Semua)
            ans_key_btns = find_buttons(page.dialog, "Lihat Kunci Jawaban")
            self.assertTrue(ans_key_btns)
            ans_key_btns[0].on_click(DummyEvent(ans_key_btns[0]))
            self.assertFalse(page.dialog.open)
            self.assertEqual([c.visible for c in q_cards].count(True), 1)
            self.assertTrue(q_cards[0].visible)
            next_btns = find_buttons(page.controls[1], "Selanjutnya")
            next_btns[0].on_click(DummyEvent(next_btns[0]))
            self.assertTrue(q_cards[1].visible)
            show_all_btns = find_buttons(page.controls[1], "Tampilkan Semua")
            self.assertTrue(show_all_btns)
            show_all_btns[0].on_click(DummyEvent(show_all_btns[0]))
            self.assertTrue(all(c.visible for c in q_cards))
        finally:
            main.run_pending = orig_run_pending

    def test_T82_beranda_c_dan_jquery_serta_prominensi_quiz_mobile_hud(self):
        """Uji kartu bahasa C & jQuery di Beranda (tanpa double-trigger), prominensi tombol quiz, dan HUD ringkas di mobile."""
        from views.home import COURSES

        course_names = [c[0] for c in COURSES]
        self.assertIn("C", course_names)
        self.assertIn("jQuery", course_names)

        orig_run_pending = main.run_pending
        main.run_pending = lambda p: None
        try:
            page = FakePage(width=1280)
            main.main(page)
            c_btns = find_buttons(page.controls[1], "Pelajari C")
            self.assertTrue(c_btns)
            c_btns[0].on_click(DummyEvent(c_btns[0]))
            lesson_texts = " ".join(str(getattr(c, "value", "") or "") for c in walk_controls(page.controls[1]) if isinstance(c, ft.Text))
            self.assertIn("Tutorial C", lesson_texts)

            # Uji mobile quiz HUD default ringkas & prominensi tombol Periksa jawaban (sekunder di soal 1 -> utama di soal 20)
            page.width = 480
            ex_btns = [m for m in getattr(page.appbar.actions[-1], "items", []) if getattr(m, "text", "") == "Latihan"]
            if ex_btns:
                ex_btns[0].on_click(DummyEvent(ex_btns[0]))
            else:
                page.width = 1280
                page.on_resize(DummyEvent())
                find_buttons(page.appbar, "Latihan")[0].on_click(DummyEvent())
                page.width = 480
                page.on_resize(DummyEvent())

            start_btns = find_buttons(page.controls[1], "Mulai quiz")
            start_btns[0].on_click(DummyEvent(start_btns[0]))
            huds = [c for c in page.overlay if getattr(c, "data", None) == "ug_quiz_hud"]
            self.assertEqual(len(huds), 1)
            self.assertFalse(huds[0].content.controls[1].visible)

            check_btn = find_buttons(page.controls[1], "Periksa jawaban")[0]
            self.assertEqual(check_btn.bgcolor, ft.colors.SURFACE)
            hud_boxes = [c for c in walk_controls(huds[0]) if isinstance(c, ft.Container) and str(getattr(c, "tooltip", "")).startswith("Soal ")]
            hud_boxes[19].on_click(DummyEvent(hud_boxes[19]))
            self.assertEqual(check_btn.bgcolor, ft.colors.PRIMARY)
        finally:
            main.run_pending = orig_run_pending

    def test_T82_reset_password_email_langsung_5_menit(self):
        """Uji fitur reset password langsung ke email user dengan batas waktu 5 menit, tautan /api/reset-password, dan dialog UI."""
        import re
        from services import sessions

        orig_run_pending = main.run_pending
        orig_send = auth._send_email_to_support
        sent_emails = []
        main.run_pending = lambda page: [fn() for fn in getattr(page, "_ug_pending", [])]

        def fake_send(subject, body, reply_to="", to_email="", html_body="", approve_url=""):
            sent_emails.append({
                "subject": subject,
                "body": body,
                "to_email": to_email,
                "html_body": html_body,
            })
            return True, "smtp"

        auth._send_email_to_support = fake_send
        try:
            # 1. Daftar mahasiswa dengan email aktif dan buat sesi aktif
            ok_reg, msg_reg = auth.register(
                "50429001",
                "LamaAman123",
                "LamaAman123",
                npm="50429001",
                full_name="Dewi Lestari",
                require_identity=True,
                email="dewi@student.gunadarma.ac.id",
            )
            self.assertTrue(ok_reg, msg_reg)
            ok_l, _, user_obj = auth.login(
                "50429001", "LamaAman123", expected_role="mahasiswa", npm="50429001", full_name="Dewi Lestari"
            )
            self.assertTrue(ok_l)
            sess_tok = sessions.create(user_obj)
            self.assertIsNotNone(sessions.restore(sess_tok))

            # 2. Ajukan reset password dengan email terdaftar -> email langsung dikirim ke user (berlaku 5 menit)
            t0 = 1_700_100_000.0
            ok_req, msg_req, rec = auth.request_password_reset(
                role="mahasiswa",
                identifier="50429001",
                full_name="Dewi Lestari",
                email="dewi@student.gunadarma.ac.id",
                now=t0,
            )
            self.assertTrue(ok_req, msg_req)
            self.assertTrue(rec.get("auto_sent"))
            self.assertTrue(rec.get("user_email_sent"))
            self.assertEqual(rec["expires_in_minutes"], 5)
            self.assertEqual(rec["expires_at"], t0 + 300)
            self.assertIn("5 menit", msg_req)
            self.assertEqual(len(sent_emails), 1)
            self.assertEqual(sent_emails[0]["to_email"], "dewi@student.gunadarma.ac.id")
            self.assertIn("5 Menit", sent_emails[0]["subject"])
            self.assertIn("/api/reset-password?", sent_emails[0]["body"])

            m_tok = re.search(r"Kode Reset\s*:\s*(\S+)", sent_emails[0]["body"])
            self.assertIsNotNone(m_tok)
            reset_tok = m_tok.group(1)

            # Password lama masih tetap valid sebelum reset diselesaikan (mencegah DoS takeover)
            self.assertTrue(
                auth.login("50429001", "LamaAman123", expected_role="mahasiswa", npm="50429001", full_name="Dewi Lestari", now=t0 + 60)[0]
            )

            # 3. Cek tautan web /api/reset-password: valid dalam 5 menit, ditolak setelah 5 menit (+301s)
            st_exp, html_exp = main.handle_reset_password_html("50429001", reset_tok, is_post=False, now=t0 + 301)
            self.assertEqual(st_exp, 400)
            self.assertIn("5 menit", html_exp)

            st_get, html_get = main.handle_reset_password_html("50429001", reset_tok, is_post=False, now=t0 + 120)
            self.assertEqual(st_get, 200)
            self.assertIn("Reset Password (5 Menit)", html_get)

            # 4. Submit password baru melalui endpoint web sebelum 5 menit berakhir
            st_post, html_post = main.handle_reset_password_html(
                "50429001", reset_tok, "BaruAman456", "BaruAman456", is_post=True, now=t0 + 180
            )
            self.assertEqual(st_post, 200)
            self.assertIn("Password Berhasil Direset", html_post)

            # Sesi lama dicabut dan token tidak bisa dipakai ulang
            self.assertIsNone(sessions.restore(sess_tok))
            st_reuse, _ = main.handle_reset_password_html("50429001", reset_tok, is_post=False, now=t0 + 190)
            self.assertEqual(st_reuse, 400)

            # Login dengan password baru berhasil
            self.assertTrue(
                auth.login("50429001", "BaruAman456", expected_role="mahasiswa", npm="50429001", full_name="Dewi Lestari", now=t0 + 500)[0]
            )

            # 5. Uji tombol "Punya kode reset (5 menit)?" di halaman Login UI
            page = FakePage(width=1280)
            main.main(page)
            find_buttons(page.appbar, "Masuk")[0].on_click(DummyEvent())
            redeem_btns = find_buttons(page.controls[1], "Punya kode reset")
            self.assertTrue(redeem_btns)
            redeem_btns[0].on_click(DummyEvent(redeem_btns[0]))
            self.assertIsNotNone(page.dialog)
            self.assertTrue(page.dialog.open)
            self.assertIn("5 Menit", page.dialog.title.value)
        finally:
            auth._send_email_to_support = orig_send
            main.run_pending = orig_run_pending


if __name__ == "__main__":
    unittest.main(verbosity=2)
