import asyncio
import re
from typing import Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import any_member, db, new_id, now_iso, require_role
from emailer import notify

reg_router = APIRouter(prefix="/api")
INST_FIELDS = ("name", "type", "address", "city", "province", "website", "logo_path")
INST_TYPES = ["Universitas", "Institut", "Sekolah Tinggi", "Politeknik", "Akademi", "Akademi Komunitas"]
PUBLIC = {"_id": 0, "name_key": 0, "site_key": 0}


def name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def site_key(url: str) -> str:
    url = (url or "").strip().lower()
    if not url:
        return ""
    host = urlparse(url if "://" in url else f"https://{url}").hostname or ""
    return host[4:] if host.startswith("www.") else host


class InstitutionIn(BaseModel):
    name: str
    type: str = ""
    address: str = ""
    city: str = ""
    province: str = ""
    website: str = ""
    logo_path: str = ""


class RegistrationIn(BaseModel):
    full_name: str
    phone: str
    academic_rank: str = ""
    nidn: str = ""
    faculty: str
    study_program: str
    institution_id: Optional[str] = None
    new_institution: Optional[InstitutionIn] = None


class ReasonIn(BaseModel):
    reason: str = ""


class MergeIn(BaseModel):
    target_id: str


def _clean_inst(body: InstitutionIn) -> dict:
    data = {k: str(getattr(body, k) or "").strip() for k in INST_FIELDS}
    if len(data["name"]) < 5:
        raise HTTPException(400, "Nama resmi perguruan tinggi wajib diisi")
    return data


async def find_duplicate(data: dict, exclude_id: str = "") -> Optional[dict]:
    keys = [{"name_key": name_key(data["name"])}]
    if site_key(data.get("website")):
        keys.append({"site_key": site_key(data["website"])})
    return await db.institutions.find_one({"$or": keys, "status": {"$in": ["approved", "pending"]}, "id": {"$ne": exclude_id}}, PUBLIC)


async def _inst(inst_id: str) -> Optional[dict]:
    return await db.institutions.find_one({"id": inst_id}, PUBLIC) if inst_id else None


async def try_activate(uid: str) -> bool:
    user = await db.users.find_one({"user_id": uid}, {"_id": 0})
    reg = (user or {}).get("registration") or {}
    inst = await _inst(reg.get("institution_id"))
    if reg.get("status") != "approved" or not inst or inst.get("status") != "approved":
        return False
    await db.profiles.update_one({"user_id": uid}, {"$set": {"institution_id": inst["id"], "institution": inst["name"], "updated_at": now_iso()}}, upsert=True)
    res = await db.users.update_one({"user_id": uid, "role": "pendaftar"}, {"$set": {"role": "dosen", "activated_at": now_iso()}})
    if res.modified_count:
        asyncio.create_task(notify(user.get("email"), reg.get("full_name"), "Akun Anda telah aktif", "Pendaftaran disetujui",
                                   [f"Pendaftaran Anda sebagai dosen {inst['name']} telah diverifikasi.",
                                    "Akun Anda kini aktif. Silakan masuk kembali ke OBE-RPS SMART GENERATOR untuk mulai menyusun RPS."]))
    return True


def _reject_mail(user: dict, reason: str):
    reg = user.get("registration") or {}
    asyncio.create_task(notify(user.get("email"), reg.get("full_name"), "Pendaftaran perlu diperbaiki", "Pendaftaran belum disetujui",
                               [f"Alasan: {reason or '-'}", "Silakan masuk kembali, perbaiki data pendaftaran, lalu kirim ulang."]))


# ---------- Pendaftar ----------
@reg_router.get("/institutions")
async def search_institutions(q: str = "", member: dict = Depends(any_member)):
    flt: dict = {"status": "approved"}
    if q.strip():
        flt["name"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    return await db.institutions.find(flt, PUBLIC).sort("name", 1).to_list(20)


@reg_router.get("/registration")
async def my_registration(member: dict = Depends(any_member)):
    user = await db.users.find_one({"user_id": member["user_id"]}, {"_id": 0}) or {}
    reg = user.get("registration") or {}
    return {"role": member["role"], "email": member.get("email"), "registration": reg, "institution": await _inst(reg.get("institution_id")),
            "institution_types": INST_TYPES}


@reg_router.post("/registration")
async def submit_registration(body: RegistrationIn, member: dict = Depends(any_member)):
    if member["role"] != "pendaftar":
        raise HTTPException(400, "Akun Anda sudah aktif")
    uid = member["user_id"]
    for f, label in (("full_name", "Nama lengkap"), ("phone", "Nomor HP"), ("faculty", "Fakultas"), ("study_program", "Program studi")):
        if not str(getattr(body, f) or "").strip():
            raise HTTPException(400, f"{label} wajib diisi")
    if body.new_institution:
        data = _clean_inst(body.new_institution)
        own = await db.institutions.find_one({"submitted_by": uid, "status": "pending"}, {"_id": 0, "id": 1})
        dup = await find_duplicate(data, own["id"] if own else "")
        if dup:
            raise HTTPException(409, f"Perguruan tinggi \"{dup['name']}\" sudah terdaftar. Silakan pilih dari daftar.")
        fields = {**data, "name_key": name_key(data["name"]), "site_key": site_key(data["website"]), "updated_at": now_iso()}
        if own:
            inst_id = own["id"]
            await db.institutions.update_one({"id": inst_id}, {"$set": fields})
        else:
            inst_id = new_id()
            await db.institutions.insert_one({**fields, "id": inst_id, "status": "pending", "submitted_by": uid, "created_at": now_iso()})
        if data["logo_path"]:
            await db.files.update_one({"storage_path": data["logo_path"], "user_id": uid}, {"$set": {"shared": True}})
    else:
        inst = await _inst(body.institution_id or "")
        if not inst or inst["status"] != "approved":
            raise HTTPException(400, "Pilih perguruan tinggi dari daftar atau ajukan perguruan tinggi baru")
        inst_id = inst["id"]
        await db.institutions.update_many({"submitted_by": uid, "status": "pending"},
                                          {"$set": {"status": "rejected", "reject_reason": "Dibatalkan: pendaftar memilih perguruan tinggi lain", "updated_at": now_iso()}})
    reg = {k: str(getattr(body, k) or "").strip() for k in ("full_name", "phone", "academic_rank", "nidn", "faculty", "study_program")}
    reg.update({"institution_id": inst_id, "status": "pending", "submitted_at": now_iso(), "reject_reason": "", "new_institution": bool(body.new_institution)})
    await db.users.update_one({"user_id": uid}, {"$set": {"registration": reg, "name": reg["full_name"]}})
    await db.profiles.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": member.get("email") or "", "full_name": reg["full_name"], "phone": reg["phone"],
                                                              "academic_rank": reg["academic_rank"], "nidn": reg["nidn"], "faculty": reg["faculty"],
                                                              "study_program": reg["study_program"], "updated_at": now_iso()}}, upsert=True)
    return {"ok": True, "registration": reg}


# ---------- Verifikasi (Administrator & Super Administrator) ----------
@reg_router.get("/admin/registrations")
async def list_registrations(status: str = "pending", admin: dict = Depends(require_role("admin"))):
    flt: dict = {"registration": {"$exists": True}}
    if status:
        flt["registration.status"] = status
    users = await db.users.find(flt, {"_id": 0}).sort("registration.submitted_at", -1).to_list(500)
    ids = {u["registration"].get("institution_id") for u in users}
    insts = {i["id"]: i for i in await db.institutions.find({"id": {"$in": list(ids)}}, PUBLIC).to_list(500)}
    return [{"user_id": u["user_id"], "email": u.get("email"), "role": u.get("role"), "registration": u["registration"],
             "institution": insts.get(u["registration"].get("institution_id"))} for u in users]


@reg_router.post("/admin/registrations/{uid}/approve")
async def approve_registration(uid: str, admin: dict = Depends(require_role("admin"))):
    res = await db.users.update_one({"user_id": uid, "registration": {"$exists": True}},
                                    {"$set": {"registration.status": "approved", "registration.reviewed_by": admin["user_id"], "registration.reviewed_at": now_iso(), "registration.reject_reason": ""}})
    if not res.matched_count:
        raise HTTPException(404, "Pendaftar tidak ditemukan")
    return {"ok": True, "activated": await try_activate(uid)}


@reg_router.post("/admin/registrations/{uid}/reject")
async def reject_registration(uid: str, body: ReasonIn, admin: dict = Depends(require_role("admin"))):
    if not body.reason.strip():
        raise HTTPException(400, "Alasan penolakan wajib diisi")
    user = await db.users.find_one({"user_id": uid, "role": "pendaftar", "registration": {"$exists": True}}, {"_id": 0})
    if not user:
        raise HTTPException(404, "Pendaftar tidak ditemukan atau akun sudah aktif")
    await db.users.update_one({"user_id": uid}, {"$set": {"registration.status": "rejected", "registration.reject_reason": body.reason.strip(),
                                                          "registration.reviewed_by": admin["user_id"], "registration.reviewed_at": now_iso()}})
    _reject_mail(user, body.reason.strip())
    return {"ok": True}


@reg_router.get("/admin/institutions")
async def admin_institutions(status: str = "", q: str = "", admin: dict = Depends(require_role("admin"))):
    flt: dict = {"status": status} if status else {"status": {"$ne": "merged"}}
    if q.strip():
        flt["name"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    items = await db.institutions.find(flt, PUBLIC).sort("name", 1).to_list(1000)
    for it in items:
        it["lecturers"] = await db.profiles.count_documents({"institution_id": it["id"]})
        it["registrants"] = await db.users.count_documents({"role": "pendaftar", "registration.institution_id": it["id"]})
    return items


@reg_router.post("/admin/institutions")
async def create_institution(body: InstitutionIn, admin: dict = Depends(require_role("admin"))):
    data = _clean_inst(body)
    if await find_duplicate(data):
        raise HTTPException(409, "Perguruan tinggi dengan nama/website tersebut sudah terdaftar")
    doc = {**data, "id": new_id(), "name_key": name_key(data["name"]), "site_key": site_key(data["website"]), "status": "approved",
           "submitted_by": admin["user_id"], "created_at": now_iso(), "updated_at": now_iso()}
    await db.institutions.insert_one(dict(doc))
    if data["logo_path"]:
        await db.files.update_one({"storage_path": data["logo_path"]}, {"$set": {"shared": True}})
    return {k: v for k, v in doc.items() if k not in ("_id", "name_key", "site_key")}


@reg_router.put("/admin/institutions/{inst_id}")
async def edit_institution(inst_id: str, body: InstitutionIn, admin: dict = Depends(require_role("admin"))):
    data = _clean_inst(body)
    dup = await find_duplicate(data, inst_id)
    if dup:
        raise HTTPException(409, f"Bentrok dengan \"{dup['name']}\". Gunakan fitur gabungkan bila keduanya sama.")
    res = await db.institutions.update_one({"id": inst_id}, {"$set": {**data, "name_key": name_key(data["name"]), "site_key": site_key(data["website"]), "updated_at": now_iso()}})
    if not res.matched_count:
        raise HTTPException(404, "Institusi tidak ditemukan")
    if data["logo_path"]:
        await db.files.update_one({"storage_path": data["logo_path"]}, {"$set": {"shared": True}})
    await db.profiles.update_many({"institution_id": inst_id}, {"$set": {"institution": data["name"]}})
    return {"ok": True}


async def _users_of(inst_id: str) -> list[dict]:
    return await db.users.find({"registration.institution_id": inst_id}, {"_id": 0}).to_list(1000)


@reg_router.post("/admin/institutions/{inst_id}/approve")
async def approve_institution(inst_id: str, admin: dict = Depends(require_role("admin"))):
    res = await db.institutions.update_one({"id": inst_id, "status": {"$in": ["pending", "rejected"]}},
                                           {"$set": {"status": "approved", "reject_reason": "", "reviewed_by": admin["user_id"], "updated_at": now_iso()}})
    if not res.matched_count:
        raise HTTPException(404, "Pengajuan institusi tidak ditemukan")
    activated = [u["user_id"] for u in await _users_of(inst_id) if await try_activate(u["user_id"])]
    return {"ok": True, "activated": len(activated)}


@reg_router.post("/admin/institutions/{inst_id}/reject")
async def reject_institution(inst_id: str, body: ReasonIn, admin: dict = Depends(require_role("admin"))):
    if not body.reason.strip():
        raise HTTPException(400, "Alasan penolakan wajib diisi")
    res = await db.institutions.update_one({"id": inst_id, "status": "pending"},
                                           {"$set": {"status": "rejected", "reject_reason": body.reason.strip(), "reviewed_by": admin["user_id"], "updated_at": now_iso()}})
    if not res.matched_count:
        raise HTTPException(404, "Pengajuan institusi tidak ditemukan")
    reason = f"Pengajuan perguruan tinggi ditolak: {body.reason.strip()}"
    for u in await _users_of(inst_id):
        if u.get("role") == "pendaftar":
            await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"registration.status": "rejected", "registration.reject_reason": reason}})
            _reject_mail(u, reason)
    return {"ok": True}


@reg_router.post("/admin/institutions/{inst_id}/merge")
async def merge_institution(inst_id: str, body: MergeIn, admin: dict = Depends(require_role("admin"))):
    target = await _inst(body.target_id)
    if inst_id == body.target_id or not target or target["status"] != "approved":
        raise HTTPException(400, "Pilih institusi tujuan yang sudah disetujui")
    res = await db.institutions.update_one({"id": inst_id, "status": {"$ne": "merged"}},
                                           {"$set": {"status": "merged", "merged_into": target["id"], "reviewed_by": admin["user_id"], "updated_at": now_iso()}})
    if not res.matched_count:
        raise HTTPException(404, "Institusi tidak ditemukan")
    await db.users.update_many({"registration.institution_id": inst_id}, {"$set": {"registration.institution_id": target["id"]}})
    await db.profiles.update_many({"institution_id": inst_id}, {"$set": {"institution_id": target["id"], "institution": target["name"]}})
    for u in await _users_of(target["id"]):
        await try_activate(u["user_id"])
    return {"ok": True}
