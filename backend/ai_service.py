"""Mesin AI Gemini: prompt akademik, eksekusi tahan gangguan, dan penerapan hasil ke RPS."""
import asyncio
import json
import logging
import os
import re

import httpx
from datetime import datetime, timezone

from emergentintegrations.llm.chat import LlmChat, UserMessage

from core import db, get_settings, new_id, now_iso, resolve_gemini_key
from rps_schema import LEVELS, LEARNING_KEYS, ASSESSMENT_COMPONENTS, time_allocation, empty_question

log = logging.getLogger("ai")

LEVEL_GUIDE = {
    "S1": ("Jenjang Sarjana (S1): arahkan pada penguasaan konsep, pemahaman teori, penerapan pengetahuan, dan pengembangan "
           "keterampilan analitis. Gunakan kata kerja operasional dominan C2–C4 (menjelaskan, menerapkan, menganalisis) dengan "
           "sebagian C5. Aktivitas: ceramah interaktif, diskusi, latihan, studi kasus terstruktur, proyek sederhana. "
           "Penilaian: kuis, tugas terstruktur, laporan, presentasi, ujian konseptual-aplikatif."),
    "S2": ("Jenjang Magister (S2): arahkan pada pendalaman teori, analisis kritis, evaluasi, pengembangan pemikiran ilmiah, dan "
           "kemampuan penelitian. Gunakan kata kerja operasional dominan C4–C6 (menganalisis secara kritis, mengevaluasi, "
           "merancang). Aktivitas: seminar, telaah kritis artikel jurnal, studi kasus kompleks, proyek riset, critical review. "
           "Penilaian: makalah ilmiah, review artikel, proposal penelitian, presentasi seminar, ujian analitis-evaluatif."),
    "S3": ("Jenjang Doktor (S3): arahkan pada pengembangan ilmu, kebaruan (novelty) pemikiran, penelitian orisinal, dan "
           "kontribusi ilmiah. Gunakan kata kerja operasional C6 dan tingkat tertinggi (mengkonstruksi, merumuskan teori/model "
           "baru, mensintesis, mengkritisi paradigma). Aktivitas: kolokium, sintesis literatur mutakhir, pengembangan kerangka "
           "teoretis, desain riset orisinal, publikasi. Penilaian: artikel siap publikasi, disertasi mini/naskah teoretis, "
           "pertahanan argumen ilmiah, ujian berbasis kebaruan."),
}

SYSTEM_PROMPT = """Anda adalah asisten akademik senior ahli kurikulum pendidikan tinggi Indonesia, Outcome-Based Education (OBE), capaian pembelajaran (CPL, CPMK, Sub-CPMK), perencanaan pembelajaran, strategi dan metode pembelajaran, asesmen, pengembangan instrumen penilaian, dan penyusunan soal ujian.
ATURAN WAJIB:
1. Selalu gunakan Bahasa Indonesia akademik yang baku, jelas, dan profesional.
2. Rumusan CPMK dan Sub-CPMK harus spesifik, terukur, dapat diamati, menggunakan kata kerja operasional yang sesuai jenjang, dan relevan dengan karakteristik mata kuliah.
3. JANGAN pernah mengarang referensi, DOI, URL, ISBN, dasar hukum, nomor pasal, atau ketentuan regulasi. Hanya cantumkan buku/karya ilmiah yang Anda yakini benar-benar ada (penulis, tahun, judul, penerbit). Jangan menuliskan DOI atau URL. Jika ragu, tambahkan tanda "(perlu verifikasi)".
4. Jika menyinggung regulasi, sebutkan hanya judul regulasi yang diberikan pada konteks tanpa menyebut nomor pasal/ayat.
5. Keluaran HANYA berupa satu objek JSON valid sesuai skema yang diminta, tanpa teks pembuka, tanpa penjelasan, tanpa markdown."""


class AIError(Exception):
    pass


def _ctx(rps: dict) -> str:
    i = rps.get("identity", {})
    data = {
        "perguruan_tinggi": i.get("institution"), "fakultas": i.get("faculty"), "program_studi": i.get("study_program"),
        "jenjang": LEVELS.get(i.get("level"), i.get("level")), "kurikulum": i.get("curriculum"),
        "mata_kuliah": i.get("course_name"), "kode": i.get("course_code"), "rumpun": i.get("course_group"),
        "sks_teori": i.get("sks_t"), "sks_praktik": i.get("sks_p"), "semester": i.get("semester"),
        "tahun_akademik": i.get("academic_year"), "deskripsi_awal": i.get("description_input") or rps.get("description"),
        "prasyarat": rps.get("prerequisite_courses"),
        "cpl": rps.get("cpl"), "cpmk": rps.get("cpmk"), "sub_cpmk": rps.get("sub_cpmk"),
        "bahan_kajian": [m.get("topic") for m in rps.get("materials", [])],
        "referensi_utama": (rps.get("references") or {}).get("main"),
    }
    return json.dumps({k: v for k, v in data.items() if v not in (None, "", [], {})}, ensure_ascii=False)


def _weekly_brief(rps: dict) -> str:
    return json.dumps([{"minggu": w.get("week"), "sub_cpmk": w.get("sub_cpmk"), "materi": w.get("material"),
                        "penilaian": w.get("assessment"), "bobot": w.get("weight"), "komponen": w.get("component")} for w in rps.get("weekly_plan", [])], ensure_ascii=False)


def _exam_scope(rps: dict, kind: str) -> str:
    weeks = rps.get("weekly_plan", [])
    half = len(weeks) // 2
    part = weeks[:half] if kind == "uts" else weeks[half:]
    if not any(w.get("sub_cpmk") for w in weeks):
        part = []
    return json.dumps([{"minggu": w.get("week"), "sub_cpmk": w.get("sub_cpmk"), "materi": w.get("material")} for w in part], ensure_ascii=False)


def _components(rps: dict) -> list:
    return [a.get("component") for a in rps.get("assessment_plan", []) if a.get("component")] or ASSESSMENT_COMPONENTS


def _targets(rps: dict) -> dict:
    t = {a.get("component"): _num(a.get("weight")) for a in rps.get("assessment_plan", []) if a.get("component")}
    return t if abs(sum(t.values()) - 100) < 0.01 else {}


def _targets_text(rps: dict) -> str:
    t = _targets(rps)
    return f"Jumlah bobot minggu per komponen harus sama dengan rancangan penilaian: {json.dumps(t, ensure_ascii=False)}. " if t else ""


def _codes(text: str, known: list) -> list:
    return [c for c in sorted(known, key=len, reverse=True) if c and re.search(rf"(?<![\w.-]){re.escape(c)}(?![\w.])", text or "")]


def _largest_remainder(vals: list, total: int) -> list:
    s = sum(vals)
    if s <= 0:
        return [0] * len(vals)
    raw = [v * total / s for v in vals]
    base = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - base[i], reverse=True)[:total - sum(base)]:
        base[i] += 1
    return base


def scale_weeks_to_targets(weeks: list, targets: dict) -> list:
    """Sesuaikan bobot minggu agar total per komponen = bobot rancangan penilaian (I)."""
    weeks = [dict(w) for w in weeks]
    for comp, target in targets.items():
        idx = [i for i, w in enumerate(weeks) if w.get("component") == comp and _num(w.get("weight")) > 0]
        if not idx:
            continue
        new = _largest_remainder([_num(weeks[i]["weight"]) for i in idx], int(round(target)))
        for i, v in zip(idx, new):
            weeks[i]["weight"] = str(v)
    return weeks


def weekly_component_sums(weeks: list) -> dict:
    out: dict = {}
    for w in weeks:
        if w.get("component") and _num(w.get("weight")):
            out[w["component"]] = out.get(w["component"], 0) + _num(w.get("weight"))
    return out


def build_prompt(section: str, rps: dict, opts: dict, settings: dict) -> str:
    i = rps.get("identity", {})
    level = i.get("level", "S1")
    regs = [r["title"] for r in settings.get("regulations", []) if r.get("active")]
    head = (f"KONTEKS MATA KULIAH: {_ctx(rps)}\nPANDUAN JENJANG: {LEVEL_GUIDE.get(level, LEVEL_GUIDE['S1'])}\n"
            f"Perbedaan jenjang WAJIB tercermin pada kedalaman substansi, bukan hanya label.\n"
            f"REGULASI ACUAN (judul saja, jangan sebut pasal): {'; '.join(regs)}\n")
    extra = (opts.get("instruction") or "").strip()
    if extra:
        head += f"INSTRUKSI TAMBAHAN DOSEN: {extra}\n"
    n_q = max(1, min(int(opts.get("num_questions") or 5), 20))
    tasks = {
        "cpl": ("Analisis CPL Program Studi yang dibebankan pada mata kuliah ini. Jika CPL sudah ada, perbaiki rumusan seperlunya tanpa mengubah maknanya dan pertahankan kodenya; "
                "jika belum ada, usulkan 3–5 CPL yang relevan (beri kode CPL-1 dst.) dan jelaskan bahwa ini usulan yang harus disesuaikan dengan CPL resmi prodi. "
                "Berikan juga analisis keterkaitan CPL dengan mata kuliah (aspek sikap/pengetahuan/keterampilan, kontribusi mata kuliah).",
                '{"cpl":[{"code":"CPL-1","description":"..."}],"analysis":"paragraf analisis"}'),
        "cp": ("Rumuskan 3–5 CPMK yang diturunkan dari CPL yang dibebankan, dan jabarkan tiap CPMK menjadi 2–4 Sub-CPMK (kemampuan akhir tiap tahapan). "
               "Kode CPMK: CPMK-1 dst.; kode Sub-CPMK: Sub-CPMK-1.1 dst. Setiap CPMK dipetakan ke kode CPL (cpl_codes). Total Sub-CPMK idealnya cukup untuk dijabarkan dalam 14 pertemuan pembelajaran.",
               '{"cpmk":[{"code":"CPMK-1","description":"...","cpl_codes":["CPL-1"]}],"sub_cpmk":[{"code":"Sub-CPMK-1.1","description":"...","cpmk_code":"CPMK-1"}]}'),
        "description": ("Susun deskripsi singkat mata kuliah (1–2 paragraf, 120–200 kata) yang memuat ruang lingkup, tujuan, pendekatan pembelajaran, dan kontribusi terhadap CPL.",
                        '{"description":"..."}'),
        "materials": ("Susun 6–10 bahan kajian / pokok bahasan beserta uraian ruang lingkup materi (subpokok bahasan) yang mendukung pencapaian CPMK/Sub-CPMK.",
                      '{"materials":[{"topic":"...","scope":"..."}]}'),
        "references": ("Rekomendasikan 3–5 referensi utama dan 3–5 referensi pendukung yang relevan dan BENAR-BENAR ADA (buku teks standar atau karya ilmiah terkenal). Format APA: Penulis (Tahun). Judul. Penerbit. Tanpa DOI/URL. Tandai '(perlu verifikasi)' bila tidak yakin.",
                       '{"main":["..."],"supporting":["..."]}'),
        "weekly_plan": (f"Susun rencana pembelajaran untuk {len(rps.get('weekly_plan', [])) or 16} pertemuan (minggu ke-1 s.d. terakhir). Pertemuan tengah ({(len(rps.get('weekly_plan', [])) or 16)//2}) adalah UTS dan pertemuan terakhir adalah UAS. "
                        f"Setiap baris memuat Sub-CPMK (gunakan kode dan rumusan dari Sub-CPMK yang tersedia), materi/bahan kajian, metode/bentuk pembelajaran, pengalaman belajar/aktivitas mahasiswa (aktivitas dosen dan mahasiswa serta penugasan), "
                        f"alokasi waktu persis '{time_allocation(i.get('sks_t'), i.get('sks_p'), settings['sks'])}', penilaian (teknik, indikator, dan kriteria), bobot (%) berupa angka, dan referensi (nomor referensi utama/pendukung serta bab/halaman bila diketahui, jangan mengarang halaman). "
                        f"Setiap baris WAJIB memuat 'sub_cpmk_codes' (daftar kode Sub-CPMK yang tersedia: {[x.get('code') for x in rps.get('sub_cpmk', [])]}) dan 'component' (komponen penilaian, pilih persis salah satu: {_components(rps)}; kosongkan bila minggu tanpa bobot). "
                        f"Seluruh Sub-CPMK harus terjadwal minimal sekali. {_targets_text(rps)}"
                        "Jumlah seluruh bobot minggu harus TEPAT 100. Keluarkan jumlah baris sama dengan jumlah pertemuan.",
                        '{"weekly_plan":[{"week":"1","sub_cpmk_codes":["Sub-CPMK-1.1"],"sub_cpmk":"Sub-CPMK-1.1: ...","material":"...","method":"...","activity":"...","time_allocation":"...","assessment":"...","weight":"5","component":"Partisipasi / aktivitas","reference":"..."}]}'),
        "assessment": (f"Susun rancangan penilaian dengan komponen persis berikut (urutan sama): {ASSESSMENT_COMPONENTS}. Isi teknik/instrumen, indikator/kriteria yang spesifik dan terukur terkait CPMK, dan bobot (%) angka. "
                       f"Selaraskan dengan bobot rencana mingguan: {_weekly_brief(rps)}. Bobot tiap komponen harus sama dengan jumlah bobot minggu yang memakai komponen itu. Total bobot TEPAT 100 (komponen yang tidak digunakan boleh bobot 0).",
                       '{"assessment_plan":[{"component":"Partisipasi / aktivitas","technique":"...","indicator":"...","weight":"10"}]}'),
        "rubric": ("Buat rubrik penilaian analitik 3–6 aspek yang dinilai (terkait CPMK dan tugas utama mata kuliah). Tiap aspek memuat deskriptor untuk tingkat Sangat Baik, Baik, Cukup, Perlu Perbaikan (sertakan rentang skor, mis. 'Sangat Baik (86–100): ...'), dan bobot (%) angka; total bobot TEPAT 100.",
                   '{"rubric":[{"aspect":"...","very_good":"...","good":"...","fair":"...","needs_improvement":"...","weight":"25"}]}'),
        "learning": ("Uraikan komponen pengalaman belajar, media, dan sumber pembelajaran: strategi/pendekatan, metode, media/teknologi, pengalaman/aktivitas belajar mahasiswa, sumber belajar utama dan pendukung, serta dukungan pembelajaran inklusif/aksesibilitas.",
                     '{"learning_experience":{' + ",".join(f'"{k}":"..."' for k, _ in LEARNING_KEYS) + "}}"),
        "rules": ("Susun 5–8 butir ketentuan perkuliahan (kehadiran, etika akademik, integritas & plagiarisme, pengumpulan tugas, penggunaan teknologi/AI, komunikasi, dsb.) yang wajar dan dapat disesuaikan perguruan tinggi. Jangan menyebut persentase kehadiran sebagai aturan regulasi; sebutkan sebagai ketentuan mata kuliah.",
                  '{"course_rules":["..."]}'),
        "uts": (f"Susun naskah soal UTS sebanyak {n_q} soal berbasis CPMK/Sub-CPMK yang dibelajarkan pada paruh pertama semester: {_exam_scope(rps, 'uts')}. "
                "Soal harus spesifik pada substansi mata kuliah (bukan soal umum), sesuai jenjang, dan mengukur capaian. Setiap soal memuat rumusan soal lengkap, CPMK/Sub-CPMK yang diukur, bobot (%), pokok jawaban/indikator jawaban (kunci/pedoman), kriteria/rubrik penilaian per tingkat, dan skor maksimal. "
                "Isi 'cpmk_codes' hanya dengan kode CPMK/Sub-CPMK yang tersedia. Total bobot TEPAT 100. Isi juga sifat ujian, durasi, dan petunjuk umum.",
                '{"identity":{"nature":"Tertutup","duration":"100 menit","instructions":"..."},"questions":[{"question":"...","cpmk_codes":["CPMK-1","Sub-CPMK-1.1"],"cpmk":"CPMK-1 / Sub-CPMK-1.1","weight":"20","answer_key":"...","rubric":"...","max_score":"20"}]}'),
        "uas": (f"Susun naskah soal UAS sebanyak {n_q} soal berbasis CPMK/Sub-CPMK paruh kedua semester serta integrasi seluruh capaian: {_exam_scope(rps, 'uas')}. "
                "Soal harus spesifik pada substansi mata kuliah, sesuai jenjang, menuntut tingkat berpikir lebih tinggi dari UTS. Setiap soal memuat rumusan soal lengkap, CPMK/Sub-CPMK yang diukur, bobot (%), pokok jawaban/indikator jawaban, kriteria/rubrik penilaian, dan skor maksimal. Total bobot TEPAT 100. Isi juga sifat ujian, durasi, dan petunjuk umum.",
                '{"identity":{"nature":"Tertutup","duration":"120 menit","instructions":"..."},"questions":[{"question":"...","cpmk_codes":["CPMK-2","Sub-CPMK-2.1"],"cpmk":"...","weight":"20","answer_key":"...","rubric":"...","max_score":"20"}]}'),
        "question": (f"Buat ulang SATU soal {str(opts.get('exam', 'uts')).upper()} nomor {int(opts.get('index', 0)) + 1} yang lebih baik dan berbeda dari soal sebelumnya: {json.dumps((rps.get('exam_' + str(opts.get('exam', 'uts'))) or {}).get('questions', [{}])[int(opts.get('index', 0))] if (rps.get('exam_' + str(opts.get('exam', 'uts'))) or {}).get('questions') else {}, ensure_ascii=False)}. "
                     f"Cakupan: {_exam_scope(rps, str(opts.get('exam', 'uts')))}. Pertahankan bobot yang sama bila ada.",
                     '{"question":{"question":"...","cpmk_codes":["CPMK-1"],"cpmk":"...","weight":"20","answer_key":"...","rubric":"...","max_score":"20"}}'),
        "quality": ("Periksa konsistensi dan kualitas RPS berikut secara kritis berdasarkan prinsip OBE: keselarasan CPL–CPMK–Sub-CPMK, keterukuran rumusan (kata kerja operasional dan kesesuaian jenjang), kesesuaian materi, metode, aktivitas mahasiswa, dan penilaian, "
                    "konsistensi bobot, kualitas soal UTS/UAS dan rubrik, serta kelengkapan bagian A–P. Berikan skor 0–100 dan temuan beserta rekomendasi perbaikan yang konkret. "
                    f"DATA RPS: {json.dumps({k: rps.get(k) for k in ['cpl','cpmk','sub_cpmk','materials','weekly_plan','assessment_plan','rubric','learning_experience','exam_uts','exam_uas']}, ensure_ascii=False)[:24000]}",
                    '{"score":80,"summary":"...","findings":[{"aspect":"...","status":"baik|perlu perbaikan|kritis","finding":"...","recommendation":"..."}]}'),
    }
    if section not in tasks:
        raise AIError("Bagian tidak dikenali")
    task, schema = tasks[section]
    return f"{head}\nTUGAS: {task}\nSKEMA JSON KELUARAN: {schema}"


TOOL_TASKS = {
    "bahan_ajar": "Susun bahan ajar ringkas (modul) untuk topik berikut: tujuan pembelajaran, uraian materi terstruktur dengan subjudul, contoh, rangkuman, dan latihan.",
    "diskusi": "Susun 8–12 pertanyaan diskusi bertingkat (pemantik, analitis, evaluatif, reflektif) beserta tujuan tiap pertanyaan dan panduan fasilitasi singkat.",
    "studi_kasus": "Susun satu studi kasus realistis (konteks Indonesia bila relevan) beserta latar, data/fakta kasus, tugas mahasiswa, pertanyaan analisis, dan kriteria penilaian.",
    "soal": "Susun soal evaluasi (campuran uraian dan analisis) beserta CPMK yang diukur, kunci/pedoman jawaban, dan skor.",
    "rubrik": "Susun rubrik penilaian analitik dengan tingkat Sangat Baik, Baik, Cukup, Perlu Perbaikan, beserta deskriptor dan bobot (total 100%).",
    "analisis_cpl": "Analisis keterkaitan CPL yang diberikan dengan mata kuliah dan usulkan rumusan CPMK yang terukur.",
}


def build_tool_prompt(tool: str, topic: str, level: str, context: str) -> str:
    return (f"PANDUAN JENJANG: {LEVEL_GUIDE.get(level, LEVEL_GUIDE['S1'])}\nTOPIK/MATA KULIAH: {topic}\nKONTEKS TAMBAHAN: {context}\n"
            f"TUGAS: {TOOL_TASKS[tool]}\nKeluarkan JSON: {{\"title\":\"...\",\"content\":\"teks lengkap dalam format Markdown\"}}")


def parse_json(text: str):
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        s, e = t.find("{"), t.rfind("}")
        if s >= 0 and e > s:
            return json.loads(t[s:e + 1])
        raise


def _classify(msg: str) -> str:
    m = msg.lower()
    if any(x in m for x in ["api key not valid", "api_key_invalid", "permission_denied", '"code": 401', '"code": 403']):
        return "auth"
    if "notfounderror" in m or "not_found" in m or '"code": 404' in m:
        return "notfound"
    if '"code": 429' in m or "resource_exhausted" in m or "ratelimiterror" in m:
        flat = m.replace("_", "").replace(" ", "")
        return "daily" if ("perday" in flat or "limit: 0" in m) else "rate"
    if '"code": 503' in m or "serviceunavailable" in m or '"unavailable"' in m or "overloaded" in m or "high demand" in m:
        return "busy"
    return "other"


def model_chain(settings: dict) -> list:
    out = []
    for m in (settings.get("gemini_model") or "gemini-3-flash-preview", settings.get("fallback_model")):
        m = (m or "").strip()
        if m and m not in out:
            out.append(m)
    return out


class _ModelFailed(Exception):
    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


def _retry_wait(kind: str, text: str, attempt: int, tries: int):
    """Detik tunggu sebelum mencoba lagi, atau None bila sebaiknya langsung pindah provider."""
    if kind in ("auth", "notfound", "daily", "paid") or attempt >= tries:
        return None
    if kind == "rate":
        m = re.search(r"retry in ([\d.]+)s", text.lower())
        wait = float(m.group(1)) + 1 if m else 5.0
        return wait if wait <= 10 else None
    return 3.0 * attempt


async def _try_model(key: str, model: str, prompt: str, settings: dict, session: str) -> str:
    tries = max(1, min(2, int(settings.get("max_retries", 2))))
    kind = "other"
    for attempt in range(1, tries + 1):
        try:
            chat = LlmChat(api_key=key, session_id=session, system_message=SYSTEM_PROMPT).with_model("gemini", model)
            chat = chat.with_params(temperature=max(0.0, min(1.0, float(settings.get("temperature") or 0.6))))
            return await asyncio.wait_for(chat.send_message(UserMessage(text=prompt)), timeout=240)
        except Exception as exc:  # noqa: BLE001 - provider errors are classified below
            kind = "timeout" if isinstance(exc, asyncio.TimeoutError) else _classify(str(exc))
            log.warning("Gemini %s attempt %s failed (%s): %s", model, attempt, kind, str(exc)[:200])
            wait = _retry_wait(kind, str(exc), attempt, tries)
            if wait is None:
                break
            await asyncio.sleep(wait)
    raise _ModelFailed(kind)


_EXHAUSTED: dict = {}


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


async def _gemini(prompt: str, settings: dict, session: str, key: str) -> tuple[str, str]:
    chain = model_chain(settings)
    fresh = [m for m in chain if _EXHAUSTED.get((key[-6:], m)) != _today()]
    kinds = []
    for model in fresh or chain[:1]:
        try:
            return await _try_model(key, model, prompt, settings, session), model
        except _ModelFailed as exc:
            kinds.append(exc.kind)
            if exc.kind == "daily":
                _EXHAUSTED[(key[-6:], model)] = _today()
            if exc.kind == "auth":
                break
    raise _ModelFailed("auth" if "auth" in kinds else ("busy" if "busy" in kinds else (kinds[-1] if kinds else "other")))


# ---------- AI Provider Manager: Gemini (utama) -> Groq -> OpenRouter ----------
PROVIDER_NAMES = {"gemini": "Google Gemini", "nawaku": "Nawaku", "groq": "Groq", "openrouter": "OpenRouter"}
COMPAT = {"nawaku": ("", "NAWAKU_API_KEY"),
          "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
          "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY")}
DEFAULT_PROVIDERS = {
    "gemini": {"enabled": True, "priority": 1},
    "nawaku": {"enabled": True, "priority": 2, "model": "", "api_key": "", "base_url": ""},
    "groq": {"enabled": True, "priority": 3, "model": "openai/gpt-oss-120b", "api_key": ""},
    "openrouter": {"enabled": True, "priority": 4, "model": "openrouter/free", "api_key": ""},
}
_STATUS: dict = {}
COOLDOWN = {"rate": 60, "busy": 60, "timeout": 60, "other": 30}


def provider_config(settings: dict) -> list:
    saved = settings.get("providers") or {}
    out = []
    for pid, base in DEFAULT_PROVIDERS.items():
        cfg = {"id": pid, **base, **(saved.get(pid) or {})}
        if "nawaku" not in saved and pid in ("groq", "openrouter") and pid in saved:
            cfg["priority"] = int(cfg.get("priority") or 8) + 1
        if pid not in ("gemini", "nawaku") and not (cfg.get("model") or "").strip():
            cfg["model"] = base["model"]
        out.append(cfg)
    return sorted(out, key=lambda p: int(p.get("priority") or 9))


def provider_key(pid: str, cfg: dict, settings: dict) -> str:
    if pid == "gemini":
        return resolve_gemini_key(settings)
    return (cfg.get("api_key") or os.environ.get(COMPAT[pid][1]) or "").strip()


def is_free_model(pid: str, model: str) -> bool:
    if pid == "openrouter":
        return model == "openrouter/free" or model.endswith(":free")
    return True


def active_provider(settings: dict) -> str:
    now = datetime.now(timezone.utc).timestamp()
    for p in provider_config(settings):
        if p.get("enabled", True) and provider_key(p["id"], p, settings) and _STATUS.get(p["id"], {}).get("cooldown_until", 0) <= now:
            model = settings.get("gemini_model") if p["id"] == "gemini" else p.get("model")
            return f"{PROVIDER_NAMES[p['id']]} · {model}"
    return ""


def _mark(pid: str, ok: bool, kind: str = "", model: str = "", manual: bool = False):
    now = datetime.now(timezone.utc)
    st = _STATUS.setdefault(pid, {})
    if ok:
        st.update({"state": "ok", "last_ok_at": now.isoformat(), "model": model, "cooldown_until": 0, "last_error": ""})
        return
    if kind == "daily":
        until = datetime(now.year, now.month, now.day, tzinfo=timezone.utc).timestamp() + 86400
    else:
        until = now.timestamp() + COOLDOWN.get(kind, 0) if kind in COOLDOWN else 0
    st.update({"state": "error", "last_error": kind, "last_error_at": now.isoformat(), "cooldown_until": st.get("cooldown_until", 0) if manual else until})


def provider_status(settings: dict) -> list:
    now = datetime.now(timezone.utc).timestamp()
    out = []
    for p in provider_config(settings):
        st = dict(_STATUS.get(p["id"], {}))
        st["cooling_down"] = st.get("cooldown_until", 0) > now
        configured = p["id"] != "nawaku" or bool((p.get("model") or "").strip() and compat_url("nawaku", p))
        out.append({"id": p["id"], "name": PROVIDER_NAMES[p["id"]], "has_key": bool(provider_key(p["id"], p, settings)), "configured": configured, **st})
    return out


def _http_kind(code: int, text: str) -> str:
    t = text.lower()
    if code == 429:
        return "daily" if ("per day" in t or "daily" in t or "per-day" in t) else "rate"
    if code in (401, 403):
        return "auth"
    if code == 402:
        return "paid"
    if code == 404:
        return "notfound"
    if code in (408, 500, 502, 503, 504):
        return "busy"
    return "other"


def compat_url(pid: str, cfg: dict) -> str:
    if COMPAT[pid][0]:
        return COMPAT[pid][0]
    base = (cfg.get("base_url") or os.environ.get("NAWAKU_BASE_URL") or "").strip().rstrip("/")
    return f"{base}/chat/completions" if base else ""


async def _compat(pid: str, key: str, model: str, prompt: str, settings: dict, url: str = "") -> str:
    url = url or COMPAT[pid][0]
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if pid == "openrouter":
        headers.update({"HTTP-Referer": os.environ.get("APP_PUBLIC_URL", "https://emergent.sh"), "X-Title": "OBE-RPS Smart Generator"})
    body = {"model": model, "temperature": max(0.0, min(1.0, float(settings.get("temperature") or 0.6))),
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]}
    tries = 2
    kind = "other"
    for attempt in range(1, tries + 1):
        try:
            async with httpx.AsyncClient(timeout=180) as c:
                r = await c.post(url, json=body, headers=headers)
            if r.status_code == 200:
                content = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                if content.strip():
                    return content
                kind = "other"
            else:
                kind = _http_kind(r.status_code, r.text)
                log.warning("%s %s attempt %s failed (%s): %s", pid, model, attempt, kind, r.text[:200])
            wait = _retry_wait(kind, r.text if r.status_code != 200 else "", attempt, tries)
        except httpx.TimeoutException:
            kind, wait = "timeout", None
        if wait is None:
            break
        await asyncio.sleep(wait)
    raise _ModelFailed(kind)


KIND_TEXT = {"daily": "kuota harian habis", "rate": "batas per menit", "busy": "server sibuk", "timeout": "tidak merespons",
             "auth": "API key tidak valid", "notfound": "model tidak ditemukan", "paid": "model berbayar/kredit habis",
             "nokey": "API key belum diisi", "disabled": "nonaktif", "cooldown": "jeda sementara", "notfree": "model bukan free tier", "noconfig": "Base URL/Model ID belum diisi", "other": "gagal"}


async def call_ai(prompt: str, settings: dict, session: str, only: str | None = None) -> tuple[str, str]:
    """Satu permintaan, provider dicoba berurutan (tidak paralel). Kembalikan (teks, label provider · model)."""
    tried = {}
    now = datetime.now(timezone.utc).timestamp()
    for p in provider_config(settings):
        pid = p["id"]
        if only and pid != only:
            continue
        if not only and not p.get("enabled", True):
            continue
        key = provider_key(pid, p, settings)
        if not key:
            tried[pid] = "nokey"
            continue
        if not only and _STATUS.get(pid, {}).get("cooldown_until", 0) > now:
            tried[pid] = "cooldown"
            continue
        model = settings.get("gemini_model") if pid == "gemini" else (p.get("model") or "").strip()
        if pid != "gemini" and not is_free_model(pid, model):
            tried[pid] = "notfree"
            continue
        if pid == "nawaku" and not (model and compat_url(pid, p)):
            tried[pid] = "noconfig"
            continue
        try:
            if pid == "gemini":
                text, model = await _gemini(prompt, settings, session, key)
            else:
                text = await _compat(pid, key, model, prompt, settings, compat_url(pid, p))
            _mark(pid, True, model=model)
            if tried:
                log.warning("AI fallback used: %s (%s); skipped %s", pid, model, tried)
            return text, f"{PROVIDER_NAMES[pid]} · {model}"
        except _ModelFailed as exc:
            _mark(pid, False, exc.kind, manual=bool(only))
            tried[pid] = exc.kind
    detail = "; ".join(f"{PROVIDER_NAMES[k]}: {KIND_TEXT.get(v, v)}" for k, v in tried.items()) or "tidak ada provider aktif"
    log.warning("AI providers failed: %s", detail)
    if set(tried.values()) <= {"daily", "rate", "cooldown", "paid", "nokey", "busy", "timeout"} and tried:
        raise AIError(f"Semua penyedia AI sedang terbatas. Hasil kerja Anda aman; coba lagi beberapa saat lagi.")
    raise AIError("Asisten AI belum dapat merespons. Silakan coba lagi beberapa saat lagi atau hubungi administrator.")


async def check_quota(user_id: str, settings: dict):
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    used = await db.ai_generations.count_documents({"user_id": user_id, "created_at": {"$gte": start}})
    limit = int(settings.get("daily_quota_per_user", 150))
    if used >= limit:
        raise AIError(f"Kuota harian AI Anda ({limit} permintaan) telah habis. Coba lagi besok.")
    return used, limit


def _num(v):
    try:
        return float(str(v).replace("%", "").replace(",", ".").strip())
    except ValueError:
        return 0.0


def rule_checks(rps: dict) -> list:
    out = []
    add = lambda ok, aspect, msg: out.append({"aspect": aspect, "status": "baik" if ok else "perlu perbaikan", "finding": msg})
    i = rps.get("identity", {})
    add(bool(i.get("course_name") and i.get("course_code")), "Identitas MK", "Nama dan kode mata kuliah " + ("lengkap" if i.get("course_name") and i.get("course_code") else "belum lengkap"))
    add(len(rps.get("cpl", [])) > 0, "CPL", f"{len(rps.get('cpl', []))} CPL dibebankan")
    add(len(rps.get("cpmk", [])) > 0, "CPMK", f"{len(rps.get('cpmk', []))} CPMK dirumuskan")
    cp_codes = {c.get("code") for c in rps.get("cpmk", [])}
    orphan = [s.get("code") for s in rps.get("sub_cpmk", []) if s.get("cpmk_code") not in cp_codes]
    add(len(rps.get("sub_cpmk", [])) > 0 and not orphan, "Sub-CPMK", f"{len(rps.get('sub_cpmk', []))} Sub-CPMK" + (f"; tidak terpetakan ke CPMK: {', '.join(orphan)}" if orphan else "; seluruhnya terpetakan ke CPMK"))
    unmapped = [c.get("code") for c in rps.get("cpmk", []) if not c.get("cpl_codes")]
    add(not unmapped, "Pemetaan CPL–CPMK", "Seluruh CPMK terpetakan ke CPL" if not unmapped else f"CPMK tanpa CPL: {', '.join(unmapped)}")
    wsum = sum(_num(w.get("weight")) for w in rps.get("weekly_plan", []))
    add(abs(wsum - 100) < 0.01, "Bobot Rencana Mingguan (H)", f"Total bobot = {wsum:g}%")
    asum = sum(_num(a.get("weight")) for a in rps.get("assessment_plan", []))
    add(abs(asum - 100) < 0.01, "Bobot Rancangan Penilaian (I)", f"Total bobot = {asum:g}%")
    rsum = sum(_num(a.get("weight")) for a in rps.get("rubric", []))
    add(abs(rsum - 100) < 0.01, "Bobot Rubrik (J)", f"Total bobot = {rsum:g}%")
    for k, label in (("exam_uts", "UTS"), ("exam_uas", "UAS")):
        qs = (rps.get(k) or {}).get("questions", [])
        filled = [q for q in qs if q.get("question")]
        qsum = sum(_num(q.get("weight")) for q in filled)
        nokey = [str(q.get("no")) for q in filled if not q.get("answer_key")]
        add(bool(filled) and abs(qsum - 100) < 0.01 and not nokey, f"Soal {label}", f"{len(filled)} soal, total bobot {qsum:g}%" + (f"; tanpa kunci: no {', '.join(nokey)}" if nokey else ""))
    weeks = rps.get("weekly_plan", [])
    known_sub = [x.get("code") for x in rps.get("sub_cpmk", []) if x.get("code")]
    planned = {c for w in weeks for c in (w.get("sub_cpmk_codes") or _codes(w.get("sub_cpmk", ""), known_sub))}
    missing = [c for c in known_sub if c not in planned]
    add(bool(known_sub) and not missing, "Cakupan Sub-CPMK di Rencana (H)", "Seluruh Sub-CPMK terjadwal" if known_sub and not missing else f"Belum terjadwal: {', '.join(missing) or 'Sub-CPMK belum ada'}")
    known_cp = [x.get("code") for x in rps.get("cpmk", []) if x.get("code")]
    measured = set()
    for k in ("exam_uts", "exam_uas"):
        for q in (rps.get(k) or {}).get("questions", []):
            codes = q.get("cpmk_codes") or _codes(q.get("cpmk", ""), known_cp + known_sub)
            measured.update(codes)
            measured.update(s.get("cpmk_code") for s in rps.get("sub_cpmk", []) if s.get("code") in codes)
    unmeasured = [c for c in known_cp if c not in measured]
    add(bool(known_cp) and not unmeasured, "CPMK terukur di UTS/UAS", "Seluruh CPMK diukur soal ujian" if known_cp and not unmeasured else f"Belum diukur: {', '.join(unmeasured) or 'CPMK belum ada'}")
    sums = weekly_component_sums(weeks)
    diff = [f"{a.get('component')} (I {_num(a.get('weight')):g}% vs H {sums.get(a.get('component'), 0):g}%)" for a in rps.get("assessment_plan", [])
            if abs(_num(a.get("weight")) - sums.get(a.get("component"), 0)) > 0.01]
    add(bool(sums) and not diff, "Sinkronisasi Bobot H–I", "Bobot per komponen pada H dan I sudah sama" if sums and not diff else ("Komponen penilaian belum ditetapkan pada rencana mingguan" if not sums else "Berbeda: " + "; ".join(diff)))
    empty_weeks = [w.get("week") for w in rps.get("weekly_plan", []) if not w.get("sub_cpmk") and not w.get("material")]
    add(not empty_weeks, "Kelengkapan Pertemuan", "Seluruh pertemuan terisi" if not empty_weeks else f"Pertemuan kosong: {', '.join(map(str, empty_weeks))}")
    return out


def normalize_weights(rows: list, key: str = "weight", sync: str = "") -> list:
    """Skalakan bobot agar total tepat 100 (metode sisa terbesar)."""
    vals = [_num(r.get(key)) for r in rows]
    total = sum(vals)
    if total <= 0 or abs(total - 100) < 0.01:
        return rows
    raw = [v * 100 / total for v in vals]
    base = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - base[i], reverse=True)[:100 - sum(base)]:
        base[i] += 1
    out = []
    for r, old, new in zip(rows, vals, base):
        r = dict(r)
        if str(r.get(key, "")).strip():
            r[key] = str(new)
            if sync and _num(r.get(sync)) == old:
                r[sync] = str(new)
        out.append(r)
    return out


def _question(n: int, q: dict, rps: dict) -> dict:
    known = [x.get("code") for x in rps.get("cpmk", []) + rps.get("sub_cpmk", [])]
    row = {"no": n + 1, **{k: str(q.get(k, "") or "") for k in ["question", "cpmk", "weight", "answer_key", "rubric", "max_score"]}}
    row["cpmk_codes"] = [str(c) for c in (q.get("cpmk_codes") or []) if str(c) in known] or _codes(row["cpmk"], known)
    return row


def apply_result(section: str, rps: dict, data: dict, opts: dict) -> dict:
    """Kembalikan field yang diperbarui pada dokumen RPS."""
    upd = {}
    if section == "cpl":
        upd["cpl"] = [{"code": str(c.get("code", "")), "description": str(c.get("description", ""))} for c in data.get("cpl", [])]
        upd["cpl_analysis"] = str(data.get("analysis", ""))
    elif section == "cp":
        upd["cpmk"] = [{"code": str(c.get("code", "")), "description": str(c.get("description", "")), "cpl_codes": [str(x) for x in c.get("cpl_codes", [])]} for c in data.get("cpmk", [])]
        upd["sub_cpmk"] = [{"code": str(c.get("code", "")), "description": str(c.get("description", "")), "cpmk_code": str(c.get("cpmk_code", ""))} for c in data.get("sub_cpmk", [])]
    elif section == "description":
        upd["description"] = str(data.get("description", ""))
    elif section == "materials":
        upd["materials"] = [{"topic": str(m.get("topic", "")), "scope": str(m.get("scope", ""))} for m in data.get("materials", [])]
    elif section == "references":
        upd["references"] = {"main": [str(x) for x in data.get("main", [])], "supporting": [str(x) for x in data.get("supporting", [])]}
    elif section == "weekly_plan":
        keys = ["week", "sub_cpmk", "material", "method", "activity", "time_allocation", "assessment", "weight", "reference", "component"]
        known = [x.get("code") for x in rps.get("sub_cpmk", [])]
        comps = _components(rps)
        rows = []
        for w in data.get("weekly_plan", []):
            row = {k: str(w.get(k, "") or "") for k in keys}
            codes = [str(c) for c in (w.get("sub_cpmk_codes") or []) if str(c) in known] or _codes(row["sub_cpmk"], known)
            row["sub_cpmk_codes"] = codes
            if row["component"] not in comps:
                row["component"] = ""
            rows.append(row)
        rows = normalize_weights(rows)
        targets = _targets(rps)
        if targets and all(r["component"] or not _num(r["weight"]) for r in rows):
            rows = scale_weeks_to_targets(rows, targets)
        upd["weekly_plan"] = rows
    elif section == "assessment":
        plan = normalize_weights([{k: str(a.get(k, "")) for k in ["component", "technique", "indicator", "weight"]} for a in data.get("assessment_plan", [])])
        sums = weekly_component_sums(rps.get("weekly_plan", []))
        if sums and abs(sum(sums.values()) - 100) < 0.01:
            plan = [{**a, "weight": f"{sums.get(a['component'], 0):g}"} for a in plan]
        upd["assessment_plan"] = plan
    elif section == "rubric":
        upd["rubric"] = normalize_weights([{k: str(a.get(k, "")) for k in ["aspect", "very_good", "good", "fair", "needs_improvement", "weight"]} for a in data.get("rubric", [])])
    elif section == "learning":
        le = data.get("learning_experience", {})
        upd["learning_experience"] = {k: str(le.get(k, "")) for k, _ in LEARNING_KEYS}
    elif section == "rules":
        upd["course_rules"] = [str(x) for x in data.get("course_rules", [])]
    elif section in ("uts", "uas"):
        key = f"exam_{section}"
        exam = dict(rps.get(key) or {})
        ident = dict(exam.get("identity") or {})
        for k in ("nature", "duration", "instructions"):
            if data.get("identity", {}).get(k):
                ident[k] = str(data["identity"][k])
        exam["identity"] = ident
        exam["questions"] = normalize_weights([_question(n, q, rps) for n, q in enumerate(data.get("questions", []))], sync="max_score")
        upd[key] = exam
    elif section == "question":
        key = f"exam_{opts.get('exam', 'uts')}"
        exam = dict(rps.get(key) or {})
        qs = list(exam.get("questions") or [])
        idx = int(opts.get("index", 0))
        while len(qs) <= idx:
            qs.append(empty_question(len(qs) + 1))
        q = data.get("question", {})
        qs[idx] = _question(idx, q, rps)
        exam["questions"] = qs
        upd[key] = exam
    elif section == "quality":
        rules = rule_checks(rps)
        ok = sum(1 for r in rules if r["status"] == "baik")
        rule_score = round(100 * ok / max(1, len(rules)))
        ai_score = int(_num(data.get("score")))
        upd["quality"] = {"score": round((rule_score + ai_score) / 2), "rule_score": rule_score, "ai_score": ai_score,
                          "summary": str(data.get("summary", "")), "rules": rules,
                          "findings": [{k: str(f.get(k, "")) for k in ["aspect", "status", "finding", "recommendation"]} for f in data.get("findings", [])],
                          "checked_at": now_iso()}
    return upd


async def snapshot(rps: dict, note: str):
    snap = {k: v for k, v in rps.items() if k not in ("_id",)}
    await db.rps_versions.insert_one({"id": new_id(), "rps_id": rps["id"], "user_id": rps["user_id"], "note": note,
                                      "created_at": now_iso(), "data": snap})


async def run_job(job_id: str):
    job = await db.ai_jobs.find_one({"id": job_id}, {"_id": 0})
    await db.ai_jobs.update_one({"id": job_id}, {"$set": {"status": "running", "updated_at": now_iso()}})
    try:
        settings = await get_settings()
        await check_quota(job["user_id"], settings)
        opts = job.get("options") or {}
        if job["kind"] == "tool":
            prompt = build_tool_prompt(opts["tool"], opts.get("topic", ""), opts.get("level", "S1"), opts.get("context", ""))
        else:
            rps = await db.rps.find_one({"id": job["rps_id"], "user_id": job["user_id"]}, {"_id": 0})
            if not rps:
                raise AIError("RPS tidak ditemukan")
            prompt = build_prompt(job["section"], rps, opts, settings)
        raw, used_model = await call_ai(prompt, settings, f"{job['user_id']}-{job_id}")
        gen_id = new_id()
        await db.ai_generations.insert_one({"id": gen_id, "user_id": job["user_id"], "rps_id": job.get("rps_id"), "section": job.get("section"),
                                            "kind": job["kind"], "options": opts, "raw": raw, "model": used_model, "created_at": now_iso()})
        try:
            data = parse_json(raw)
        except Exception:
            raise AIError("Respons AI tidak dapat dibaca. Hasil mentah tersimpan di riwayat AI; silakan coba lagi.")
        if job["kind"] == "tool":
            result = {"title": str(data.get("title", "")), "content": str(data.get("content", ""))}
            await db.ai_generations.update_one({"id": gen_id}, {"$set": {"result": result, "tool": opts.get("tool"), "topic": opts.get("topic")}})
        else:
            rps = await db.rps.find_one({"id": job["rps_id"], "user_id": job["user_id"]}, {"_id": 0})
            upd = apply_result(job["section"], rps, data, opts)
            if job["section"] != "quality":
                await snapshot(rps, f"Sebelum AI: {job['section']}")
            await db.rps.update_one({"id": rps["id"]}, {"$set": {**upd, "updated_at": now_iso()}})
            result = {"updated": list(upd.keys())}
        await db.ai_jobs.update_one({"id": job_id}, {"$set": {"status": "done", "result": result, "model": used_model, "generation_id": gen_id, "updated_at": now_iso()}})
    except AIError as exc:
        await db.ai_jobs.update_one({"id": job_id}, {"$set": {"status": "error", "error": str(exc), "updated_at": now_iso()}})
    except Exception as exc:  # noqa: BLE001
        log.exception("AI job failed")
        await db.ai_jobs.update_one({"id": job_id}, {"$set": {"status": "error", "error": f"Terjadi kesalahan: {str(exc)[:200]}", "updated_at": now_iso()}})
