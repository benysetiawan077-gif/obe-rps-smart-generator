"""Ekspor Excel: setiap bagian utama RPS pada lembar terpisah."""
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from rps_schema import LEARNING_KEYS, LEVELS

MAROON = "7F0020"
thin = Side(style="thin", color="666666")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD = PatternFill("solid", fgColor="D9D9D9")


def _sheet(wb, title, heading, headers, rows, widths):
    ws = wb.create_sheet(title)
    ws.cell(row=1, column=1, value=heading).font = Font(bold=True, color=MAROON, size=12, name="Cambria")
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=3, column=c, value=h)
        cell.font = Font(bold=True, name="Cambria", size=9); cell.fill = HEAD; cell.border = BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, row in enumerate(rows, 4):
        for c, v in enumerate(row, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = Font(name="Cambria", size=9); cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(row=3, column=c).column_letter].width = w
    ws.freeze_panes = "A4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.print_title_rows = "3:3"
    return ws


def build_xlsx(rps: dict) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    i = rps.get("identity", {})
    _sheet(wb, "A. Identitas", "A. IDENTITAS MATA KULIAH", ["Komponen", "Isi"], [
        ("Perguruan Tinggi", i.get("institution")), ("Fakultas/UPPS", i.get("faculty")), ("Program Studi", i.get("study_program")),
        ("Jenjang", LEVELS.get(i.get("level"), i.get("level"))), ("Kurikulum", i.get("curriculum")), ("Mata Kuliah", i.get("course_name")),
        ("Kode MK", i.get("course_code")), ("Rumpun MK", i.get("course_group")), ("SKS Teori", i.get("sks_t")), ("SKS Praktik", i.get("sks_p")),
        ("Semester", i.get("semester")), ("Tahun Akademik", i.get("academic_year")), ("Tanggal Penyusunan", i.get("compile_date")),
        ("Bahasa", i.get("language")), ("Moda", i.get("mode")), ("Kode Dokumen", i.get("document_code")),
        ("Deskripsi", rps.get("description")),
    ], [28, 100])
    rows = [("CPL", c.get("code"), c.get("description"), "") for c in rps.get("cpl", [])]
    rows += [("CPMK", c.get("code"), c.get("description"), ", ".join(c.get("cpl_codes", []))) for c in rps.get("cpmk", [])]
    rows += [("Sub-CPMK", c.get("code"), c.get("description"), c.get("cpmk_code")) for c in rps.get("sub_cpmk", [])]
    _sheet(wb, "C. Capaian", "C. CAPAIAN PEMBELAJARAN (CPL – CPMK – SUB-CPMK)", ["Jenis", "Kode", "Rumusan", "Terpetakan ke"], rows, [12, 16, 90, 22])
    cpl = rps.get("cpl", [])
    mrows = []
    for c in rps.get("cpmk", []):
        mrows.append([c.get("code")] + ["✓" if x.get("code") in c.get("cpl_codes", []) else "" for x in cpl])
        for s in [s for s in rps.get("sub_cpmk", []) if s.get("cpmk_code") == c.get("code")]:
            mrows.append([s.get("code")] + ["✓" if x.get("code") in c.get("cpl_codes", []) else "" for x in cpl])
    _sheet(wb, "C. Matriks", "PEMETAAN CPL – CPMK – SUB-CPMK", ["CPMK / Sub-CPMK"] + [x.get("code") for x in cpl], mrows, [22] + [12] * len(cpl))
    _sheet(wb, "E. Bahan Kajian", "E. BAHAN KAJIAN / MATERI PEMBELAJARAN", ["No", "Bahan Kajian / Pokok Bahasan", "Uraian / Ruang Lingkup Materi"],
           [(n + 1, m.get("topic"), m.get("scope")) for n, m in enumerate(rps.get("materials", []))], [6, 40, 90])
    keys = ["week", "sub_cpmk", "material", "method", "activity", "time_allocation", "assessment", "weight", "reference", "component"]
    _sheet(wb, "H. Rencana", "H. RENCANA PEMBELAJARAN SEMESTER",
           ["Minggu ke-", "Sub-CPMK (target kemampuan)", "Materi / Bahan Kajian", "Metode / Bentuk Pembelajaran", "Pengalaman Belajar / Aktivitas Mahasiswa", "Alokasi Waktu", "Penilaian: Teknik & Kriteria", "Bobot (%)", "Referensi", "Komponen Penilaian"],
           [[w.get(k) for k in keys] for w in rps.get("weekly_plan", [])], [8, 30, 30, 24, 34, 18, 30, 9, 20, 22])
    _sheet(wb, "I. Penilaian", "I. RANCANGAN PENILAIAN / ASESMEN", ["Komponen Penilaian", "Teknik / Instrumen", "Indikator / Kriteria", "Bobot (%)"],
           [[a.get(k) for k in ["component", "technique", "indicator", "weight"]] for a in rps.get("assessment_plan", [])], [28, 30, 60, 10])
    _sheet(wb, "J. Rubrik", "J. RUBRIK PENILAIAN", ["Aspek yang Dinilai", "Sangat Baik", "Baik", "Cukup", "Perlu Perbaikan", "Bobot (%)"],
           [[r.get(k) for k in ["aspect", "very_good", "good", "fair", "needs_improvement", "weight"]] for r in rps.get("rubric", [])], [24, 32, 32, 32, 32, 10])
    le = rps.get("learning_experience") or {}
    _sheet(wb, "K. Pengalaman", "K. PENGALAMAN BELAJAR, MEDIA, DAN SUMBER PEMBELAJARAN", ["Komponen", "Uraian"], [(lab, le.get(k)) for k, lab in LEARNING_KEYS], [40, 100])
    refs = rps.get("references") or {}
    main, sup = refs.get("main", []), refs.get("supporting", [])
    _sheet(wb, "L. Referensi", "L. DAFTAR REFERENSI", ["No.", "Referensi Utama / Wajib", "Referensi Pendukung"],
           [(k + 1, main[k] if k < len(main) else "", sup[k] if k < len(sup) else "") for k in range(max(len(main), len(sup)))], [6, 70, 70])
    for key, label in (("exam_uts", "O. UTS"), ("exam_uas", "P. UAS")):
        qs = (rps.get(key) or {}).get("questions", [])
        _sheet(wb, label, f"{label} — NASKAH SOAL, KUNCI, DAN RUBRIK", ["No.", "Rumusan Soal", "CPMK / Sub-CPMK yang Diukur", "Bobot", "Pokok Jawaban / Indikator Jawaban", "Kriteria / Rubrik Penilaian", "Skor Maksimal"],
               [(n + 1, q.get("question"), q.get("cpmk"), q.get("weight"), q.get("answer_key"), q.get("rubric"), q.get("max_score")) for n, q in enumerate(qs)], [6, 50, 22, 8, 50, 40, 10])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
