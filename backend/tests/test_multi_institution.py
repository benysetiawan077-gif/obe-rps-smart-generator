# Multi-institution & user management: registration, verification, activation, institutions edit/merge, roles, RPS identity
import io
import os
import re
import subprocess
import tempfile
import uuid
import zipfile

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

from conftest import BASE_URL, _token, DOSEN, ADMIN, DOSEN2

load_dotenv("/app/backend/.env")
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUPER = "superadmin+clerk_test@example.com"
RUN = uuid.uuid4().hex[:6]
API = f"{BASE_URL}/api"

CREATED_USERS: list = []   # user_ids of TEST users (db cleanup)
CREATED_INSTS: list = []   # institution ids (db cleanup)
STATE: dict = {}


def client(email):
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {_token(email)}", "Content-Type": "application/json"})
    r = s.get(f"{API}/me", timeout=30)
    assert r.status_code == 200, r.text
    return s, r.json()


def new_user(tag):
    email = f"regtest{tag}{RUN}+clerk_test@example.com"
    s, me = client(email)
    CREATED_USERS.append(me["user_id"])
    assert me["role"] == "pendaftar"
    return s, me


def reg_body(**kw):
    b = {"full_name": f"TEST_ Dosen {RUN}", "phone": "081200000000", "academic_rank": "Lektor", "nidn": "0011223344",
         "faculty": "TEST_Fakultas Teknik", "study_program": "TEST_Informatika"}
    b.update(kw)
    return b


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for iid in CREATED_INSTS:
        MDB.institutions.delete_one({"id": iid})
    for uid in CREATED_USERS:
        MDB.users.delete_one({"user_id": uid})
        MDB.profiles.delete_one({"user_id": uid})
        MDB.rps.delete_many({"user_id": uid})
        try:  # remove the TEST Clerk user as well
            requests.delete(f"https://api.clerk.com/v1/users/{uid}", timeout=15,
                            headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "emergent-test"})
        except Exception:
            pass


@pytest.fixture(scope="module")
def adm():
    return client(ADMIN)[0]


@pytest.fixture(scope="module")
def sup():
    return client(SUPER)[0]


class TestMultiInstitution:
    # Pendaftar access gate
    def test_pendaftar_blocked(self):
        s, me = client(DOSEN)
        assert me["role"] == "pendaftar"
        for path in ("/rps", "/master/cpl", "/ai/usage", "/ai/history", "/stats"):
            r = s.get(f"{API}{path}")
            assert r.status_code == 403, (path, r.status_code)
        assert s.post(f"{API}/rps", json={"identity": {}}).status_code == 403

    # Search institutions only approved
    def test_search_institutions_approved_only(self, adm):
        s, _ = new_user("a")
        STATE["a"] = s
        r = s.get(f"{API}/institutions", params={"q": "uji coba"})
        assert r.status_code == 200
        data = r.json()
        assert any(i["name"] == "Universitas Uji Coba Nusantara" for i in data)
        assert all(i["status"] == "approved" for i in data)
        assert all("name_key" not in i for i in data)
        STATE["uji_id"] = next(i["id"] for i in data if i["name"] == "Universitas Uji Coba Nusantara")

    # Registration with existing institution -> pending -> approve -> dosen
    def test_register_existing_and_approve(self, adm):
        s = STATE["a"]
        assert s.post(f"{API}/registration", json=reg_body(phone="")).status_code == 400
        assert s.post(f"{API}/registration", json=reg_body()).status_code == 400  # no institution
        r = s.post(f"{API}/registration", json=reg_body(institution_id=STATE["uji_id"]))
        assert r.status_code == 200, r.text
        assert r.json()["registration"]["status"] == "pending"
        g = s.get(f"{API}/registration").json()
        assert g["registration"]["status"] == "pending" and g["institution"]["id"] == STATE["uji_id"]
        uid = s.get(f"{API}/me").json()["user_id"]
        lst = adm.get(f"{API}/admin/registrations", params={"status": "pending"}).json()
        assert any(x["user_id"] == uid for x in lst)
        r = adm.post(f"{API}/admin/registrations/{uid}/approve")
        assert r.status_code == 200 and r.json()["activated"] is True
        me = s.get(f"{API}/me").json()
        assert me["role"] == "dosen"
        assert me["profile"]["institution"] == "Universitas Uji Coba Nusantara"
        assert me["profile"]["institution_id"] == STATE["uji_id"]
        assert s.get(f"{API}/rps").status_code == 200

    # New institution submission + dedup
    def test_register_new_institution_and_dedup(self):
        s, _ = new_user("b")
        STATE["b"] = s
        name = f"TEST_ Institut Alpha {RUN}"
        STATE["b_name"] = name
        inst = {"name": name, "type": "Institut", "address": "Jl. Uji 1", "city": "Bandung", "province": "Jawa Barat",
                "website": f"https://www.alpha{RUN}.ac.id"}
        r = s.post(f"{API}/registration", json=reg_body(new_institution=inst))
        assert r.status_code == 200, r.text
        iid = r.json()["registration"]["institution_id"]
        CREATED_INSTS.append(iid)
        STATE["b_inst"] = iid
        # resubmit by same user updates own pending institution (no 409)
        r = s.post(f"{API}/registration", json=reg_body(new_institution=inst))
        assert r.status_code == 200 and r.json()["registration"]["institution_id"] == iid
        # pending institution not in public search
        assert all(i["id"] != iid for i in s.get(f"{API}/institutions", params={"q": "Alpha"}).json())
        c, _ = new_user("c")
        STATE["c"] = c
        dup_name = {**inst, "name": f"test_institut-ALPHA  {RUN}.", "website": ""}
        r = c.post(f"{API}/registration", json=reg_body(new_institution=dup_name))
        assert r.status_code == 409, r.text
        dup_site = {**inst, "name": f"TEST_ Something Else {RUN}", "website": f"alpha{RUN}.ac.id/path"}
        r = c.post(f"{API}/registration", json=reg_body(new_institution=dup_site))
        assert r.status_code == 409, r.text
        # duplicate of seeded institution by website host
        r = c.post(f"{API}/registration", json=reg_body(new_institution={**inst, "name": f"TEST_ Univ Lain {RUN}", "website": "ujicoba.ac.id"}))
        assert r.status_code == 409

    # Activation needs both approvals
    def test_activation_requires_institution(self, adm):
        s = STATE["b"]
        uid = s.get(f"{API}/me").json()["user_id"]
        r = adm.post(f"{API}/admin/registrations/{uid}/approve")
        assert r.status_code == 200 and r.json()["activated"] is False
        me = s.get(f"{API}/me").json()
        assert me["role"] == "pendaftar" and me["registration_status"] == "approved"
        insts = adm.get(f"{API}/admin/institutions", params={"status": "pending"}).json()
        assert any(i["id"] == STATE["b_inst"] for i in insts)
        r = adm.post(f"{API}/admin/institutions/{STATE['b_inst']}/approve")
        assert r.status_code == 200 and r.json()["activated"] == 1
        me = s.get(f"{API}/me").json()
        assert me["role"] == "dosen"
        assert me["profile"]["institution"] == STATE["b_name"]

    # Reject institution cascades to registrants; reject registration with reason; resubmit
    def test_reject_institution_and_registration(self, adm):
        c = STATE["c"]
        inst = {"name": f"TEST_ Politeknik Beta {RUN}", "type": "Politeknik", "website": ""}
        r = c.post(f"{API}/registration", json=reg_body(new_institution=inst))
        assert r.status_code == 200, r.text
        iid = r.json()["registration"]["institution_id"]
        CREATED_INSTS.append(iid)
        assert adm.post(f"{API}/admin/institutions/{iid}/reject", json={"reason": ""}).status_code == 400
        r = adm.post(f"{API}/admin/institutions/{iid}/reject", json={"reason": "Data tidak valid"})
        assert r.status_code == 200
        g = c.get(f"{API}/registration").json()
        assert g["registration"]["status"] == "rejected"
        assert "Data tidak valid" in g["registration"]["reject_reason"]
        # resubmit with existing institution
        r = c.post(f"{API}/registration", json=reg_body(institution_id=STATE["uji_id"]))
        assert r.status_code == 200 and r.json()["registration"]["status"] == "pending"
        uid = c.get(f"{API}/me").json()["user_id"]
        assert adm.post(f"{API}/admin/registrations/{uid}/reject", json={"reason": " "}).status_code == 400
        r = adm.post(f"{API}/admin/registrations/{uid}/reject", json={"reason": "NIDN salah"})
        assert r.status_code == 200
        g = c.get(f"{API}/registration").json()
        assert g["registration"]["status"] == "rejected" and g["registration"]["reject_reason"] == "NIDN salah"
        assert c.get(f"{API}/me").json()["role"] == "pendaftar"

    # RPS identity from institution DB + profile, exports, snapshot after edit
    def test_rps_identity_and_export(self, adm):
        s = STATE["b"]
        r = s.post(f"{API}/rps", json={"identity": {"course_name": "TEST_ Algoritma", "course_code": "TST101"}})
        assert r.status_code == 200, r.text
        rps = r.json()
        STATE["b_rps"] = rps["id"]
        i = rps["identity"]
        assert i["institution"] == STATE["b_name"]
        assert i["institution_address"] == "Jl. Uji 1, Bandung, Jawa Barat"
        assert i["faculty"] == "TEST_Fakultas Teknik" and i["study_program"] == "TEST_Informatika"
        d = s.get(f"{API}/rps/{rps['id']}/export/docx")
        assert d.status_code == 200
        xml = zipfile.ZipFile(io.BytesIO(d.content)).read("word/document.xml").decode()
        assert STATE["b_name"].upper() in xml and "Jl. Uji 1" in xml
        p = s.get(f"{API}/rps/{rps['id']}/export/pdf")
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(p.content); f.flush()
            txt = subprocess.run(["pdftotext", f.name, "-"], capture_output=True, text=True).stdout
        assert "Jl. Uji 1" in txt and "ALPHA" in txt.upper()

    def test_dosen_cannot_read_other_rps(self):
        d2, _ = client(DOSEN2)
        assert d2.get(f"{API}/rps/{STATE['b_rps']}").status_code == 404
        assert d2.get(f"{API}/rps/{STATE['b_rps']}/export/docx").status_code == 404

    # Edit institution: profile updated, old RPS unchanged
    def test_edit_institution_snapshot(self, adm):
        s = STATE["b"]
        new_name = f"TEST_ Institut Alpha Baru {RUN}"
        body = {"name": new_name, "type": "Institut", "address": "Jl. Baru 2", "city": "Bandung", "province": "Jawa Barat", "website": f"https://alpha{RUN}.ac.id"}
        assert adm.put(f"{API}/admin/institutions/{STATE['b_inst']}", json={**body, "name": "Universitas Uji Coba Nusantara"}).status_code == 409
        r = adm.put(f"{API}/admin/institutions/{STATE['b_inst']}", json=body)
        assert r.status_code == 200, r.text
        assert s.get(f"{API}/me").json()["profile"]["institution"] == new_name
        old = s.get(f"{API}/rps/{STATE['b_rps']}").json()
        assert old["identity"]["institution"] == STATE["b_name"]
        new = s.post(f"{API}/rps", json={"identity": {"course_name": "TEST_ Basis Data"}}).json()
        assert new["identity"]["institution"] == new_name and new["identity"]["institution_address"].startswith("Jl. Baru 2")
        STATE["b_name2"] = new_name

    # Profile: institution read-only; faculty editable
    def test_profile_institution_readonly(self):
        s = STATE["b"]
        prof = s.get(f"{API}/me").json()["profile"]
        body = {k: prof.get(k, "") for k in ("full_name", "nidn", "nip", "email", "phone", "faculty", "study_program", "expertise", "academic_rank")}
        body.update({"institution": "HACKED", "faculty": "TEST_Fakultas Sains"})
        r = s.put(f"{API}/profile", json=body)
        assert r.status_code == 200
        p = s.get(f"{API}/me").json()["profile"]
        assert p["institution"] == STATE["b_name2"] and p["faculty"] == "TEST_Fakultas Sains"
        a = STATE["a"].get(f"{API}/me").json()["profile"]
        assert a["faculty"] == "TEST_Fakultas Teknik"

    # Merge institutions
    def test_merge_institution(self, adm):
        r = adm.post(f"{API}/admin/institutions", json={"name": f"TEST_ Target Merge {RUN}", "type": "Universitas", "website": f"target{RUN}.ac.id"})
        assert r.status_code == 200, r.text
        tid = r.json()["id"]
        CREATED_INSTS.append(tid)
        assert adm.post(f"{API}/admin/institutions", json={"name": f"test target merge {RUN}"}).status_code == 409
        assert adm.post(f"{API}/admin/institutions/{STATE['b_inst']}/merge", json={"target_id": STATE["b_inst"]}).status_code == 400
        r = adm.post(f"{API}/admin/institutions/{STATE['b_inst']}/merge", json={"target_id": tid})
        assert r.status_code == 200, r.text
        lst = adm.get(f"{API}/admin/institutions").json()
        assert all(i["id"] != STATE["b_inst"] for i in lst)
        tgt = next(i for i in lst if i["id"] == tid)
        assert tgt["lecturers"] >= 1
        p = STATE["b"].get(f"{API}/me").json()["profile"]
        assert p["institution_id"] == tid and p["institution"] == f"TEST_ Target Merge {RUN}"

    # Roles
    def test_roles(self, adm, sup):
        assert adm.get(f"{API}/admin/settings").status_code == 403
        uid = STATE["a"].get(f"{API}/me").json()["user_id"]
        assert adm.patch(f"{API}/users/{uid}/role", json={"role": "dosen"}).status_code == 403
        assert sup.get(f"{API}/admin/settings").status_code == 200
        r = sup.patch(f"{API}/users/{uid}/role", json={"role": "dosen"})
        assert r.status_code == 200 and r.json()["role"] == "dosen"
        assert adm.get(f"{API}/admin/registrations").status_code == 200
        assert sup.get(f"{API}/admin/institutions").status_code == 200
        d2, _ = client(DOSEN2)
        assert d2.get(f"{API}/admin/registrations").status_code == 403
        assert d2.get(f"{API}/admin/institutions").status_code == 403
        assert STATE["c"].get(f"{API}/admin/registrations").status_code == 403
