"""Struktur data RPS mengikuti template A–P."""

LEVELS = {
    "S1": "Sarjana (S1)",
    "S2": "Magister (S2)",
    "S3": "Doktor (S3)",
}

SIGNERS_B = [
    {"key": "developer", "label": "Pengembang RPS / Koordinator MK"},
    {"key": "qa", "label": "Koordinator TPPM / Tim Mutu PS"},
    {"key": "kaprodi", "label": "Koordinator Program Studi"},
]
SIGNERS_N = [
    {"key": "lecturer", "label": "Dosen Pengampu / Koordinator MK"},
    {"key": "kaprodi", "label": "Koordinator Program Studi"},
    {"key": "dean", "label": "Dekan / Direktur (sesuai tata kelola)"},
]
SIGNERS_EXAM = [
    {"key": "lecturer", "label": "Dosen Pengampu"},
    {"key": "kaprodi", "label": "Koordinator Program Studi"},
]

ASSESSMENT_COMPONENTS = [
    "Partisipasi / aktivitas", "Tugas individu / kelompok", "Kuis / tes",
    "UTS / asesmen tengah", "UAS / asesmen akhir", "Komponen lainnya",
]

LEARNING_KEYS = [
    ("strategy", "Strategi / pendekatan pembelajaran"),
    ("methods", "Metode pembelajaran"),
    ("media", "Media / teknologi pembelajaran"),
    ("activities", "Pengalaman / aktivitas belajar mahasiswa"),
    ("sources", "Sumber belajar utama dan pendukung"),
    ("inclusive", "Dukungan pembelajaran inklusif / aksesibilitas"),
]

SECTIONS = [
    ("A", "IDENTITAS MATA KULIAH"),
    ("B", "OTORISASI / PENGESAHAN"),
    ("C", "CAPAIAN PEMBELAJARAN"),
    ("D", "DESKRIPSI SINGKAT MATA KULIAH"),
    ("E", "BAHAN KAJIAN / MATERI PEMBELAJARAN"),
    ("F", "REFERENSI"),
    ("G", "DOSEN PENGAMPU DAN MATA KULIAH PRASYARAT"),
    ("H", "RENCANA PEMBELAJARAN SEMESTER"),
    ("I", "RANCANGAN PENILAIAN / ASESMEN"),
    ("J", "RUBRIK PENILAIAN"),
    ("K", "PENGALAMAN BELAJAR, MEDIA, DAN SUMBER PEMBELAJARAN"),
    ("L", "DAFTAR REFERENSI"),
    ("M", "KETENTUAN PERKULIAHAN"),
    ("N", "PENGESAHAN"),
    ("O", "NASKAH SOAL UJIAN TENGAH SEMESTER (UTS)"),
    ("P", "NASKAH SOAL UJIAN AKHIR SEMESTER (UAS)"),
]


def to_int(v, default=0) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def time_allocation(sks_t, sks_p, cfg: dict) -> str:
    t, p = to_int(sks_t), to_int(sks_p)
    parts = []
    if t:
        parts.append(f"TM: {t}×{cfg['tm']}'; PT: {t}×{cfg['pt']}'; BM: {t}×{cfg['bm']}'")
    if p:
        parts.append(f"Praktik: {p}×{cfg['praktik']}'")
    return "; ".join(parts) or "TM: ...; PT: ...; BM: ..."


def empty_week(n: int, alloc: str, total: int) -> dict:
    mid = total // 2 if total >= 4 else 0
    label = "Ujian Tengah Semester (UTS)" if n == mid else ("Ujian Akhir Semester (UAS)" if n == total else "")
    return {"week": str(n), "sub_cpmk": "", "material": label, "method": "", "activity": "",
            "time_allocation": alloc, "assessment": "", "weight": "", "reference": "", "sub_cpmk_codes": [], "component": ""}


def empty_question(n: int) -> dict:
    return {"no": n, "question": "", "cpmk": "", "cpmk_codes": [], "weight": "", "answer_key": "", "rubric": "", "max_score": ""}


def empty_exam(kind: str) -> dict:
    return {
        "identity": {"date": "", "duration": "", "nature": "", "lecturer": "", "instructions": ""},
        "questions": [empty_question(i + 1) for i in range(5)],
        "signatures": {s["key"]: {"name": "", "id_number": "", "date": ""} for s in SIGNERS_EXAM},
        "signature_labels": {s["key"]: s["label"] for s in SIGNERS_EXAM},
    }


def default_rps(identity: dict, sks_cfg: dict, weeks: int = 16) -> dict:
    ident = {
        "institution": "", "logo_path": "", "faculty": "", "study_program": "", "level": "S1",
        "curriculum": "", "course_name": "", "course_code": "", "course_group": "Wajib", "sks_t": 2, "sks_p": 0,
        "semester": "", "academic_year": "", "compile_date": "", "language": "Indonesia", "mode": "Luring",
        "document_code": "", "prerequisite_text": "", "lecturer_input": "", "description_input": "",
    }
    ident.update({k: v for k, v in (identity or {}).items() if v is not None})
    alloc = time_allocation(ident["sks_t"], ident["sks_p"], sks_cfg)
    weeks = max(1, min(int(weeks or 16), 40))
    lecturers = [x.strip() for x in str(ident.get("lecturer_input", "")).split("\n") if x.strip()]
    prereq = [x.strip() for x in str(ident.get("prerequisite_text", "")).replace(";", "\n").split("\n") if x.strip()]
    return {
        "template_id": "default",
        "identity": ident,
        "authorization": {s["key"]: {"name": "", "id_number": "", "date": ""} for s in SIGNERS_B},
        "authorization_labels": {s["key"]: s["label"] for s in SIGNERS_B},
        "cpl": [], "cpmk": [], "sub_cpmk": [],
        "cpl_analysis": "",
        "description": ident.get("description_input", ""),
        "materials": [],
        "references": {"main": [], "supporting": []},
        "lecturers": lecturers,
        "prerequisite_courses": prereq,
        "weekly_plan": [empty_week(i + 1, alloc, weeks) for i in range(weeks)],
        "assessment_plan": [{"component": c, "technique": "", "indicator": "", "weight": ""} for c in ASSESSMENT_COMPONENTS],
        "rubric": [{"aspect": "", "very_good": "", "good": "", "fair": "", "needs_improvement": "", "weight": ""} for _ in range(3)],
        "learning_experience": {k: "" for k, _ in LEARNING_KEYS},
        "course_rules": [],
        "endorsement": {s["key"]: {"name": "", "id_number": "", "date": ""} for s in SIGNERS_N},
        "endorsement_labels": {s["key"]: s["label"] for s in SIGNERS_N},
        "exam_uts": empty_exam("uts"),
        "exam_uas": empty_exam("uas"),
        "show_notes": True,
        "quality": None,
    }


def section_progress(r: dict) -> dict:
    i = r.get("identity", {})
    q = lambda e: any(x.get("question") for x in (r.get(e) or {}).get("questions", []))
    filled = {
        "A": bool(i.get("course_name") and i.get("course_code") and i.get("study_program")),
        "B": any(v.get("name") for v in (r.get("authorization") or {}).values()),
        "C": bool(r.get("cpl") and r.get("cpmk") and r.get("sub_cpmk")),
        "D": bool((r.get("description") or "").strip()),
        "E": bool(r.get("materials")),
        "F": bool((r.get("references") or {}).get("main")),
        "G": bool(r.get("lecturers")),
        "H": any(w.get("sub_cpmk") for w in r.get("weekly_plan", [])),
        "I": any(a.get("technique") for a in r.get("assessment_plan", [])),
        "J": any(x.get("aspect") for x in r.get("rubric", [])),
        "K": any((r.get("learning_experience") or {}).values()),
        "L": bool((r.get("references") or {}).get("main")),
        "M": bool(r.get("course_rules")),
        "N": any(v.get("name") for v in (r.get("endorsement") or {}).values()),
        "O": q("exam_uts"),
        "P": q("exam_uas"),
    }
    return {"sections": filled, "filled": sum(filled.values()), "total": len(filled)}
