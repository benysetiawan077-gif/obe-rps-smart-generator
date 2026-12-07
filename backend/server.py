import asyncio
import logging
import os
import re
from contextlib import suppress
from typing import Any, Optional

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from pymongo import ASCENDING, DESCENDING, IndexModel
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

from core import (ADMIN_ROLES, IN_ENV, RANK, ROLES, any_member, client, current_member, db, effective_role, get_settings, new_id,
                  now_iso, require_role, resolve_gemini_key)
from registration import reg_router
from clerk_auth import clerk_router
from rps_schema import SECTIONS, default_rps, section_progress, time_allocation
from ai_service import AIError, COMPAT, DEFAULT_PROVIDERS, active_provider, call_ai, provider_config, provider_status, run_job
from export_docx import build_docx
from export_html import build_html, build_pdf
from export_xlsx import build_xlsx
from storage import APP_NAME, get_object, init_storage, put_object

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

INDEXES: dict[str, list[IndexModel]] = {
    "users": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "rps": [IndexModel([("id", ASCENDING)], name="id", unique=True), IndexModel([("user_id", ASCENDING), ("updated_at", DESCENDING)], name="user_updated")],
    "rps_versions": [IndexModel([("rps_id", ASCENDING), ("created_at", DESCENDING)], name="rps_created")],
    "ai_jobs": [IndexModel([("id", ASCENDING)], name="id", unique=True)],
    "ai_generations": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_created")],
    "master": [IndexModel([("user_id", ASCENDING), ("kind", ASCENDING)], name="user_kind")],
    "files": [IndexModel([("storage_path", ASCENDING)], name="path")],
    "institutions": [IndexModel([("id", ASCENDING)], name="id", unique=True), IndexModel([("name_key", ASCENDING)], name="name_key")],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:  # noqa: BLE001
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)


app = FastAPI(title="OBE-RPS Smart Generator")
api = APIRouter(prefix="/api")
MASTER_KINDS = {"institutions", "graduate_profiles", "cpl", "courses", "lecturers", "references", "academic_years"}
SECTION_KEYS = {"cpl", "cp", "description", "materials", "references", "weekly_plan", "assessment", "rubric", "learning", "rules", "uts", "uas", "question", "quality"}
TOOLS = {"bahan_ajar", "diskusi", "studi_kasus", "soal", "rubrik", "analisis_cpl"}
EDITABLE = {"identity", "authorization", "authorization_labels", "cpl", "cpmk", "sub_cpmk", "cpl_analysis", "description", "materials",
            "references", "lecturers", "prerequisite_courses", "weekly_plan", "assessment_plan", "rubric", "learning_experience",
            "course_rules", "endorsement", "endorsement_labels", "exam_uts", "exam_uas", "show_notes", "title", "status", "graduate_profile"}


async def own_rps(rps_id: str, member: dict) -> dict:
    doc = await db.rps.find_one({"id": rps_id, "user_id": member["user_id"], "deleted": {"$ne": True}}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "RPS tidak ditemukan")
    return doc


def summary(doc: dict) -> dict:
    i = doc.get("identity", {})
    return {"id": doc["id"], "title": doc.get("title"), "status": doc.get("status", "draft"), "course_name": i.get("course_name"),
            "course_code": i.get("course_code"), "level": i.get("level"), "study_program": i.get("study_program"),
            "semester": i.get("semester"), "academic_year": i.get("academic_year"), "updated_at": doc.get("updated_at"),
            "created_at": doc.get("created_at"), "quality_score": (doc.get("quality") or {}).get("score"), "progress": section_progress(doc)}


# ---------- Akun ----------
@api.get("/")
async def root():
    return {"app": "OBE-RPS Smart Generator", "status": "ok"}


@api.get("/me")
async def me(member: dict = Depends(any_member)):
    profile = await db.profiles.find_one({"user_id": member["user_id"]}, {"_id": 0}) or {}
    settings = await get_settings()
    is_admin = member["role"] in ADMIN_ROLES
    return {"user_id": member["user_id"], "role": member["role"], "email": member.get("email"), "name": member.get("name"),
            "registration_status": (member.get("registration") or {}).get("status", ""),
            "profile": profile, "ai_ready": bool(active_provider(settings)), "model": active_provider(settings) if is_admin else "",
            "sks": settings.get("sks")}


class ProfileIn(BaseModel):
    full_name: str = ""
    nidn: str = ""
    nip: str = ""
    email: str = ""
    phone: str = ""
    institution: str = ""
    faculty: str = ""
    study_program: str = ""
    expertise: str = ""
    academic_rank: str = ""


@api.put("/profile")
async def update_profile(body: ProfileIn, member: dict = Depends(current_member)):
    data = {**body.model_dump(), "user_id": member["user_id"], "updated_at": now_iso()}
    current = await db.profiles.find_one({"user_id": member["user_id"]}, {"_id": 0, "institution_id": 1, "institution": 1}) or {}
    if current.get("institution_id"):
        data["institution"] = current.get("institution", "")
    await db.profiles.update_one({"user_id": member["user_id"]}, {"$set": data}, upsert=True)
    return data


# ---------- Data master ----------
@api.get("/master/{kind}")
async def list_master(kind: str, member: dict = Depends(current_member)):
    if kind not in MASTER_KINDS:
        raise HTTPException(404, "Jenis data tidak dikenal")
    return await db.master.find({"user_id": member["user_id"], "kind": kind, "deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(1000)


class MasterIn(BaseModel):
    data: dict[str, Any]


@api.post("/master/{kind}")
async def create_master(kind: str, body: MasterIn, member: dict = Depends(current_member)):
    if kind not in MASTER_KINDS:
        raise HTTPException(404, "Jenis data tidak dikenal")
    doc = {"id": new_id(), "user_id": member["user_id"], "kind": kind, "data": body.data, "created_at": now_iso(), "updated_at": now_iso()}
    await db.master.insert_one(dict(doc))
    return doc


@api.put("/master/{kind}/{item_id}")
async def update_master(kind: str, item_id: str, body: MasterIn, member: dict = Depends(current_member)):
    res = await db.master.update_one({"id": item_id, "kind": kind, "user_id": member["user_id"]}, {"$set": {"data": body.data, "updated_at": now_iso()}})
    if not res.matched_count:
        raise HTTPException(404, "Data tidak ditemukan")
    return {"ok": True}


@api.delete("/master/{kind}/{item_id}")
async def delete_master(kind: str, item_id: str, member: dict = Depends(current_member)):
    res = await db.master.update_one({"id": item_id, "kind": kind, "user_id": member["user_id"]}, {"$set": {"deleted": True}})
    if not res.matched_count:
        raise HTTPException(404, "Data tidak ditemukan")
    return {"ok": True}


# ---------- Berkas (logo) ----------
@api.post("/uploads/logo")
async def upload_logo(file: UploadFile = File(...), member: dict = Depends(any_member)):
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    types = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
    if ext not in types:
        raise HTTPException(400, "Format logo harus PNG atau JPG")
    data = await file.read()
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(400, "Ukuran logo maksimal 2 MB")
    path = f"{APP_NAME}/uploads/{member['user_id']}/{new_id()}.{ext}"
    try:
        result = await run_in_threadpool(put_object, path, data, types[ext])
    except Exception as exc:  # noqa: BLE001
        logger.error("upload failed: %s", exc)
        raise HTTPException(502, "Gagal mengunggah logo. Coba lagi.")
    await db.files.insert_one({"id": new_id(), "user_id": member["user_id"], "storage_path": result["path"], "original_filename": file.filename,
                               "content_type": types[ext], "size": len(data), "is_deleted": False, "created_at": now_iso()})
    return {"path": result["path"]}


async def load_logo(path: str, user_id: str):
    if not path:
        return None, "image/png"
    rec = await db.files.find_one({"storage_path": path, "is_deleted": False, "$or": [{"user_id": user_id}, {"shared": True}]}, {"_id": 0})
    if not rec:
        return None, "image/png"
    try:
        data, _ = await run_in_threadpool(get_object, path)
        return data, rec.get("content_type", "image/png")
    except Exception as exc:  # noqa: BLE001
        logger.error("logo fetch failed: %s", exc)
        return None, "image/png"


@api.get("/files/{path:path}")
async def get_file(path: str, member: dict = Depends(any_member)):
    data, ctype = await load_logo(path, member["user_id"])
    if data is None:
        raise HTTPException(404, "Berkas tidak ditemukan")
    return Response(content=data, media_type=ctype)


# ---------- RPS ----------
class RpsCreate(BaseModel):
    identity: dict[str, Any] = {}
    weeks: int = 16
    cpl: list[dict] = []
    title: Optional[str] = None
    authorization: Optional[dict] = None
    endorsement: Optional[dict] = None
    graduate_profile: str = ""


@api.get("/rps")
async def list_rps(q: str = "", level: str = "", member: dict = Depends(current_member)):
    flt: dict = {"user_id": member["user_id"], "deleted": {"$ne": True}}
    if level:
        flt["identity.level"] = level
    if q:
        rx = {"$regex": re.escape(q), "$options": "i"}
        flt["$or"] = [{"identity.course_name": rx}, {"identity.course_code": rx}, {"title": rx}, {"identity.study_program": rx}]
    docs = await db.rps.find(flt, {"_id": 0}).sort("updated_at", -1).to_list(500)
    return [summary(d) for d in docs]


@api.post("/rps")
async def create_rps(body: RpsCreate, member: dict = Depends(current_member)):
    settings = await get_settings()
    profile = await db.profiles.find_one({"user_id": member["user_id"]}, {"_id": 0}) or {}
    inst = await db.institutions.find_one({"id": profile.get("institution_id") or "-", "status": "approved"}, {"_id": 0}) or {}
    address = ", ".join(x for x in [inst.get("address"), inst.get("city"), inst.get("province")] if x)
    ident = dict(body.identity)
    for k, v in (("institution", inst.get("name")), ("logo_path", inst.get("logo_path")), ("institution_address", address),
                 ("faculty", profile.get("faculty")), ("study_program", profile.get("study_program"))):
        if v and not ident.get(k):
            ident[k] = v
    base = default_rps(ident, settings["sks"], body.weeks)
    base["cpl"] = [{"code": str(c.get("code", "")), "description": str(c.get("description", ""))} for c in body.cpl if c.get("description") or c.get("code")]
    for k in ("authorization", "endorsement"):
        val = getattr(body, k)
        if val:
            base[k] = {**base[k], **val}
    base["graduate_profile"] = body.graduate_profile
    doc = {**base, "id": new_id(), "user_id": member["user_id"], "status": "draft",
           "title": body.title or f"RPS {base['identity'].get('course_name') or 'Tanpa Judul'}",
           "created_at": now_iso(), "updated_at": now_iso()}
    await db.rps.insert_one(dict(doc))
    return {k: v for k, v in doc.items() if k != "_id"}


@api.get("/rps/{rps_id}")
async def get_rps(rps_id: str, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    return {**doc, "progress": section_progress(doc)}


class RpsUpdate(BaseModel):
    data: dict[str, Any]
    note: str = ""
    snapshot: bool = False


@api.put("/rps/{rps_id}")
async def update_rps(rps_id: str, body: RpsUpdate, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    upd = {k: v for k, v in body.data.items() if k in EDITABLE}
    if body.snapshot:
        await db.rps_versions.insert_one({"id": new_id(), "rps_id": rps_id, "user_id": member["user_id"], "note": body.note or "Simpan manual",
                                          "created_at": now_iso(), "data": doc})
    upd["updated_at"] = now_iso()
    await db.rps.update_one({"id": rps_id, "user_id": member["user_id"]}, {"$set": upd})
    new = await own_rps(rps_id, member)
    return {**new, "progress": section_progress(new)}


@api.delete("/rps/{rps_id}")
async def delete_rps(rps_id: str, member: dict = Depends(current_member)):
    await own_rps(rps_id, member)
    await db.rps.update_one({"id": rps_id, "user_id": member["user_id"]}, {"$set": {"deleted": True, "deleted_at": now_iso()}})
    return {"ok": True}


class DuplicateIn(BaseModel):
    semester: str = ""
    academic_year: str = ""
    reset_exams: bool = False
    reset_signatures: bool = True


@api.post("/rps/{rps_id}/duplicate")
async def duplicate_rps(rps_id: str, body: DuplicateIn, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    new = {k: v for k, v in doc.items() if k not in ("_id", "quality")}
    new["id"] = new_id()
    new["identity"] = {**doc.get("identity", {})}
    if body.semester:
        new["identity"]["semester"] = body.semester
    if body.academic_year:
        new["identity"]["academic_year"] = body.academic_year
    if body.reset_signatures:
        for k in ("authorization", "endorsement"):
            new[k] = {s: {**v, "date": ""} for s, v in (doc.get(k) or {}).items()}
    if body.reset_exams:
        from rps_schema import empty_exam
        new["exam_uts"], new["exam_uas"] = empty_exam("uts"), empty_exam("uas")
    new["title"] = f"{doc.get('title', 'RPS')} (Salinan{' ' + body.academic_year if body.academic_year else ''})"
    new["status"] = "draft"
    new["quality"] = None
    new["created_at"] = new["updated_at"] = now_iso()
    await db.rps.insert_one(dict(new))
    return summary(new)


@api.get("/rps/{rps_id}/versions")
async def list_versions(rps_id: str, member: dict = Depends(current_member)):
    await own_rps(rps_id, member)
    return await db.rps_versions.find({"rps_id": rps_id, "user_id": member["user_id"]}, {"_id": 0, "data": 0}).sort("created_at", -1).to_list(100)


@api.post("/rps/{rps_id}/versions/{vid}/restore")
async def restore_version(rps_id: str, vid: str, member: dict = Depends(current_member)):
    cur = await own_rps(rps_id, member)
    ver = await db.rps_versions.find_one({"id": vid, "rps_id": rps_id, "user_id": member["user_id"]}, {"_id": 0})
    if not ver:
        raise HTTPException(404, "Versi tidak ditemukan")
    await db.rps_versions.insert_one({"id": new_id(), "rps_id": rps_id, "user_id": member["user_id"], "note": "Sebelum pemulihan versi", "created_at": now_iso(), "data": cur})
    data = {k: v for k, v in ver["data"].items() if k in EDITABLE or k == "quality"}
    data["updated_at"] = now_iso()
    await db.rps.update_one({"id": rps_id, "user_id": member["user_id"]}, {"$set": data})
    return {"ok": True}


@api.get("/rps/{rps_id}/time-allocation")
async def get_time_alloc(rps_id: str, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    settings = await get_settings()
    i = doc.get("identity", {})
    return {"value": time_allocation(i.get("sks_t"), i.get("sks_p"), settings["sks"]), "config": settings["sks"]}


# ---------- AI ----------
class GenerateIn(BaseModel):
    section: str
    instruction: str = ""
    num_questions: int = 5
    exam: str = "uts"
    index: int = 0


async def start_job(member: dict, kind: str, rps_id: Optional[str], section: Optional[str], options: dict) -> dict:
    job = {"id": new_id(), "user_id": member["user_id"], "rps_id": rps_id, "kind": kind, "section": section, "options": options,
           "status": "pending", "created_at": now_iso(), "updated_at": now_iso()}
    await db.ai_jobs.insert_one(dict(job))
    asyncio.create_task(run_job(job["id"]))
    return {k: v for k, v in job.items() if k != "_id"}


@api.post("/rps/{rps_id}/generate")
async def generate_section(rps_id: str, body: GenerateIn, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    if body.section == "question" and not 0 <= body.index < len((doc.get(f"exam_{body.exam}") or {}).get("questions", [])):
        raise HTTPException(400, "Nomor soal tidak ditemukan")
    if body.section not in SECTION_KEYS:
        raise HTTPException(400, "Bagian tidak dikenal")
    if body.exam not in ("uts", "uas"):
        raise HTTPException(400, "Jenis ujian tidak dikenal")
    return await start_job(member, "rps", rps_id, body.section, body.model_dump())


class ToolIn(BaseModel):
    tool: str
    topic: str
    level: str = "S1"
    context: str = ""


@api.post("/ai/tools")
async def ai_tool(body: ToolIn, member: dict = Depends(current_member)):
    if body.tool not in TOOLS:
        raise HTTPException(400, "Alat tidak dikenal")
    if not body.topic.strip():
        raise HTTPException(400, "Topik wajib diisi")
    return await start_job(member, "tool", None, None, body.model_dump())


@api.get("/ai/jobs/{job_id}")
async def get_job(job_id: str, member: dict = Depends(current_member)):
    job = await db.ai_jobs.find_one({"id": job_id, "user_id": member["user_id"]}, {"_id": 0})
    if not job:
        raise HTTPException(404, "Proses tidak ditemukan")
    if member.get("role") not in ADMIN_ROLES:
        job.pop("model", None)
    return job


@api.get("/ai/history")
async def ai_history(kind: str = "", member: dict = Depends(current_member)):
    flt = {"user_id": member["user_id"]}
    if kind:
        flt["kind"] = kind
    return await db.ai_generations.find(flt, {"_id": 0}).sort("created_at", -1).to_list(100)


@api.get("/ai/usage")
async def ai_usage(member: dict = Depends(current_member)):
    from ai_service import check_quota
    settings = await get_settings()
    try:
        used, limit = await check_quota(member["user_id"], settings)
    except AIError:
        limit = int(settings.get("daily_quota_per_user", 150))
        used = limit
    return {"used": used, "limit": limit, "ai_ready": bool(resolve_gemini_key(settings))}


# ---------- Pratinjau & ekspor ----------
def _fname(doc, ext):
    i = doc.get("identity", {})
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", f"RPS_{i.get('course_code') or ''}_{i.get('course_name') or 'Dokumen'}").strip("_")
    return f"{base}.{ext}"


@api.get("/rps/{rps_id}/preview")
async def preview(rps_id: str, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    logo, ctype = await load_logo(doc.get("identity", {}).get("logo_path"), member["user_id"])
    return Response(content=build_html(doc, logo, ctype, screen=True), media_type="text/html")


@api.get("/rps/{rps_id}/export/{fmt}")
async def export(rps_id: str, fmt: str, member: dict = Depends(current_member)):
    doc = await own_rps(rps_id, member)
    logo, ctype = await load_logo(doc.get("identity", {}).get("logo_path"), member["user_id"])
    if fmt == "docx":
        data = await run_in_threadpool(build_docx, doc, logo)
        mt = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif fmt == "pdf":
        data = await run_in_threadpool(build_pdf, doc, logo, ctype)
        mt = "application/pdf"
    elif fmt == "xlsx":
        data = await run_in_threadpool(build_xlsx, doc)
        mt = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise HTTPException(400, "Format tidak didukung")
    await db.export_logs.insert_one({"id": new_id(), "user_id": member["user_id"], "rps_id": rps_id, "format": fmt, "created_at": now_iso()})
    return Response(content=data, media_type=mt, headers={"Content-Disposition": f'attachment; filename="{_fname(doc, fmt)}"'})


@api.get("/stats")
async def stats(member: dict = Depends(current_member)):
    uid = member["user_id"]
    docs = await db.rps.find({"user_id": uid, "deleted": {"$ne": True}}, {"_id": 0}).sort("updated_at", -1).to_list(500)
    scores = [(d.get("quality") or {}).get("score") for d in docs if (d.get("quality") or {}).get("score") is not None]
    by_level = {lv: sum(1 for d in docs if d.get("identity", {}).get("level") == lv) for lv in ("S1", "S2", "S3")}
    complete = sum(1 for d in docs if section_progress(d)["filled"] == section_progress(d)["total"])
    return {"total": len(docs), "complete": complete, "avg_quality": round(sum(scores) / len(scores)) if scores else None,
            "by_level": by_level, "courses": len({d.get("identity", {}).get("course_code") for d in docs if d.get("identity", {}).get("course_code")}),
            "ai_generations": await db.ai_generations.count_documents({"user_id": uid}),
            "exports": await db.export_logs.count_documents({"user_id": uid}),
            "recent": [summary(d) for d in docs[:6]], "sections": [{"key": k, "title": t} for k, t in SECTIONS]}


# ---------- Admin ----------
def _mask(key: str) -> str:
    return f"••••••••{key[-4:]}" if key else ""


@api.get("/admin/settings")
async def admin_get_settings(admin: dict = Depends(require_role("super_admin"))):
    s = await get_settings()
    own = s.get("gemini_api_key") or ""
    providers = [{**{k: v for k, v in p.items() if k != "api_key"}, "api_key_masked": _mask(p.get("api_key") or ""),
                  "has_env_key": bool(os.environ.get(COMPAT[p["id"]][1])) if p["id"] in COMPAT else bool(os.environ.get("GEMINI_API_KEY")),
                  "has_env_base_url": p["id"] == "nawaku" and bool(os.environ.get("NAWAKU_BASE_URL"))}
                 for p in provider_config(s)]
    return {**{k: v for k, v in s.items() if k not in ("gemini_api_key", "providers")}, "gemini_api_key_masked": _mask(own),
            "has_custom_key": bool(own), "has_env_key": bool(os.environ.get("GEMINI_API_KEY")),
            "providers": providers, "provider_status": provider_status(s)}


class SettingsIn(BaseModel):
    gemini_api_key: Optional[str] = None
    clear_api_key: bool = False
    gemini_model: Optional[str] = None
    fallback_model: Optional[str] = None
    available_models: Optional[list[str]] = None
    temperature: Optional[float] = None
    daily_quota_per_user: Optional[int] = None
    max_retries: Optional[int] = None
    sks: Optional[dict[str, int]] = None
    regulations: Optional[list[dict]] = None
    providers: Optional[dict[str, dict]] = None


@api.put("/admin/settings")
async def admin_put_settings(body: SettingsIn, admin: dict = Depends(require_role("super_admin"))):
    current = await get_settings()
    upd = {k: v for k, v in body.model_dump().items() if v is not None and k not in ("gemini_api_key", "clear_api_key", "providers")}
    if body.providers:
        saved = dict(current.get("providers") or {})
        for pid, cfg in body.providers.items():
            if pid not in DEFAULT_PROVIDERS:
                continue
            old = {**DEFAULT_PROVIDERS.get(pid, {}), **(saved.get(pid) or {})}
            new = {"enabled": bool(cfg.get("enabled", old.get("enabled", True))), "priority": int(cfg.get("priority") or old.get("priority") or 9)}
            if pid != "gemini":
                new["model"] = str(cfg.get("model") or old.get("model") or "").strip()
                key = str(cfg.get("api_key") or "").strip()
                new["api_key"] = "" if cfg.get("clear_api_key") else (key or old.get("api_key", ""))
            if pid == "nawaku":
                url = str(cfg.get("base_url") if cfg.get("base_url") is not None else old.get("base_url", "")).strip().rstrip("/")
                if url and not url.startswith("https://"):
                    raise HTTPException(400, "Base URL Nawaku harus diawali https://")
                new["base_url"] = url
            saved[pid] = new
        upd["providers"] = saved
    if body.gemini_api_key and body.gemini_api_key.strip():
        upd["gemini_api_key"] = body.gemini_api_key.strip()
    if body.clear_api_key:
        upd["gemini_api_key"] = ""
    if "daily_quota_per_user" in upd:
        upd["daily_quota_per_user"] = max(1, upd["daily_quota_per_user"])
    if "max_retries" in upd:
        upd["max_retries"] = max(1, min(5, upd["max_retries"]))
    if "regulations" in upd:
        upd["regulations"] = [{"id": r.get("id") or new_id(), "title": str(r.get("title", "")), "note": str(r.get("note", "")), "active": bool(r.get("active", True))} for r in upd["regulations"] if str(r.get("title", "")).strip()]
    upd["updated_at"] = now_iso()
    await db.settings.update_one({"id": "global"}, {"$set": upd}, upsert=True)
    return await admin_get_settings(admin)


@api.post("/admin/test-ai")
async def admin_test_ai(provider: str = "", admin: dict = Depends(require_role("super_admin"))):
    settings = await get_settings()
    try:
        out, used = await call_ai('Balas hanya dengan JSON {"status":"ok","pesan":"Koneksi berhasil"}', {**settings, "max_retries": 1}, f"test-{new_id()}", only=provider or None)
        return {"ok": True, "model": used, "provider": provider or "auto", "response": out[:300], "provider_status": provider_status(settings)}
    except AIError as exc:
        return {"ok": False, "provider": provider or "auto", "error": str(exc), "provider_status": provider_status(settings)}


@api.get("/admin/overview")
async def admin_overview(admin: dict = Depends(require_role("admin"))):
    return {"users": await db.users.count_documents(IN_ENV), "rps": await db.rps.count_documents({"deleted": {"$ne": True}}),
            "ai_generations": await db.ai_generations.count_documents({}),
            "ai_errors": await db.ai_jobs.count_documents({"status": "error"}), "exports": await db.export_logs.count_documents({})}


@api.get("/users")
async def list_users(admin: dict = Depends(require_role("admin"))):
    people = await db.users.find(IN_ENV, {"_id": 0}).to_list(1000)
    return {"roles": [r for r in ROLES if RANK[r] <= RANK[admin["role"]]],
            "users": [{**p, "role": effective_role(p.get("role"))} for p in people]}


class RoleIn(BaseModel):
    role: str


@api.patch("/users/{user_id}/role")
async def set_role(user_id: str, body: RoleIn, admin: dict = Depends(require_role("super_admin"))):
    if body.role not in ROLES or RANK[body.role] > RANK[admin["role"]]:
        raise HTTPException(403, "Akses tidak diizinkan")
    target = await db.users.find_one({"user_id": user_id, **IN_ENV}, {"_id": 0})
    if target is None:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if (effective_role(target.get("role")) == "super_admin" and body.role != "super_admin"
            and await db.users.count_documents({"role": "super_admin", **IN_ENV}) <= 1):
        raise HTTPException(409, "Minimal harus ada satu Super Administrator")
    await db.users.update_one({"user_id": user_id}, {"$set": {"role": body.role}})
    return {"user_id": user_id, "role": body.role}


app.include_router(api)
app.include_router(reg_router)
app.include_router(clerk_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    app.state.index_task = asyncio.create_task(ensure_indexes())
    from core import RETIRED_ROLES
    for old, new in RETIRED_ROLES.items():
        await db.users.update_many({"role": old}, {"$set": {"role": new}})
    if not await db.migrations.find_one({"id": "multi_institution_v1"}):
        admins = [e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()]
        for e in admins:
            await db.users.update_many({"role": "admin", "email": {"$regex": f"^{re.escape(e)}$", "$options": "i"}}, {"$set": {"role": "super_admin"}})
        await db.users.update_many({"role": "dosen"}, {"$set": {"role": "pendaftar"}})
        await db.migrations.insert_one({"id": "multi_institution_v1", "at": now_iso()})
    await db.ai_jobs.update_many({"status": {"$in": ["pending", "running"]}},
                                 {"$set": {"status": "error", "error": "Proses terputus karena server dimulai ulang. Silakan ulangi.", "updated_at": now_iso()}})
    try:
        await run_in_threadpool(init_storage)
    except Exception as exc:  # noqa: BLE001
        logger.error("Storage init failed: %s", exc)


@app.on_event("shutdown")
async def shutdown():
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()
