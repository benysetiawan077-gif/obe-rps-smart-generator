# AI generation tests (Gemini, rate limited) - run serially: pytest tests/test_ai_generation.py -n 0 -s
import time
import pytest
from conftest import BASE_URL
from test_rps_core import mk


def _n(v):
    try:
        return float(str(v).replace("%", "").replace(",", "."))
    except ValueError:
        return 0.0


def run(client, rid, section, **kw):
    r = client.post(f"{BASE_URL}/api/rps/{rid}/generate", json={"section": section, **kw})
    assert r.status_code == 200, r.text
    jid = r.json()["id"]
    t0 = time.time()
    while time.time() - t0 < 300:
        j = client.get(f"{BASE_URL}/api/ai/jobs/{jid}").json()
        if j["status"] in ("done", "error"):
            print(f"[{section}] {j['status']} in {time.time()-t0:.0f}s {j.get('error','')}")
            time.sleep(12)
            return j
        time.sleep(4)
    pytest.fail(f"{section} timeout")


@pytest.fixture(scope="module")
def s1(dosen):
    d = mk(dosen, "S1", name="TEST_AI Basis Data", code="TAI101")
    yield d["id"]
    dosen.delete(f"{BASE_URL}/api/rps/{d['id']}")


@pytest.fixture(scope="module")
def s3(dosen):
    d = mk(dosen, "S3", name="TEST_AI Basis Data Lanjut", code="TAI901")
    yield d["id"]
    dosen.delete(f"{BASE_URL}/api/rps/{d['id']}")


class TestAI:
    def test_cp_s1(self, dosen, s1):
        j = run(dosen, s1, "cp")
        assert j["status"] == "done", j.get("error")
        d = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()
        assert d["cpmk"] and d["sub_cpmk"]
        assert all(c["cpl_codes"] for c in d["cpmk"])
        codes = {c["code"] for c in d["cpmk"]}
        assert all(s["cpmk_code"] in codes for s in d["sub_cpmk"])
        print("S1 CPMK:", [c["description"] for c in d["cpmk"]])

    def test_cp_s3(self, dosen, s3):
        j = run(dosen, s3, "cp")
        assert j["status"] == "done", j.get("error")
        d = dosen.get(f"{BASE_URL}/api/rps/{s3}").json()
        print("S3 CPMK:", [c["description"] for c in d["cpmk"]])
        assert d["cpmk"]

    def test_weekly(self, dosen, s1):
        j = run(dosen, s1, "weekly_plan")
        assert j["status"] == "done", j.get("error")
        d = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()
        wp = d["weekly_plan"]
        print("weeks", len(wp), "sum", sum(_n(w["weight"]) for w in wp))
        assert len(wp) == 16
        assert abs(sum(_n(w["weight"]) for w in wp) - 100) < 0.01

    def test_assessment_rubric(self, dosen, s1):
        for sec, key in (("assessment", "assessment_plan"), ("rubric", "rubric")):
            j = run(dosen, s1, sec)
            assert j["status"] == "done", j.get("error")
            rows = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()[key]
            print(sec, len(rows), sum(_n(r["weight"]) for r in rows))
            assert abs(sum(_n(r["weight"]) for r in rows) - 100) < 0.01
        rb = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()["rubric"]
        assert all(r["very_good"] and r["needs_improvement"] for r in rb)

    def test_uas_and_question(self, dosen, s1):
        j = run(dosen, s1, "uas")
        assert j["status"] == "done", j.get("error")
        qs = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()["exam_uas"]["questions"]
        print("uas", len(qs), sum(_n(q["weight"]) for q in qs))
        assert len(qs) >= 1 and abs(sum(_n(q["weight"]) for q in qs) - 100) < 0.01
        assert all(q["answer_key"] and q["rubric"] and q["max_score"] for q in qs)
        old = qs[1]["question"]
        j = run(dosen, s1, "question", exam="uas", index=1)
        assert j["status"] == "done", j.get("error")
        q2 = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()["exam_uas"]["questions"]
        assert q2[1]["question"] and q2[1]["question"] != old and len(q2) == len(qs)
        print("weights after regen", sum(_n(q["weight"]) for q in q2))

    def test_quality(self, dosen, s1):
        j = run(dosen, s1, "quality")
        assert j["status"] == "done", j.get("error")
        q = dosen.get(f"{BASE_URL}/api/rps/{s1}").json()["quality"]
        print("quality", q["score"], q["rule_score"], q["ai_score"], len(q["findings"]))
        assert 0 <= q["score"] <= 100 and q["rules"]
        vers = dosen.get(f"{BASE_URL}/api/rps/{s1}/versions").json()
        assert any(v["note"].startswith("Sebelum AI") for v in vers)

    def test_export_full(self, dosen, s1):
        import io, docx
        r = dosen.get(f"{BASE_URL}/api/rps/{s1}/export/docx")
        doc = docx.Document(io.BytesIO(r.content))
        assert len(doc.tables) == 22
        wk = [t for t in doc.tables if len(t.rows) == 17]
        assert wk
        hdr = wk[0].rows[0]._tr.xpath("./w:trPr/w:tblHeader")
        print("header repeat:", bool(hdr))
        assert dosen.get(f"{BASE_URL}/api/rps/{s1}/export/pdf").content[:4] == b"%PDF"
