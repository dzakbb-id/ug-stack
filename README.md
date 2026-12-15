# UG-Stack (FastAPI + Jinja2 + HTMX + PWA)

Platform pembelajaran pemrograman Universitas Gunadarma: cepat, ringan, tanpa build step (`zero-build`), stabil di Vercel/Render, responsif untuk desktop & mobile, serta siap dipasang sebagai **PWA / Android TWA APK**.

## Menjalankan (Web & PWA)
```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8550   # buka http://127.0.0.1:8550
```
Atau langsung `python main.py`. Mahasiswa dapat mendaftar sendiri lewat `/register` (dengan verifikasi identitas + email untuk OTP 6 digit reset password).

## Menjalankan Versi Konsol (CLI)
```bash
python cli.py
```

## Arsitektur & Rute Utama
- `main.py`: Entrypoint `app = FastAPI(...)` untuk Vercel/Uvicorn, mounting `/static`, `/manifest.json`, `/sw.js`, dan middleware sesi HTTP-only cookie + bahasa (`id`/`en`/`ja`) + tema (`light`/`dark`).
- `routes/`: Router modular FastAPI (`public.py`, `learn.py`, `quiz.py`, `tryit.py`, `auth.py`, `dashboard.py`, `admin.py`, `chat.py`).
- `services/`: Seluruh logika bisnis bersama Web & CLI (auth + OTP 6 digit, admin_code HMAC 60 detik, custom `algorithms.py`, sandbox `simulator.py`, modul CRUD, progress, quiz/sertifikat, laporan, chat CS bot, PostgreSQL Neon/JSON `storage.py`).
- `templates/` & `static/`: Template Jinja2 + HTMX partials, `static/css/app.css` (Alabaster Light & Obsidian Dark), `static/js/app.js`, serta `manifest.json` + `sw.js`.

## Fitur Utama
- **Beranda (`/`)**, **Tutorial (`/tutorials`, `/lesson/{lang}/{idx}`)**, **Referensi (`/references/{lang}`)** dengan filter real-time HTMX & panel web asinkron (Wikipedia, MDN, Stack Overflow, DEV Community, GitHub).
- **Single-Card Quiz Workspace (`/exercises`, `/quiz/{lang}`)**: Level `Beginner`/`Intermediate`/`Professional`, timer 10 menit + `+5 Menit` recovery, HUD 20 soal, skor instan + kunci jawaban & penjelasan.
- **Simulator Kode & Algoritma (`/tryit`)**: Sandbox eksekusi aman & visualisasi `binary_search`, `linear_search`, `insertion_sort`, `merge_sort`.
- **Sertifikat (`/certificates`, `/certificate/{lang}`)**: Kode verifikasi 10 karakter + verifikasi publik HTMX.
- **Autentikasi & Reset Password (`/login`, `/register`, `/forgot-password`)**: Cookie HTTP-only + OTP 6 digit via SMTP (SSL 465 / STARTTLS 587).
- **Ruang Admin Tersembunyi (`/ruang-admin`)**: Login kode berputar 60 detik dari `tools/admin_code.py` atau `tools/admin_generator.html`.
- **Dasbor (`/dashboard`) & Panel Admin (`/admin`)**: CRUD modul, foto profil, 7 tab admin (Ringkasan, Laporan, Pengguna & SMTP, Buat Akun/CSV, Soal Kustom, Log Aktivitas, Backup/Restore).

## Pengujian Otomatis
```bash
python -m unittest discover -s tests -v
```

## Memasang sebagai PWA / Android APK (TWA)
- Buka aplikasi dari Chrome Android / desktop lalu pilih **Install App / Tambahkan ke Layar Utama** (`manifest.json` + `sw.js`).
- Untuk membungkus URL PWA menjadi berkas `.apk`, jalankan workflow `.github/workflows/build-apk.yml` (**Build APK via Bubblewrap TWA**) di GitHub Actions dan masukkan URL HTTPS aplikasi Anda.
