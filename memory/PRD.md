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

## Backlog
- P1: Penanda "(perlu verifikasi)" otomatis pada referensi AI; template alternatif; impor CPL dari Excel
- P2: Penyimpanan referensi tugas AI ke tasks set; toast tidak menutupi panel; judul mobile ellipsis; aksesibilitas DialogTitle pada drawer
