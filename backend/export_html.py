"""Render HTML (pratinjau & PDF) yang mereplikasi tata letak template RPS."""
import base64
import html
from pathlib import Path

from rps_schema import LEARNING_KEYS, LEVELS, SIGNERS_B, SIGNERS_N, SIGNERS_EXAM

FONT_DIR = Path(__file__).parent / "assets" / "fonts"


def e(v) -> str:
    return html.escape("" if v is None else str(v)).replace("\n", "<br/>")


def ph(v, placeholder="[........]") -> str:
    return e(v) if (v not in (None, "") and str(v).strip()) else f'<span class="ph">{e(placeholder)}</span>'


def colgroup(widths):
    tot = sum(widths)
    return "<colgroup>" + "".join(f'<col style="width:{w * 100 / tot:.2f}%"/>' for w in widths) + "</colgroup>"


def th(text, extra=""):
    return f'<th {extra}>{text}</th>'


def numbered(items):
    items = [x for x in items if str(x).strip()]
    return "<br/>".join(f"{n + 1}. {e(x)}" for n, x in enumerate(items))


def sign_block(sig, dotted="........................"):
    return (f"Nama: {e(sig.get('name')) or dotted}<br/>NIP/NIDN: {e(sig.get('id_number')) or '................'}<br/>"
            f"Tanda tangan:<br/><br/><br/>Tanggal: {e(sig.get('date')) or '........'}")


CSS = """
@font-face { font-family: 'RPSDoc'; src: url('file://{font}/Caladea-Regular.ttf'); }
@font-face { font-family: 'RPSDoc'; font-weight: bold; src: url('file://{font}/Caladea-Bold.ttf'); }
@font-face { font-family: 'RPSDoc'; font-style: italic; src: url('file://{font}/Caladea-Italic.ttf'); }
@page { size: A4 portrait; margin: 1.25cm 1.25cm 1.6cm 1.25cm;
  @bottom-left { content: "{footer}  |  Halaman " counter(page) " dari " counter(pages); font-family: 'RPSDoc', Cambria, Georgia, serif; font-size: 7pt; color: #555; } }
* { box-sizing: border-box; }
body { font-family: Cambria, 'RPSDoc', Caladea, Georgia, serif; font-size: 7pt; color: #000; margin: 0; }
.page { background: #fff; }
.screen .page { width: 21cm; min-height: 29.7cm; margin: 0 auto; padding: 1.25cm; box-shadow: 0 6px 30px rgba(0,0,0,.18); }
.screen { background: #e9e9ec; padding: 24px 0; }
h2 { color: #7F0020; font-size: 9pt; font-weight: bold; margin: 5pt 0 2pt; page-break-after: avoid; }
h3 { font-size: 8pt; font-weight: bold; margin: 6pt 0 2pt; color: #000; page-break-after: avoid; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; margin: 0 0 4pt; }
td, th { border: 0.75pt solid #666; padding: 2pt 3pt; vertical-align: middle; word-wrap: break-word; overflow-wrap: anywhere; }
th { background: #D9D9D9; font-weight: bold; text-align: center; }
thead { display: table-header-group; }
tr { page-break-inside: auto; }
.c { text-align: center; } .b { font-weight: bold; }
.logo { background: #E9EDF3; text-align: center; font-weight: bold; font-size: 11pt; }
.logo img { max-width: 1.9cm; max-height: 2.2cm; }
.kop { background: #D9D9D9; text-align: center; font-weight: bold; font-size: 10pt; }
.title { background: #D9D9D9; text-align: center; font-weight: bold; font-size: 11pt; }
.ph { color: #777; }
.s6 td, .s6 th { font-size: 6pt; } .s65 td, .s65 th { font-size: 6.5pt; } .s75 td, .s75 th { font-size: 7.5pt; }
.note { font-size: 6.5pt; margin: 1pt 0 4pt; }
.notes p { margin: 1pt 0; font-size: 7pt; }
.nested { margin: 3pt 0 0; } .nested td, .nested th { font-size: 6.5pt; }
.pb { page-break-before: always; }
"""


def build_html(rps: dict, logo_bytes: bytes | None = None, logo_type: str = "image/png", screen=False) -> str:
    i = rps.get("identity", {})
    level = LEVELS.get(i.get("level"), i.get("level", ""))
    logo = (f'<img src="data:{logo_type};base64,{base64.b64encode(logo_bytes).decode()}"/>' if logo_bytes else "LOGO<br/><br/>[LOGO PT]")
    prodi = ("PROGRAM STUDI " + e(i["study_program"]).upper() + (f" ({e(level)})" if level else "")) if i.get("study_program") else "[PROGRAM STUDI]"
    H = []
    H.append(f'<table>{colgroup([1304, 7427, 1701])}<tr><td rowspan="2" class="logo">{logo}</td>'
             f'<td colspan="2" class="kop">{e((i.get("institution") or "[NAMA PERGURUAN TINGGI]").upper())}<br/>{e((i.get("faculty") or "[FAKULTAS / PROGRAM PASCASARJANA]").upper())}<br/>{prodi}</td></tr>'
             f'<tr><td class="title">RENCANA PEMBELAJARAN SEMESTER (RPS)</td><td class="c b" style="font-size:7pt">KODE DOKUMEN<br/>{ph(i.get("document_code"), "[................]")}</td></tr></table>')

    H.append("<h2>A. IDENTITAS MATA KULIAH</h2>")
    prereq = ", ".join(rps.get("prerequisite_courses") or []) or "-"
    H.append(f'<table class="s65">{colgroup([2324, 1191, 1757, 1531, 1134, 2494])}<tr>' + "".join(th(x) for x in ["Mata Kuliah (MK)", "Kode MK", "Rumpun MK", "Bobot (SKS)", "Semester", "Tanggal Penyusunan"]) + "</tr>"
             f'<tr><td>{ph(i.get("course_name"))}</td><td class="c">{ph(i.get("course_code"))}</td><td class="c">{ph(i.get("course_group"))}</td><td class="c">T: {e(i.get("sks_t"))}&nbsp; P: {e(i.get("sks_p"))}</td><td class="c">{ph(i.get("semester"))}</td><td class="c">{ph(i.get("compile_date"))}</td></tr>'
             f'<tr><td>Program Studi: {e(i.get("study_program"))}</td><td>Fakultas/UPPS: {e(i.get("faculty"))}</td><td>Tahun Akademik: {e(i.get("academic_year"))}</td><td>Prasyarat: {e(prereq)}</td><td>Bahasa: {e(i.get("language"))}</td><td>Moda: {e(i.get("mode"))}</td></tr></table>')

    def sign_table(signers, labels, data, widths, cls, dotted):
        return (f'<table class="{cls}">{colgroup(widths)}<tr>' + "".join(th(e(labels.get(s["key"], s["label"]))) for s in signers) + "</tr><tr>"
                + "".join(f'<td style="vertical-align:top">{sign_block((data or {}).get(s["key"], {}), dotted)}</td>' for s in signers) + "</tr></table>")

    H.append("<h2>B. OTORISASI / PENGESAHAN</h2>")
    H.append(sign_table(SIGNERS_B, rps.get("authorization_labels") or {}, rps.get("authorization"), [3515, 3515, 3402], "", "........................"))

    H.append("<h2>C. CAPAIAN PEMBELAJARAN</h2>")
    cpl = rps.get("cpl") or [{}]
    cpmk = rps.get("cpmk") or [{}]
    rows = []
    rows.append(f'<tr>{th("CAPAIAN<br/>PEMBELAJARAN")}{th("CPL PROGRAM STUDI YANG DIBEBANKAN PADA MATA KULIAH")}</tr>')
    for c in cpl:
        rows.append(f'<tr><td class="b">Kode CPL: {ph(c.get("code"), "[....]")}</td><td style="font-size:7.5pt">{ph(c.get("description"), "[Rumusan CPL Program Studi yang dibebankan pada mata kuliah]")}</td></tr>')
    rows.append(f'<tr>{th("CAPAIAN PEMBELAJARAN MATA KULIAH (CPMK)", "colspan=2")}</tr>')
    for n, c in enumerate(cpmk):
        rows.append(f'<tr><td class="b">{ph(c.get("code"), f"CPMK-{n + 1}")}</td><td style="font-size:7.5pt">{ph(c.get("description"), "[Rumusan kemampuan spesifik yang diturunkan dari CPL]")}</td></tr>')
    rows.append(f'<tr>{th("PEMETAAN CPL – CPMK – SUB-CPMK", "colspan=2")}</tr>')
    rows.append(f'<tr><td class="b">CPL / CPMK</td><td>{mapping_html(rps)}</td></tr>')
    H.append(f'<table>{colgroup([1757, 8674])}{"".join(rows)}</table>')

    H.append("<h2>D. DESKRIPSI SINGKAT MATA KULIAH</h2>")
    H.append(f'<table>{colgroup([10431])}<tr>{th("Deskripsi Mata Kuliah", "style=text-align:left")}</tr><tr><td style="text-align:justify">{ph(rps.get("description"), "[...]")}</td></tr></table>')

    H.append("<h2>E. BAHAN KAJIAN / MATERI PEMBELAJARAN</h2>")
    mats = rps.get("materials") or [{}]
    H.append(f'<table>{colgroup([3402, 7030])}<tr>{th("Bahan Kajian / Pokok Bahasan")}{th("Uraian / Ruang Lingkup Materi")}</tr>'
             + "".join(f'<tr><td>{n + 1}. {e(m.get("topic"))}</td><td>{e(m.get("scope"))}</td></tr>' for n, m in enumerate(mats)) + "</table>")

    refs = rps.get("references") or {}
    H.append("<h2>F. REFERENSI</h2>")
    H.append(f'<table>{colgroup([5216, 5216])}<tr>{th("Referensi Utama")}{th("Referensi Pendukung")}</tr><tr><td style="vertical-align:top">{numbered(refs.get("main", []))}</td><td style="vertical-align:top">{numbered(refs.get("supporting", []))}</td></tr></table>')

    H.append("<h2>G. DOSEN PENGAMPU DAN MATA KULIAH PRASYARAT</h2>")
    H.append(f'<table>{colgroup([5216, 5216])}<tr>{th("Dosen Pengampu / Tim Dosen")}{th("Mata Kuliah Prasyarat")}</tr><tr><td style="vertical-align:top">{numbered(rps.get("lecturers", []))}</td><td style="vertical-align:top">{numbered(rps.get("prerequisite_courses", [])) or "-"}</td></tr></table>')

    H.append('<h2 class="pb">H. RENCANA PEMBELAJARAN SEMESTER</h2>')
    H.append('<p class="note" style="font-size:7pt">Rencana pembelajaran disusun per minggu/pertemuan dengan memperlihatkan keterkaitan Sub-CPMK, materi, metode/bentuk pembelajaran, aktivitas mahasiswa, alokasi waktu, penilaian, bobot, dan referensi.</p>')
    hdr = ["Minggu<br/>ke-", "Sub-CPMK<br/>(target kemampuan)", "Materi / Bahan Kajian", "Metode / Bentuk Pembelajaran", "Pengalaman Belajar / Aktivitas Mahasiswa", "Alokasi Waktu*", "Penilaian: Teknik &amp; Kriteria", "Bobot (%)", "Referensi"]
    keys = ["week", "sub_cpmk", "material", "method", "activity", "time_allocation", "assessment", "weight", "reference"]
    body = "".join("<tr>" + "".join(f'<td{" class=c" if k in ("week", "weight") else ""} style="vertical-align:top">{e(w.get(k))}</td>' for k in keys) + "</tr>" for w in rps.get("weekly_plan", []))
    H.append(f'<table class="s6">{colgroup([567, 1361, 1417, 1361, 1531, 850, 1531, 567, 1247])}<thead><tr style="font-size:6.5pt">' + "".join(f'<th style="font-size:{6 if n == 0 else 6.5}pt;padding:2pt 1pt">{h}</th>' for n, h in enumerate(hdr)) + f"</tr></thead><tbody>{body}</tbody></table>")
    H.append('<p class="note">*Alokasi waktu memuat beban belajar mahasiswa sesuai bobot SKS. Cantumkan rincian tatap muka (TM), penugasan terstruktur (PT), dan belajar mandiri (BM) sesuai rancangan pembelajaran dan ketentuan yang berlaku.</p>')

    H.append("<h2>I. RANCANGAN PENILAIAN / ASESMEN</h2>")
    ap = rps.get("assessment_plan") or []
    total = 0.0
    for a in ap:
        try:
            total += float(str(a.get("weight", "0")).replace("%", "").replace(",", ".") or 0)
        except ValueError:
            pass
    H.append(f'<table class="s65">{colgroup([2381, 2381, 3969, 1701])}<tr>' + "".join(th(x) for x in ["Komponen Penilaian", "Teknik / Instrumen", "Indikator / Kriteria", "Bobot (%)"]) + "</tr>"
             + "".join(f'<tr><td>{e(a.get("component"))}</td><td>{e(a.get("technique"))}</td><td>{e(a.get("indicator"))}</td><td class="c">{e(a.get("weight"))}</td></tr>' for a in ap)
             + f'<tr><td class="b">TOTAL</td><td class="c">-</td><td class="c">-</td><td class="c b">{total:g}</td></tr></table>')

    H.append("<h2>J. RUBRIK PENILAIAN</h2>")
    rk = ["aspect", "very_good", "good", "fair", "needs_improvement", "weight"]
    H.append(f'<table class="s65">{colgroup([1757, 1757, 1757, 1757, 1757, 1644])}<thead><tr>' + "".join(th(x) for x in ["Aspek yang Dinilai", "Sangat Baik", "Baik", "Cukup", "Perlu Perbaikan", "Bobot (%)"]) + "</tr></thead>"
             + "".join("<tr>" + "".join(f'<td{" class=c" if k == "weight" else ""} style="vertical-align:top">{e(r.get(k))}</td>' for k in rk) + "</tr>" for r in rps.get("rubric", [])) + "</table>")

    H.append("<h2>K. PENGALAMAN BELAJAR, MEDIA, DAN SUMBER PEMBELAJARAN</h2>")
    le = rps.get("learning_experience") or {}
    H.append(f'<table>{colgroup([2835, 7597])}<tr>{th("Komponen")}{th("Uraian")}</tr>' + "".join(f"<tr><td>{lab}</td><td>{e(le.get(k))}</td></tr>" for k, lab in LEARNING_KEYS) + "</table>")

    H.append("<h2>L. DAFTAR REFERENSI</h2>")
    main, sup = refs.get("main", []), refs.get("supporting", [])
    H.append(f'<table class="s65">{colgroup([567, 4932, 4932])}<tr>{th("No.")}{th("Referensi Utama / Wajib")}{th("Referensi Pendukung")}</tr>'
             + "".join(f'<tr><td class="c">{k + 1}</td><td>{e(main[k] if k < len(main) else "")}</td><td>{e(sup[k] if k < len(sup) else "")}</td></tr>' for k in range(max(len(main), len(sup), 1))) + "</table>")

    H.append("<h2>M. KETENTUAN PERKULIAHAN</h2>")
    H.append(f'<table>{colgroup([10431])}<tr>{th("Ketentuan", "style=text-align:left")}</tr><tr><td>{numbered(rps.get("course_rules", []))}</td></tr></table>')

    H.append("<h2>N. PENGESAHAN</h2>")
    H.append(sign_table(SIGNERS_N, rps.get("endorsement_labels") or {}, rps.get("endorsement"), [3458, 3458, 3515], "s65", "................"))

    if rps.get("show_notes", True):
        H.append('<div class="notes"><h3>CATATAN / PETUNJUK PENGISIAN</h3>' + "".join(f"<p>• {x}</p>" for x in NOTES) + "</div>")

    for letter, key, label in (("O", "exam_uts", "UTS"), ("P", "exam_uas", "UAS")):
        ex = rps.get(key) or {}
        idn = ex.get("identity") or {}
        title = "NASKAH SOAL UJIAN TENGAH SEMESTER (UTS)" if label == "UTS" else "NASKAH SOAL UJIAN AKHIR SEMESTER (UAS)"
        H.append(f'<h2>{letter}. {title}</h2>')
        idrows = [("Program Studi", i.get("study_program")), ("Mata Kuliah / Kode MK", f"{i.get('course_name') or ''} / {i.get('course_code') or ''}"),
                  ("Semester / Tahun Akademik", f"{i.get('semester') or ''} / {i.get('academic_year') or ''}"), ("Hari / Tanggal", idn.get("date")),
                  ("Waktu / Durasi", idn.get("duration")), ("Sifat Ujian", idn.get("nature")),
                  ("Dosen Pengampu", idn.get("lecturer") or ", ".join(rps.get("lecturers", []))), ("Petunjuk Umum", idn.get("instructions"))]
        H.append(f'<table class="s75">{colgroup([2835, 7597])}<tr>{th("Identitas Ujian")}{th("Keterangan")}</tr>' + "".join(f"<tr><td>{a}</td><td>{e(b)}</td></tr>" for a, b in idrows) + "</table>")
        qs = ex.get("questions") or []
        H.append(f"<h3>NASKAH SOAL {label}</h3>")
        H.append(f'<table>{colgroup([454, 5102, 3572, 1304])}<thead><tr>{th("No.")}{th("Rumusan Soal")}{th("CPMK / Sub-CPMK yang Diukur")}{th("Bobot")}</tr></thead>'
                 + "".join(f'<tr><td class="c" style="vertical-align:top">{n + 1}</td><td style="vertical-align:top">{e(q.get("question"))}</td><td style="vertical-align:top">{e(q.get("cpmk"))}</td><td class="c">{e(q.get("weight"))}</td></tr>' for n, q in enumerate(qs)) + "</table>")
        H.append(f"<h3>KUNCI JAWABAN / PEDOMAN JAWABAN DAN RUBRIK PENILAIAN {label}</h3>")
        H.append(f'<table class="s65">{colgroup([850, 3969, 3969, 1644])}<thead><tr>{th("No. Soal")}{th("Pokok Jawaban / Indikator Jawaban")}{th("Kriteria / Rubrik Penilaian")}{th("Skor Maksimal")}</tr></thead>'
                 + "".join(f'<tr><td class="c" style="vertical-align:top">{n + 1}</td><td style="vertical-align:top">{e(q.get("answer_key"))}</td><td style="vertical-align:top">{e(q.get("rubric"))}</td><td class="c">{e(q.get("max_score"))}</td></tr>' for n, q in enumerate(qs)) + "</table>")

    sig = (rps.get("exam_uts") or {}).get("signatures") or {}
    H.append("<h3>PENGESAHAN NASKAH SOAL</h3>")
    H.append(sign_table(SIGNERS_EXAM, (rps.get("exam_uts") or {}).get("signature_labels") or {}, sig, [5216, 5216], "s75", "........................................"))

    footer = f"{i.get('institution') or '[NAMA PERGURUAN TINGGI]'}  |  RPS {i.get('course_name') or ''}".replace('"', "'")
    css = CSS.replace("{font}", str(FONT_DIR)).replace("{footer}", html.escape(footer))
    wrap = "screen" if screen else ""
    if screen:
        css = "@import url('https://fonts.googleapis.com/css2?family=Caladea:ital,wght@0,400;0,700;1,400&display=swap');" + css
    return f'<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"/><style>{css}</style></head><body class="{wrap}"><div class="page">{"".join(H)}</div></body></html>'


def mapping_html(rps):
    cpl, cpmk, subs = rps.get("cpl", []), rps.get("cpmk", []), rps.get("sub_cpmk", [])
    if not cpmk:
        return '<span class="ph">[Matriks hubungan CPL dengan CPMK dan Sub-CPMK; tambah baris/kolom sesuai kebutuhan]</span>'
    head = "<tr><th style='width:16%'>Kode</th><th>Rumusan</th>" + "".join(f"<th style='width:{max(6, 34 // max(1, len(cpl)))}%'>{e(c.get('code'))}</th>" for c in cpl) + "</tr>"
    rows = []
    for c in cpmk:
        ticks = "".join(f"<td class='c'>{'✓' if cp.get('code') in c.get('cpl_codes', []) else ''}</td>" for cp in cpl)
        rows.append(f"<tr><td class='b'>{e(c.get('code'))}</td><td class='b'>{e(c.get('description'))}</td>{ticks}</tr>")
        for s in [s for s in subs if s.get("cpmk_code") == c.get("code")]:
            rows.append(f"<tr><td>{e(s.get('code'))}</td><td>{e(s.get('description'))}</td>{ticks}</tr>")
    return f"<div>Matriks hubungan CPL – CPMK – Sub-CPMK (✓ = terpetakan)</div><table class='nested'>{head}{''.join(rows)}</table>"


NOTES = [
    "RPS dikembangkan oleh dosen atau tim dosen pengampu dan dikoordinasikan dengan program studi sesuai tata kelola akademik perguruan tinggi.",
    "CPL yang dibebankan pada mata kuliah dipilih dari CPL Program Studi yang relevan. CPMK diturunkan dari CPL dan Sub-CPMK dijabarkan secara spesifik serta terukur.",
    "Pastikan keselarasan CPL, CPMK, Sub-CPMK, materi, aktivitas pembelajaran, dan asesmen.",
    "Indikator harus spesifik dan terukur; kriteria penilaian menjadi tolok ukur pencapaian dan dapat dituangkan dalam rubrik.",
    "Bentuk penilaian dapat berupa tes dan/atau non-tes. Bentuk dan metode pembelajaran dipilih sesuai karakteristik mata kuliah.",
    "Bobot seluruh komponen penilaian berjumlah 100% dan ditetapkan secara proporsional.",
    "Alokasi waktu pembelajaran dirancang berdasarkan beban belajar mahasiswa dan ketentuan SKS yang berlaku.",
    "Identitas dokumen, kode dokumen, logo, dan pengesahan disesuaikan dengan standar internal perguruan tinggi.",
]


def build_pdf(rps: dict, logo_bytes=None, logo_type="image/png") -> bytes:
    from weasyprint import HTML
    return HTML(string=build_html(rps, logo_bytes, logo_type), base_url=str(FONT_DIR)).write_pdf()
