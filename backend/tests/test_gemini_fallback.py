# Gemini model-chain fallback, admin test-ai, settings clamps. Run serially: pytest tests/test_gemini_fallback.py -n 0 -s
# Requires an admin session: set T1_ADMIN_EMAIL (a TEST admin) or falls back to ADMIN from conftest.
import os
import time
import pytest
from conftest import BASE_URL, ADMIN, _client
from test_rps_core import mk

RESTORE = {
    "gemini_model": "gemini-3-flash-preview",
    "fallback_model": "gemini-3.5-flash",
    "available_models": ["gemini-3-flash-preview", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-3.1-flash-lite", "gemini-3.1-pro-preview"],
    "daily_quota_per_user": 15000,
    "max_retries": 3,
}


@pytest.fixture(scope="module")
def adm():
    c = _client(os.environ.get("T1_ADMIN_EMAIL", ADMIN))
    if c.get(f"{BASE_URL}/api/admin/settings").status_code != 200:
        pytest.skip("admin session lacks admin role")
    yield c
    r = c.put(f"{BASE_URL}/api/admin/settings", json=RESTORE)
    assert r.status_code == 200


def _job(client, rid, section, **kw):
    r = client.post(f"{BASE_URL}/api/rps/{rid}/generate", json={"section": section, **kw})
    assert r.status_code == 200, r.text
    jid = r.json()["id"]
    t0 = time.time()
    while time.time() - t0 < 360:
        j = client.get(f"{BASE_URL}/api/ai/jobs/{jid}").json()
        if j["status"] in ("done", "error"):
            print(f"[{section}] {j['status']} in {time.time()-t0:.0f}s model={j.get('model')} err={j.get('error','')}")
            time.sleep(10)
            return j
        time.sleep(4)
    pytest.fail(f"{section} timeout")


class TestAdminAI:
    def test_test_ai_ok_and_model(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/test-ai", timeout=600)
        assert r.status_code == 200
        d = r.json()
        print("test-ai:", d)
        assert d["ok"] is True, d
        assert d["model"] in RESTORE["available_models"]
        assert d["primary_model"] == "gemini-3-flash-preview"

    def test_bad_model_message(self, adm):
        r = adm.put(f"{BASE_URL}/api/admin/settings", json={"gemini_model": "model-tidak-ada", "fallback_model": "", "available_models": ["model-tidak-ada"]})
        assert r.status_code == 200
        try:
            t = adm.post(f"{BASE_URL}/api/admin/test-ai", timeout=300)
            assert t.status_code == 200
            d = t.json()
            print("bad model:", d)
            assert d["ok"] is False
            assert "model-tidak-ada" in d["error"] and "Gemini" in d["error"]
        finally:
            r = adm.put(f"{BASE_URL}/api/admin/settings", json=RESTORE)
            s = r.json()
            assert s["gemini_model"] == RESTORE["gemini_model"] and s["fallback_model"] == RESTORE["fallback_model"]
            assert s["available_models"] == RESTORE["available_models"]

    def test_clamps(self, adm):
        try:
            s = adm.put(f"{BASE_URL}/api/admin/settings", json={"daily_quota_per_user": 0, "max_retries": 0}).json()
            assert s["daily_quota_per_user"] == 1 and s["max_retries"] == 1
            s = adm.put(f"{BASE_URL}/api/admin/settings", json={"max_retries": 99}).json()
            assert s["max_retries"] == 5
            g = adm.get(f"{BASE_URL}/api/admin/settings").json()
            assert g["daily_quota_per_user"] == 1 and g["max_retries"] == 5
        finally:
            s = adm.put(f"{BASE_URL}/api/admin/settings", json=RESTORE).json()
            assert s["daily_quota_per_user"] == 15000 and s["max_retries"] == 3


@pytest.fixture(scope="module")
def rid(dosen):
    d = mk(dosen, "S1", name="TEST_Fallback Jaringan Komputer", code="TFB201")
    yield d["id"]
    dosen.delete(f"{BASE_URL}/api/rps/{d['id']}")


class TestGenerateFallback:
    def test_description(self, dosen, rid):
        j = _job(dosen, rid, "description")
        assert j["status"] == "done", j.get("error")
        assert j.get("model")
        assert len(dosen.get(f"{BASE_URL}/api/rps/{rid}").json()["description"]) > 100

    def test_materials(self, dosen, rid):
        j = _job(dosen, rid, "materials")
        assert j["status"] == "done", j.get("error")
        m = dosen.get(f"{BASE_URL}/api/rps/{rid}").json()["materials"]
        assert len(m) >= 5 and all(x["topic"] for x in m)

    def test_assessment(self, dosen, rid):
        j = _job(dosen, rid, "assessment")
        assert j["status"] == "done", j.get("error")
        a = dosen.get(f"{BASE_URL}/api/rps/{rid}").json()["assessment_plan"]
        assert abs(sum(float(x["weight"] or 0) for x in a) - 100) < 0.01

    def test_uts(self, dosen, rid):
        j = _job(dosen, rid, "uts")
        assert j["status"] == "done", j.get("error")
        q = dosen.get(f"{BASE_URL}/api/rps/{rid}").json()["exam_uts"]["questions"]
        assert q and all(x["question"] for x in q)
        assert abs(sum(float(x["weight"] or 0) for x in q) - 100) < 0.01
