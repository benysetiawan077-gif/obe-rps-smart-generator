# PRD — OBE-RPS SMART GENERATOR

## Original problem statement (ringkas)
Aplikasi web untuk dosen Indonesia menyusun, mengembangkan, mengelola, dan mengevaluasi RPS berbasis OBE dengan Google Gemini AI. Dokumen wajib mengikuti template "Template_RPS_Lengkap_dengan_Naskah_Soal_UTS_UAS.docx" (bagian A–P). Jenjang S1/S2/S3 memengaruhi kedalaman substansi. Ekspor DOCX/PDF/XLSX dengan ketepatan format. UI Bahasa Indonesia, warna maroon/emas/putih/abu-abu muda, responsif.

## User choices
- Gemini: API Key milik user (GEMINI_API_KEY di env; admin dapat menimpa kunci & model di Pengaturan Sistem)
- Model: disesuaikan (default gemini-3-flash-preview, cadangan otomatis gemini-3.1-flash-lite saat kuota harian habis)
- Login: Emergent-managed Google Sign-In (Clerk)
- Admin: benysetiawan077@gmail.com (ADMIN_EMAIL)

## Architecture
- Backend FastAPI (`/app/backend`): server.py (routes), core.py (DB, roles, settings), ai_service.py (prompt akademik per bagian, job latar belakang, retry/kuota/fallback, normalisasi bobot 100%, pemeriksaan kualitas), export_docx.py (mengisi template asli `assets/rps_template.docx`), export_html.py (pratinjau & PDF WeasyPrint, font Caladea ≈ Cambria), export_xlsx.py, storage.py (Emergent Object Storage untuk logo)
- MongoDB collections: users, profiles, rps, rps_versions, ai_jobs, ai_generations, master, files, settings, export_logs
- Frontend React + shadcn: Dashboard, Wizard Buat RPS, Editor A–P, Arsip, Data Akademik, Alat AI, Profil, Pengaturan Sistem (admin)

## Implemented (2026-12-05)
- Editor A–P lengkap; tabel H (jumlah pertemuan fleksibel, default 16, alokasi TM/PT/BM dari SKS), I/J/O/P dengan indikator total bobot 100%
- AI per bagian + "Susun Seluruh RPS", regenerasi per soal, analisis CPL, pemeriksaan kualitas (aturan + AI)
- Riwayat versi otomatis sebelum perubahan AI + simpan versi manual + pulihkan
- Ekspor DOCX (template asli, header tabel berulang, nomor halaman), PDF, XLSX; pratinjau A4
- Data master (PT/prodi, profil lulusan, CPL, MK, dosen, referensi, tahun akademik), duplikasi RPS, arsip (soft delete)
- Admin: API key/model/fallback/temperature/kuota/retry, konversi SKS, daftar regulasi, pengguna & peran

## Iterasi 2 (2026-12-07)
- Sub-CPMK di Rencana Mingguan (H) dipilih dari daftar (kode tersimpan di `sub_cpmk_codes`, teks otomatis); CPMK/Sub-CPMK soal UTS/UAS dipilih dari daftar (`cpmk_codes`)
- Kolom internal "Komponen Penilaian" per minggu + panel Sinkronisasi Bobot H↔I (tetapkan otomatis, I mengikuti H, H mengikuti I)
- Indikator cakupan: Sub-CPMK belum terjadwal, CPMK belum diukur ujian; aturan baru di pemeriksaan kualitas
- AI: rencana mingguan mengembalikan kode Sub-CPMK & komponen, bobot disesuaikan ke target I; rancangan penilaian mengikuti jumlah bobot H

## Iterasi 3 (2026-12-07) — Perbaikan AI gagal
- Penyebab: model utama gemini-3-flash-preview kena batas harian free tier (20/hari) + 503 "high demand" dari Google
- Perbaikan: rantai model otomatis [model utama, cadangan, daftar model], model yang kuota hariannya habis dilewati sampai hari berganti (UTC), pesan galat spesifik, model yang dipakai dicatat di job; kuota/retry admin dibatasi minimal

## Iterasi 4 (2026-12-07)
- Bagian L (Daftar Referensi) dihapus dari editor, DOCX, PDF/pratinjau; referensi cukup di F (huruf M–P tetap)
- AI Provider Manager (`ai_service.call_ai`): Gemini (utama) → Groq (openai/gpt-oss-120b) → OpenRouter (openrouter/free); berurutan, cooldown per provider (60 dtk / sampai tengah malam UTC untuk kuota harian), kembali ke Gemini setelah pulih; hanya model free (OpenRouter wajib :free)
- Admin: kartu "Penyedia AI & Fallback Otomatis" (aktif/nonaktif, prioritas, model, API key, uji per provider, status)
- Kunci: GROQ_API_KEY, OPENROUTER_API_KEY di env (opsional ditimpa dari admin)

## Iterasi 5 (2026-12-07) — Rebranding
- Semua teks UI dosen memakai "Asisten AI / AI RPS Assistant / Generator Cerdas"; nama provider/model hanya di /admin
- /api/me, /api/ai/jobs/{id}, kuota: model disembunyikan untuk non-admin; pesan error AI generik (detail hanya di log)
- Metadata DOCX: author "OBE-RPS SMART GENERATOR", title "RPS <mata kuliah>"
- Halaman publik /privasi (menyebut Gemini, Groq, OpenRouter secara transparan), tautan di footer landing

## Iterasi 6 (2026-12-07) — Multi-institusi & manajemen pengguna
- Login Clerk: email+password dan Google. Peran: super_admin > admin > dosen > pendaftar (default)
- Migrasi startup `multi_institution_v1`: admin di ADMIN_EMAIL → super_admin, dosen lama → pendaftar (verifikasi ulang)
- `registration.py`: pendaftaran (+ ajukan institusi baru dengan logo), dedup nama/website, verifikasi admin (setujui/tolak + alasan), edit & gabungkan institusi, aktivasi otomatis saat dosen + institusi disetujui; email via Emergent managed Resend (`emailer.py`)
- Pendaftar hanya melihat halaman Pendaftaran; halaman /verifikasi (admin & super admin); Pengaturan Sistem khusus super admin
- RPS baru mengambil nama/logo/alamat institusi + fakultas/prodi dari profil (snapshot; dokumen lama tidak berubah); alamat tampil di kop Word/PDF

## Iterasi 7 (2026-12-07) — Nawaku
- Provider `nawaku` (OpenAI-compatible, berbayar) urutan 2: Gemini → Nawaku → Groq → OpenRouter
- Env: NAWAKU_API_KEY, NAWAKU_BASE_URL (bisa ditimpa di admin); Model ID dipilih admin (default diset: openai/gpt-5-mini)
- Status "Base URL/Model ID belum diisi" bila belum lengkap; tombol Uji per provider

## Backlog
- P1 (admin): nonaktifkan akun, kuota per dosen, pemakaian AI per dosen, log aktivitas, batasi domain email
- P1: Penanda "(perlu verifikasi)" otomatis pada referensi AI; template alternatif; impor CPL dari Excel
- P2: Penyimpanan referensi tugas AI ke tasks set; toast tidak menutupi panel; judul mobile ellipsis; aksesibilitas DialogTitle pada drawer
