import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

try:
    from backend.clerk_auth import require_user
except ModuleNotFoundError:
    from clerk_auth import require_user

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]

ROLES = ["super_admin", "admin", "dosen", "pendaftar"]
DEFAULT_ROLE = "pendaftar"
ADMIN_ROLES = ("super_admin", "admin")
RETIRED_ROLES = {"member": "dosen"}
RANK = {r: len(ROLES) - i for i, r in enumerate(ROLES)}
ENV = "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"
IN_ENV = {"env": {"$in": [ENV, None]}}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid.uuid4())


def effective_role(role) -> str:
    role = RETIRED_ROLES.get(role, role)
    return role if role in ROLES else DEFAULT_ROLE


def _clerk_user(user_id: str) -> dict:
    r = requests.get(f"https://api.clerk.com/v1/users/{user_id}", timeout=10,
                     headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "emergent-app"})
    r.raise_for_status()
    return r.json()


def _admin_and_profile(user_id: str) -> tuple[bool, dict]:
    data = _clerk_user(user_id)
    admins = {e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()}
    emails = data.get("email_addresses") or []
    is_admin = any(e["email_address"].lower() in admins and (e.get("verification") or {}).get("status") == "verified" for e in emails)
    email = emails[0]["email_address"] if emails else ""
    name = " ".join(x for x in [data.get("first_name"), data.get("last_name")] if x)
    return is_admin, {"email": email, "name": name}


async def any_member(user: dict = Depends(require_user)) -> dict:
    uid = user["user_id"]
    member = await db.users.find_one({"user_id": uid}, {"_id": 0})
    if member is None or not member.get("role"):
        is_admin, info = _admin_and_profile(uid)
        role = "super_admin" if is_admin else DEFAULT_ROLE
        await db.users.update_one({"user_id": uid, "role": {"$in": [None, ""]}}, {"$set": {"role": role}})
        member = await db.users.find_one_and_update(
            {"user_id": uid},
            {"$setOnInsert": {"user_id": uid, "role": role, "email": info["email"], "name": info["name"], "created_at": now_iso()}},
            upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if member.get("env") != ENV:
        await db.users.update_one({"user_id": uid}, {"$set": {"env": ENV}})
    return {**member, "env": ENV, "role": effective_role(member["role"])}


async def current_member(member: dict = Depends(any_member)) -> dict:
    if member["role"] == "pendaftar":
        raise HTTPException(status_code=403, detail="Akun Anda menunggu verifikasi administrator")
    return member


def require_role(*roles: str):
    allowed = set(roles) | ({"super_admin"} if "admin" in roles else set())

    async def check(member: dict = Depends(any_member)) -> dict:
        if member["role"] not in allowed:
            raise HTTPException(status_code=403, detail="Akses tidak diizinkan")
        return member
    return check


DEFAULT_SETTINGS = {
    "id": "global",
    "gemini_api_key": "",
    "gemini_model": "gemini-3-flash-preview",
    "fallback_model": "gemini-3.5-flash",
    "available_models": ["gemini-3-flash-preview", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-3.1-flash-lite", "gemini-3.1-pro-preview"],
    "temperature": 0.6,
    "daily_quota_per_user": 150,
    "max_retries": 3,
    "sks": {"tm": 50, "pt": 60, "bm": 60, "praktik": 170},
    "regulations": [
        {"id": "reg-1", "title": "Undang-Undang Nomor 12 Tahun 2012 tentang Pendidikan Tinggi", "note": "", "active": True},
        {"id": "reg-2", "title": "Permendiktisaintek Nomor 39 Tahun 2025", "note": "", "active": True},
        {"id": "reg-3", "title": "Permendiktisaintek Nomor 10 Tahun 2026", "note": "", "active": True},
        {"id": "reg-4", "title": "Panduan Penyusunan Kurikulum Pendidikan Tinggi", "note": "", "active": True},
        {"id": "reg-5", "title": "Standar Nasional Pendidikan Tinggi", "note": "", "active": True},
        {"id": "reg-6", "title": "Standar pendidikan tinggi yang ditetapkan masing-masing perguruan tinggi", "note": "", "active": True},
    ],
}


async def get_settings() -> dict:
    doc = await db.settings.find_one({"id": "global"}, {"_id": 0})
    if not doc:
        await db.settings.insert_one(dict(DEFAULT_SETTINGS))
        doc = dict(DEFAULT_SETTINGS)
    merged = {**DEFAULT_SETTINGS, **doc}
    merged.pop("_id", None)
    return merged


def resolve_gemini_key(settings: dict) -> str:
    return (settings.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()
