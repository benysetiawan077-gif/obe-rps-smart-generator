# Non-AI regression tests: auth, RPS CRUD, versions, duplicate, export, master data, isolation, admin
import io
import pytest
import requests
from conftest import BASE_URL


def mk(client, level="S1", name="TEST_Statistika", code="TST101", weeks=16):
    r = client.post(f"{BASE_URL}/api/rps", json={
        "identity": {"course_name": name, "course_code": code, "level": level, "sks_t": 3, "sks_p": 0,
                     "study_program": "TEST Prodi", "semester": "3", "academic_year": "2026/2027"},
        "weeks": weeks,
        "cpl": [{"code": "CPL-1", "description": "Mampu menerapkan pemikiran logis"}]})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def created(dosen):
    ids = []
    yield ids
    for i in ids:
        dosen.delete(f"{BASE_URL}/api/rps/{i}")


# ---- Auth ----
class TestAuth:
    @pytest.mark.parametrize("path", ["/api/me", "/api/rps", "/api/stats", "/api/master/cpl", "/api/admin/settings", "/api/users"])
    def test_no_token_401(self, path):
        assert requests.get(f"{BASE_URL}{path}").status_code == 401

    def test_bad_token_401(self):
        assert requests.get(f"{BASE_URL}/api/me", headers={"Authorization": "Bearer abc"}).status_code == 401

    def test_me(self, dosen, admin):
        d = dosen.get(f"{BASE_URL}/api/me").json()
        assert d["role"] == "dosen" and d["ai_ready"] is True
        assert admin.get(f"{BASE_URL}/api/me").json()["role"] == "admin"


# ---- RPS CRUD ----
class TestRps:
    @pytest.mark.parametrize("level", ["S1", "S2", "S3"])
    def test_create_defaults(self, dosen, created, level):
        d = mk(dosen, level)
        created.append(d["id"])
        assert d["identity"]["level"] == level
        assert len(d["weekly_plan"]) == 16
        assert len(d["assessment_plan"]) == 6
        assert len(d["exam_uts"]["questions"]) == 5 and len(d["exam_uas"]["questions"]) == 5
        assert d["cpl"][0]["code"] == "CPL-1"
        g = dosen.get(f"{BASE_URL}/api/rps/{d['id']}")
        assert g.status_code == 200 and g.json()["identity"]["course_name"] == "TEST_Statistika"

    def test_list_search(self, dosen, created):
        d = mk(dosen, "S2", name="TEST_Unik Zeta")
        created.append(d["id"])
        r = dosen.get(f"{BASE_URL}/api/rps", params={"q": "Unik Zeta"}).json()
        assert any(x["id"] == d["id"] for x in r)
        r2 = dosen.get(f"{BASE_URL}/api/rps", params={"level": "S3", "q": "Unik Zeta"}).json()
        assert not any(x["id"] == d["id"] for x in r2)

    def test_update_versions_restore(self, dosen, created):
        d = mk(dosen)
        created.append(d["id"])
        r = dosen.put(f"{BASE_URL}/api/rps/{d['id']}", json={"data": {"description": "TEST desc v1", "user_id": "hack"}, "snapshot": True, "note": "v0"})
        assert r.status_code == 200 and r.json()["description"] == "TEST desc v1"
        assert r.json()["user_id"] != "hack"
        dosen.put(f"{BASE_URL}/api/rps/{d['id']}", json={"data": {"description": "TEST desc v2"}, "snapshot": True, "note": "v1"})
        vers = dosen.get(f"{BASE_URL}/api/rps/{d['id']}/versions").json()
        assert len(vers) >= 2
        v1 = [v for v in vers if v["note"] == "v1"][0]
        rr = dosen.post(f"{BASE_URL}/api/rps/{d['id']}/versions/{v1['id']}/restore")
        assert rr.status_code == 200
        assert dosen.get(f"{BASE_URL}/api/rps/{d['id']}").json()["description"] == "TEST desc v1"

    def test_duplicate(self, dosen, created):
        d = mk(dosen)
        created.append(d["id"])
        r = dosen.post(f"{BASE_URL}/api/rps/{d['id']}/duplicate", json={"academic_year": "2027/2028", "semester": "5"})
        assert r.status_code == 200
        n = r.json()
        created.append(n["id"])
        assert n["id"] != d["id"] and n["academic_year"] == "2027/2028" and n["semester"] == "5"
        assert "Salinan" in n["title"]

    def test_delete(self, dosen):
        d = mk(dosen)
        assert dosen.delete(f"{BASE_URL}/api/rps/{d['id']}").status_code == 200
        assert dosen.get(f"{BASE_URL}/api/rps/{d['id']}").status_code == 404

    def test_isolation(self, dosen, dosen2, created):
        d = mk(dosen)
        created.append(d["id"])
        assert dosen2.get(f"{BASE_URL}/api/rps/{d['id']}").status_code == 404
        assert dosen2.put(f"{BASE_URL}/api/rps/{d['id']}", json={"data": {"description": "x"}}).status_code == 404
        assert dosen2.delete(f"{BASE_URL}/api/rps/{d['id']}").status_code == 404
        assert dosen2.get(f"{BASE_URL}/api/rps/{d['id']}/export/docx").status_code == 404

    def test_time_alloc_and_stats(self, dosen, created):
        d = mk(dosen)
        created.append(d["id"])
        t = dosen.get(f"{BASE_URL}/api/rps/{d['id']}/time-allocation")
        assert t.status_code == 200 and t.json()["value"]
        s = dosen.get(f"{BASE_URL}/api/stats").json()
        assert s["total"] >= 1 and "by_level" in s

    def test_generate_bad_section(self, dosen, created):
        d = mk(dosen)
        created.append(d["id"])
        assert dosen.post(f"{BASE_URL}/api/rps/{d['id']}/generate", json={"section": "zzz"}).status_code == 400
        assert dosen.post(f"{BASE_URL}/api/ai/tools", json={"tool": "zzz", "topic": "x"}).status_code == 400
        assert dosen.post(f"{BASE_URL}/api/ai/tools", json={"tool": "soal", "topic": " "}).status_code == 400


# ---- Export ----
class TestExport:
    def test_exports(self, dosen, created):
        d = mk(dosen, weeks=14)
        created.append(d["id"])
        rid = d["id"]
        r = dosen.get(f"{BASE_URL}/api/rps/{rid}/export/docx")
        assert r.status_code == 200 and r.content[:2] == b"PK"
        import docx
        doc = docx.Document(io.BytesIO(r.content))
        print("tables", len(doc.tables))
        assert len(doc.tables) == 22
        weekly = [t for t in doc.tables if len(t.rows) == 15]
        assert weekly, [len(t.rows) for t in doc.tables]
        p = dosen.get(f"{BASE_URL}/api/rps/{rid}/export/pdf")
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        x = dosen.get(f"{BASE_URL}/api/rps/{rid}/export/xlsx")
        assert x.status_code == 200 and x.content[:2] == b"PK"
        import openpyxl
        openpyxl.load_workbook(io.BytesIO(x.content))
        h = dosen.get(f"{BASE_URL}/api/rps/{rid}/preview")
        assert h.status_code == 200 and "<html" in h.text.lower()
        assert dosen.get(f"{BASE_URL}/api/rps/{rid}/export/odt").status_code == 400

    def test_existing_rps_export(self, dosen):
        rid = "0f0c9cbc-1497-4e86-a424-dd883d7f1970"
        g = dosen.get(f"{BASE_URL}/api/rps/{rid}")
        if g.status_code != 200:
            pytest.skip("seed rps missing")
        for f in ("docx", "pdf", "xlsx"):
            assert dosen.get(f"{BASE_URL}/api/rps/{rid}/export/{f}").status_code == 200


# ---- Master data ----
class TestMaster:
    @pytest.mark.parametrize("kind", ["institutions", "cpl", "courses", "lecturers", "references", "graduate_profiles", "academic_years"])
    def test_crud(self, dosen, dosen2, kind):
        r = dosen.post(f"{BASE_URL}/api/master/{kind}", json={"data": {"name": "TEST_item"}})
        assert r.status_code == 200
        iid = r.json()["id"]
        assert "_id" not in r.json()
        assert any(i["id"] == iid for i in dosen.get(f"{BASE_URL}/api/master/{kind}").json())
        assert not any(i["id"] == iid for i in dosen2.get(f"{BASE_URL}/api/master/{kind}").json())
        assert dosen2.put(f"{BASE_URL}/api/master/{kind}/{iid}", json={"data": {"name": "h"}}).status_code == 404
        assert dosen.put(f"{BASE_URL}/api/master/{kind}/{iid}", json={"data": {"name": "TEST_upd"}}).status_code == 200
        it = [i for i in dosen.get(f"{BASE_URL}/api/master/{kind}").json() if i["id"] == iid][0]
        assert it["data"]["name"] == "TEST_upd"
        assert dosen.delete(f"{BASE_URL}/api/master/{kind}/{iid}").status_code == 200
        assert not any(i["id"] == iid for i in dosen.get(f"{BASE_URL}/api/master/{kind}").json())

    def test_unknown_kind(self, dosen):
        assert dosen.get(f"{BASE_URL}/api/master/zzz").status_code == 404


# ---- Admin ----
class TestAdmin:
    def test_dosen_forbidden(self, dosen):
        for m, p in [("get", "/api/admin/settings"), ("put", "/api/admin/settings"), ("post", "/api/admin/test-ai"), ("get", "/api/users"), ("get", "/api/admin/overview")]:
            r = getattr(dosen, m)(f"{BASE_URL}{p}", json={}) if m != "get" else dosen.get(f"{BASE_URL}{p}")
            assert r.status_code == 403, (p, r.status_code)

    def test_admin_settings(self, admin):
        s = admin.get(f"{BASE_URL}/api/admin/settings")
        assert s.status_code == 200
        js = s.json()
        assert "gemini_api_key" not in js and "gemini_model" in js
        temp = js.get("temperature")
        r = admin.put(f"{BASE_URL}/api/admin/settings", json={"temperature": temp if temp is not None else 0.6})
        assert r.status_code == 200
        u = admin.get(f"{BASE_URL}/api/users")
        assert u.status_code == 200 and "users" in u.json()
        assert admin.get(f"{BASE_URL}/api/admin/overview").status_code == 200
