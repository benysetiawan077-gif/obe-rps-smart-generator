"""Ekspor DOCX dengan mengisi langsung template RPS asli (format, lebar kolom, warna dipertahankan)."""
import copy
import io
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.table import _Row

from rps_schema import LEARNING_KEYS, LEVELS, SIGNERS_B, SIGNERS_N, SIGNERS_EXAM

TEMPLATE = Path(__file__).parent / "assets" / "rps_template.docx"


def _s(v) -> str:
    return "" if v is None else str(v)


def _first_rpr(cell):
    for p in cell.paragraphs:
        for r in p.runs:
            rpr = r._r.find(qn("w:rPr"))
            return copy.deepcopy(rpr) if rpr is not None else None
    return None


def set_cell(cell, text, bold=None):
    rpr = _first_rpr(cell)
    paras = cell.paragraphs
    for p in paras[1:]:
        p._p.getparent().remove(p._p)
    p = paras[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    for child in list(p._p):
        if child.tag in (qn("w:hyperlink"),):
            p._p.remove(child)
    lines = _s(text).split("\n")
    run = p.add_run()
    if rpr is not None:
        run._r.insert(0, copy.deepcopy(rpr))
    if bold is not None:
        run.bold = bold
    for n, line in enumerate(lines):
        if n:
            run.add_break(WD_BREAK.LINE)
        run.add_text(line)


def replace_rows(table, start: int, count: int, items, fill):
    """Ganti `count` baris data mulai `start` dengan baris sejumlah items (berbasis salinan baris pertama)."""
    rows = table.rows
    tpl = copy.deepcopy(rows[start]._tr)
    anchor = rows[start - 1]._tr
    for r in list(rows[start:start + count]):
        r._tr.getparent().remove(r._tr)
    items = list(items) or [None]
    for n, item in enumerate(items):
        tr = copy.deepcopy(tpl)
        anchor.addnext(tr)
        anchor = tr
        fill(_Row(tr, table), n, item)


def repeat_header(table, cant_split=False):
    trpr = table.rows[0]._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def numbered(items):
    items = [x for x in items if _s(x).strip()]
    return "\n".join(f"{i + 1}. {x}" for i, x in enumerate(items)) if items else ""


def sign_text(sig: dict, dotted="........................"):
    return "\n".join([
        f"Nama: {sig.get('name') or dotted}",
        f"NIP/NIDN: {sig.get('id_number') or '................'}",
        "Tanda tangan:", "", "",
        f"Tanggal: {sig.get('date') or '........'}",
    ])


def _borders(tbl):
    tblPr = tbl._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "666666")
        b.append(e)
    tblPr.append(b)


def _shade(cell, fill="D9D9D9"):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _write(cell, text, size=6.5, bold=False, center=False):
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    if center:
        p.alignment = 1
    r = p.add_run(_s(text))
    r.font.size = Pt(size); r.bold = bold


def mapping_table(cell, rps):
    cpl = rps.get("cpl", [])
    cpmk = rps.get("cpmk", [])
    subs = rps.get("sub_cpmk", [])
    if not cpmk:
        set_cell(cell, "[Matriks hubungan CPL dengan CPMK dan Sub-CPMK]")
        return
    set_cell(cell, "Matriks hubungan CPL – CPMK – Sub-CPMK (✓ = terpetakan)")
    cols = 2 + max(1, len(cpl))
    t = cell.add_table(rows=1, cols=cols)
    _borders(t)
    hdr = ["Kode", "Rumusan"] + [c.get("code", "") for c in cpl]
    for n, h in enumerate(hdr):
        _shade(t.rows[0].cells[n]); _write(t.rows[0].cells[n], h, bold=True, center=True)
    for c in cpmk:
        row = t.add_row().cells
        _write(row[0], c.get("code"), bold=True); _write(row[1], c.get("description"), bold=True)
        for n, cp in enumerate(cpl):
            _write(row[2 + n], "✓" if cp.get("code") in c.get("cpl_codes", []) else "", center=True)
        for s in [s for s in subs if s.get("cpmk_code") == c.get("code")]:
            row = t.add_row().cells
            _write(row[0], s.get("code")); _write(row[1], s.get("description"))
            for n, cp in enumerate(cpl):
                _write(row[2 + n], "✓" if cp.get("code") in c.get("cpl_codes", []) else "", center=True)
    widths = [Cm(2.2), Cm(9.5)] + [Cm(max(1.0, 5.5 / max(1, len(cpl))))] * max(1, len(cpl))
    for row in t.rows:
        for n, w in enumerate(widths[:len(row.cells)]):
            row.cells[n].width = w
    cell.add_paragraph().paragraph_format.space_after = Pt(0)


def fill_logo(cell, logo_bytes):
    if not logo_bytes:
        return
    paras = cell.paragraphs
    for p in paras[1:]:
        p._p.getparent().remove(p._p)
    p = paras[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    try:
        p.add_run().add_picture(io.BytesIO(logo_bytes), width=Cm(1.9))
    except Exception:  # noqa: BLE001 - unreadable image keeps the placeholder text
        p.add_run("LOGO")


def add_page_number_footer(doc, text):
    for sec in doc.sections:
        ft = sec.footer
        p = ft.paragraphs[0] if ft.paragraphs else ft.add_paragraph()
        rpr = None
        for r in p.runs:
            el = r._r.find(qn("w:rPr"))
            rpr = copy.deepcopy(el) if el is not None else None
            break
        for r in list(p.runs):
            r._r.getparent().remove(r._r)

        def run(t=None, fld=None):
            r = p.add_run()
            if rpr is not None:
                r._r.insert(0, copy.deepcopy(rpr))
            if t is not None:
                r.add_text(t)
            if fld:
                for kind, instr in (("begin", None), (None, fld), ("separate", None), (None, None), ("end", None)):
                    if kind:
                        fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); r._r.append(fc)
                    elif instr:
                        it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "; r._r.append(it)
                    else:
                        tt = OxmlElement("w:t"); tt.text = "1"; r._r.append(tt)
            return r
        run(f"{text}  |  Halaman ")
        run(fld="PAGE")
        run(" dari ")
        run(fld="NUMPAGES")


def build_docx(rps: dict, logo_bytes: bytes | None = None) -> bytes:
    doc = Document(str(TEMPLATE))
    T = doc.tables
    i = rps.get("identity", {})
    level = LEVELS.get(i.get("level"), i.get("level", ""))

    # Kop
    fill_logo(T[0].rows[0].cells[0], logo_bytes)
    set_cell(T[0].rows[0].cells[1], "\n".join([
        (i.get("institution") or "[NAMA PERGURUAN TINGGI]").upper(),
        (i.get("faculty") or "[FAKULTAS / PROGRAM PASCASARJANA]").upper(),
        ("PROGRAM STUDI " + i["study_program"].upper() + (f" ({level})" if level else "")) if i.get("study_program") else "[PROGRAM STUDI]",
    ] + ([i["institution_address"]] if i.get("institution_address") else [])))
    set_cell(T[0].rows[1].cells[2], f"KODE DOKUMEN\n{i.get('document_code') or '[................]'}")

    # A
    r1 = T[1].rows[1].cells
    for n, v in enumerate([i.get("course_name"), i.get("course_code"), i.get("course_group"),
                           f"T: {_s(i.get('sks_t'))}  P: {_s(i.get('sks_p'))}", i.get("semester"), i.get("compile_date")]):
        set_cell(r1[n], v)
    r2 = T[1].rows[2].cells
    prereq = ", ".join(rps.get("prerequisite_courses") or []) or "-"
    for n, (lab, v) in enumerate([("Program Studi", i.get("study_program")), ("Fakultas/UPPS", i.get("faculty")),
                                  ("Tahun Akademik", i.get("academic_year")), ("Prasyarat", prereq),
                                  ("Bahasa", i.get("language")), ("Moda", i.get("mode"))]):
        set_cell(r2[n], f"{lab}: {_s(v)}")

    # B
    labels_b = rps.get("authorization_labels") or {}
    for n, s in enumerate(SIGNERS_B):
        set_cell(T[2].rows[0].cells[n], labels_b.get(s["key"], s["label"]))
        set_cell(T[2].rows[1].cells[n], sign_text((rps.get("authorization") or {}).get(s["key"], {})))

    # C
    t3 = T[3]
    replace_rows(t3, 6, 4, rps.get("cpmk", []), lambda row, n, it: (
        set_cell(row.cells[0], (it or {}).get("code") or f"CPMK-{n + 1}"),
        set_cell(row.cells[1], (it or {}).get("description") or "[Rumusan kemampuan spesifik yang diturunkan dari CPL]")))
    replace_rows(t3, 1, 4, rps.get("cpl", []), lambda row, n, it: (
        set_cell(row.cells[0], f"Kode CPL: {(it or {}).get('code') or '[....]'}"),
        set_cell(row.cells[1], (it or {}).get("description") or "[Rumusan CPL Program Studi yang dibebankan pada mata kuliah]")))
    mapping_table(t3.rows[-1].cells[1], rps)

    # D
    set_cell(T[4].rows[1].cells[0], rps.get("description") or "")

    # E
    replace_rows(T[5], 1, 4, rps.get("materials", []), lambda row, n, it: (
        set_cell(row.cells[0], f"{n + 1}. {(it or {}).get('topic', '')}"), set_cell(row.cells[1], (it or {}).get("scope", ""))))

    refs = rps.get("references") or {}
    set_cell(T[6].rows[1].cells[0], numbered(refs.get("main", [])))
    set_cell(T[6].rows[1].cells[1], numbered(refs.get("supporting", [])))
    set_cell(T[7].rows[1].cells[0], numbered(rps.get("lecturers", [])))
    set_cell(T[7].rows[1].cells[1], numbered(rps.get("prerequisite_courses", [])) or "-")

    # H
    keys = ["week", "sub_cpmk", "material", "method", "activity", "time_allocation", "assessment", "weight", "reference"]
    replace_rows(T[8], 1, 16, rps.get("weekly_plan", []), lambda row, n, it: [set_cell(row.cells[k], (it or {}).get(key, "")) for k, key in enumerate(keys)])
    repeat_header(T[8])

    # I
    ap = rps.get("assessment_plan", [])
    replace_rows(T[9], 1, 6, ap, lambda row, n, it: [set_cell(row.cells[k], (it or {}).get(key, "")) for k, key in enumerate(["component", "technique", "indicator", "weight"])])
    total = 0.0
    for a in ap:
        try:
            total += float(str(a.get("weight", "0")).replace("%", "").replace(",", ".") or 0)
        except ValueError:
            pass
    set_cell(T[9].rows[-1].cells[3], f"{total:g}")

    # J
    rk = ["aspect", "very_good", "good", "fair", "needs_improvement", "weight"]
    replace_rows(T[10], 1, 3, rps.get("rubric", []), lambda row, n, it: [set_cell(row.cells[k], (it or {}).get(key, "")) for k, key in enumerate(rk)])
    repeat_header(T[10])

    # K
    le = rps.get("learning_experience") or {}
    for n, (k, _) in enumerate(LEARNING_KEYS):
        set_cell(T[11].rows[n + 1].cells[1], le.get(k, ""))


    # M
    set_cell(T[13].rows[1].cells[0], numbered(rps.get("course_rules", [])))

    # N
    labels_n = rps.get("endorsement_labels") or {}
    for n, s in enumerate(SIGNERS_N):
        set_cell(T[14].rows[0].cells[n], labels_n.get(s["key"], s["label"]))
        set_cell(T[14].rows[1].cells[n], sign_text((rps.get("endorsement") or {}).get(s["key"], {}), "................"))

    # O & P
    for base, key in ((15, "exam_uts"), (18, "exam_uas")):
        ex = rps.get(key) or {}
        idn = ex.get("identity") or {}
        vals = [i.get("study_program"), f"{_s(i.get('course_name'))} / {_s(i.get('course_code'))}",
                f"{_s(i.get('semester'))} / {_s(i.get('academic_year'))}", idn.get("date"), idn.get("duration"),
                idn.get("nature"), idn.get("lecturer") or ", ".join(rps.get("lecturers", [])), idn.get("instructions")]
        for n, v in enumerate(vals):
            set_cell(T[base].rows[n + 1].cells[1], v or "")
        qs = ex.get("questions") or []
        replace_rows(T[base + 1], 1, 5, qs, lambda row, n, it: [set_cell(row.cells[k], v) for k, v in enumerate([str(n + 1), (it or {}).get("question", ""), (it or {}).get("cpmk", ""), (it or {}).get("weight", "")])])
        replace_rows(T[base + 2], 1, 5, qs, lambda row, n, it: [set_cell(row.cells[k], v) for k, v in enumerate([str(n + 1), (it or {}).get("answer_key", ""), (it or {}).get("rubric", ""), (it or {}).get("max_score", "")])])
        repeat_header(T[base + 1]); repeat_header(T[base + 2])

    ex = rps.get("exam_uas") or {}
    sig = (rps.get("exam_uts") or {}).get("signatures") or ex.get("signatures") or {}
    labels_e = (rps.get("exam_uts") or {}).get("signature_labels") or {}
    for n, s in enumerate(SIGNERS_EXAM):
        set_cell(T[21].rows[0].cells[n], labels_e.get(s["key"], s["label"]))
        set_cell(T[21].rows[1].cells[n], sign_text(sig.get(s["key"], {}), "........................................"))

    if not rps.get("show_notes", True):
        body = doc.element.body
        start = None
        for p in doc.paragraphs:
            if p.text.strip() == "CATATAN / PETUNJUK PENGISIAN":
                start = p
        if start is not None:
            el = start._p
            while el is not None and not (el.tag == qn("w:p") and "O. NASKAH" in "".join(el.itertext())):
                nxt = el.getnext()
                if el.tag == qn("w:p"):
                    body.remove(el)
                el = nxt

    # L dihapus: referensi cukup di bagian F
    tbl_l = T[12]._tbl
    prev = tbl_l.getprevious()
    while prev is not None and prev.tag == qn("w:p") and "L. DAFTAR REFERENSI" not in "".join(prev.itertext()) and not "".join(prev.itertext()).strip():
        prev = prev.getprevious()
    if prev is not None and "L. DAFTAR REFERENSI" in "".join(prev.itertext()):
        prev.getparent().remove(prev)
    tbl_l.getparent().remove(tbl_l)

    add_page_number_footer(doc, f"{i.get('institution') or '[NAMA PERGURUAN TINGGI]'}  |  RPS {i.get('course_name') or ''}".strip())
    out = io.BytesIO()
    cp = doc.core_properties
    cp.author = cp.last_modified_by = "OBE-RPS SMART GENERATOR"
    cp.comments = cp.keywords = ""
    cp.title = f"RPS {_s(i.get('course_name'))}".strip()
    doc.save(out)
    return out.getvalue()
