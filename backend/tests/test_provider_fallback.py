# AI Provider Manager (Gemini -> Groq -> OpenRouter) fallback + RPS create/save + section L removal.
# Uses few AI calls (free tiers). Restores admin settings at the end. Run serially: pytest -n 0
import io
import time
import pytest
from conftest import BASE_URL

RESTORE = {"gemini_model": "gemini-3-flash-preview", "fallback_model": "gemini-3.5-flash",
           "providers": {"gemini": {"enabled": True, "priority": 1},
                         "groq": {"enabled": True, "priority": 2, "model": "openai/gpt-oss-120b"},
                         "openrouter": {"enabled": True, "priority": 3, "model": "openrouter/free"}}}
STATE = {}


def wait_job(client, jid, timeout=240):
    end = time.time() + timeout
    while time.time() < end:
        j = client.get(f"{BASE_URL}/api/ai/jobs/{jid}").json()
        if j["status"] in ("done", "error"):
            return j
        time.sleep(4)
    return j


@pytest.fixture(scope="class")
def rps(dosen, admin):
    r = dosen.post(f"{BASE_URL}/api/rps", json={
        "identity": {"course_name": "TEST_Basis Data", "course_code": "TSTBD1", "level": "S1", "sks_t": 3, "sks_p": 0,
                     "study_program": "TEST Informatika", "semester": "3", "academic_year": "2026/2027"},
        "weeks": 16, "cpl": [{"code": "CPL-1", "description": "Mampu merancang basis data relasional"}]})
    assert r.status_code == 200, r.text
    d = r.json()
    yield d
    dosen.delete(f"{BASE_URL}/api/rps/{d['id']}")
    admin.put(f"{BASE_URL}/api/admin/settings", json=RESTORE)


class TestProviders:
    @pytest.mark.parametrize("pid", ["gemini", "groq", "openrouter"])
    def test_connection(self, admin, pid):
        r = admin.post(f"{BASE_URL}/api/admin/test-ai", params={"provider": pid}, timeout=200)
        d = r.json()
        print(pid, d.get("model"), d.get("error"))
        assert r.status_code == 200 and d["ok"] is True, d
        assert isinstance(d["model"], str) and d["model"]

    def test_rps_create_save_progress(self, dosen, rps):
        r = dosen.put(f"{BASE_URL}/api/rps/{rps['id']}", json={"data": {"description": "TEST desc awal", "course_rules": ["TEST aturan"]}})
        assert r.status_code == 200, r.text
        g = dosen.get(f"{BASE_URL}/api/rps/{rps['id']}").json()
        assert g["description"] == "TEST desc awal" and g["course_rules"] == ["TEST aturan"]
        print("progress", g.get("progress"))
        assert g["progress"]["total"] == 15

    def test_l_removed_exports(self, dosen, rps):
        from docx import Document
        r = dosen.get(f"{BASE_URL}/api/rps/{rps['id']}/export/docx")
        assert r.status_code == 200
        doc = Document(io.BytesIO(r.content))
        paras = [p.text for p in doc.paragraphs]
        print("tables", len(doc.tables))
        assert len(doc.tables) == 21
        assert not any("L. DAFTAR REFERENSI" in p for p in paras)
        h = dosen.get(f"{BASE_URL}/api/rps/{rps['id']}/preview").text
        assert "F. REFERENSI" in h and "L. DAFTAR REFERENSI" not in h

    def test_fallback_to_groq(self, admin, dosen, rps):
        r = admin.put(f"{BASE_URL}/api/admin/settings", json={"gemini_model": "gemini-3-flash-preview", "fallback_model": ""})
        assert r.status_code == 200 and r.json()["fallback_model"] == ""
        j = dosen.post(f"{BASE_URL}/api/rps/{rps['id']}/generate", json={"section": "description"}).json()
        j = wait_job(dosen, j["id"])
        print("job1", j["status"], j.get("model"), j.get("error"))
        assert j["status"] == "done", j
        assert j["model"].startswith("Groq") or j["model"].startswith("OpenRouter")
        STATE["job1_model"] = j["model"]
        g = dosen.get(f"{BASE_URL}/api/rps/{rps['id']}").json()
        assert isinstance(g["description"], str) and len(g["description"]) > 100 and g["description"] != "TEST desc awal"
        st = {s["id"]: s for s in admin.get(f"{BASE_URL}/api/admin/settings").json()["provider_status"]}
        print("gemini status", st["gemini"])
        assert st["gemini"]["last_error"] == "daily" and st["gemini"]["cooling_down"] is True

    def test_assessment_json_via_fallback(self, dosen, rps):
        j = dosen.post(f"{BASE_URL}/api/rps/{rps['id']}/generate", json={"section": "assessment"}).json()
        j = wait_job(dosen, j["id"])
        print("job2", j["status"], j.get("model"), j.get("error"))
        assert j["status"] == "done", j
        assert not j["model"].startswith("Google")
        plan = dosen.get(f"{BASE_URL}/api/rps/{rps['id']}").json()["assessment_plan"]
        print(plan)
        assert plan and all(set(["component", "technique", "indicator", "weight"]) <= set(a) for a in plan)
        assert all(a["technique"] for a in plan if float(a["weight"] or 0) > 0)
        assert abs(sum(float(a["weight"] or 0) for a in plan) - 100) < 0.01

    def test_fallback_to_openrouter(self, admin, dosen, rps):
        r = admin.put(f"{BASE_URL}/api/admin/settings", json={"providers": {"groq": {"enabled": False, "priority": 2}}})
        assert r.status_code == 200
        groq = [p for p in r.json()["providers"] if p["id"] == "groq"][0]
        assert groq["enabled"] is False and groq["model"] == "openai/gpt-oss-120b"
        j = dosen.post(f"{BASE_URL}/api/rps/{rps['id']}/generate", json={"section": "description"}).json()
        j = wait_job(dosen, j["id"])
        print("job3", j["status"], j.get("model"), j.get("error"))
        assert j["status"] == "done", j
        assert j["model"].startswith("OpenRouter")

    def test_restore(self, admin):
        r = admin.put(f"{BASE_URL}/api/admin/settings", json=RESTORE)
        d = r.json()
        assert d["gemini_model"] == "gemini-3-flash-preview" and d["fallback_model"] == "gemini-3.5-flash"
        ps = {p["id"]: p for p in d["providers"]}
        assert all(ps[k]["enabled"] for k in ps)
        assert [ps["gemini"]["priority"], ps["groq"]["priority"], ps["openrouter"]["priority"]] == [1, 2, 3]
        assert ps["groq"]["model"] == "openai/gpt-oss-120b" and ps["openrouter"]["model"] == "openrouter/free"
