import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# These tests cover LOCAL mode; public mode is tested in test_public_mode.py. Ignore a leaked shell setting.
os.environ.pop("THREADMIND_PUBLIC", None)
os.environ.pop("ALLOWED_ORIGINS", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "backend"))
from threadmind_api.main import app  # noqa: E402

client = TestClient(app)

RECORDS = [
    {"id": "P001", "text": "Method A beat method B on accuracy (81% vs 75%, 5 runs).", "year": 2019},
    {"id": "P002", "text": "Repeating P001 in a new setting, A beat B (79% vs 74%, 5 runs).", "year": 2020},
    {"id": "P003", "text": "This note cites P001 as background and reports no results.", "year": 2021},
]


def test_health_reports_no_live_inference():
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["inference_backend"] == "not_configured"


def test_snapshot_uses_verified_counts():
    s = client.get("/api/snapshot").json()
    assert s["overview"]["training_examples"] == 1020 and s["overview"]["benchmark_examples"] == 200
    assert s["overview"]["categories"] == 5 and s["overview"]["domains"] == 7
    assert "togethercomputer/Qwen3.5-4B" in s["model"]["compatibility"]["message"]
    assert s["model"]["compatibility"]["weights_identity_verified"] is False


def test_full_stage_matches_scored_files():
    import json
    root = Path(__file__).resolve().parents[1] / "reports"
    ev = client.get("/api/evaluation/metrics").json()
    full = ev["stages"]["full"]
    assert full["baseline"]["available"] and full["baseline"]["examples"] == 200
    assert full["threadmind"]["available"] and full["threadmind"]["examples"] == 200 and full["paired"]
    tm = json.loads((root / "threadmind_results.json").read_text(encoding="utf-8"))
    assert full["threadmind"]["metrics"]["rel_macro_f1"] == tm["overall"]["relationship_macro_f1"]
    short = ev["stages"]["short"]
    assert short["paired"] and short["baseline"]["examples"] == 20


def test_evaluation_defaults_to_200_and_exposes_methodology():
    ev = client.get("/api/evaluation/metrics").json()
    assert ev["default_stage"] == "full"
    assert ev["methodology"]["benchmark"].startswith("ThreadMind-Bench v1: 200 synthetic examples")
    assert any("Synthetic benchmark" in x for x in ev["limitations"])
    assert ev["full_error_counts"]["threadmind_status_errors"] == 41
    # backward compatibility: earlier keys keep their meaning
    assert {"stages", "stage_labels", "runs", "short_error_counts", "failure_examples", "caveats"} <= set(ev)


def test_remaining_errors_match_analysis_file():
    import json
    d = json.loads((Path(__file__).resolve().parents[1] / "reports/eval/remaining_errors_full.json").read_text(encoding="utf-8"))
    re_ = client.get("/api/evaluation/metrics").json()["remaining_errors"]
    groups = {g["id"]: g for g in re_["groups"]}
    a = d["A_failed_replication"]
    assert groups["A"]["count"].startswith(f"{a['examples_with_threadmind_status_errors']} of {a['benchmark_examples']}")
    assert set(groups["A"]["examples"]) == {x["example_id"] for x in a["examples"] if x["threadmind_status_errors"]}
    assert groups["R"]["examples"] == [x["example_id"] for x in d["C_regressions_and_caveats"]["regressions"]]
    assert re_["status_errors"]["total"] == 41


def test_future_work_is_not_marked_completed():
    s = client.get("/api/snapshot").json()
    ms = {m["label"]: m["status"] for m in s["milestones"]}
    assert ms["200-example paired evaluation"] == "completed"
    assert ms["Targeted Adaption enhancement"] == "planned"
    assert ms["Independent validation"] == "planned"
    assert ms["Model release"] == "pending"
    tl = {t["step"]: t["status"] for t in s["timeline"]}
    assert tl["Open model release"] == "pending" and tl["Live inference backend"] == "planned"


def test_new_documents_listed_and_downloadable():
    keys = {d["key"]: d for d in client.get("/api/reports").json()}
    for k in ("evaluation-200", "remaining-errors", "repository-audit", "enhancement-proposal", "validation-plan", "release-checklist",
              "val-dataset-card", "val-independence-audit", "gold-label-policy"):
        assert keys[k]["available"], k
        r = client.get(f"/api/reports/{k}")
        assert r.status_code == 200 and r.text.startswith("# ")
    card = client.get("/api/reports/model-card").text
    assert "200-example paired results" in card and "| Relationship macro-F1 | 0.396 | 0.971 |" in card


def test_validate_good_records():
    r = client.post("/api/research/validate", json={"records": RECORDS}).json()
    assert r["valid"] and r["record_count"] == 3


@pytest.mark.parametrize("records, code", [
    (RECORDS[:2], "record_count"),
    (RECORDS + [dict(RECORDS[0])], "duplicate_id"),
    ([{"id": "bad id", "text": "short text here ok"}] + RECORDS[1:], "record_field"),
])
def test_validate_bad_records(records, code):
    r = client.post("/api/research/validate", json={"records": records}).json()
    assert not r["valid"] and any(i["code"] == code for i in r["issues"])


def test_validate_reconstruction_flags_invalid_ids():
    rec = {"research_question": "Does A beat B?",
           "main_claims": [{"claim": "A beat B", "source_ids": ["P009"], "evidence_status": "supported"}],
           "relationships": [], "limitations": [], "contradictions": [], "research_progression": [],
           "unresolved_questions": [], "overall_confidence": "moderate"}
    r = client.post("/api/research/validate", json={"records": RECORDS, "reconstruction": rec}).json()
    assert not r["valid"] and any(i["code"] == "invalid_source_id" for i in r["issues"])


def test_analyze_returns_503_without_backend():
    r = client.post("/api/research/analyze", json={"records": RECORDS, "model": "threadmind"})
    assert r.status_code == 503 and "not configured" in r.json()["detail"]


def test_unknown_job_404():
    assert client.get("/api/research/jobs/nope").status_code == 404
    assert client.get("/api/research/results/nope").status_code == 404


def test_dataset_rows_filter_and_page():
    r = client.get("/api/datasets/train_v1/rows", params={"category": "conflicting_findings", "limit": 5}).json()
    assert r["total"] == 204 and len(r["rows"]) == 5
    assert all(x["category"] == "conflicting_findings" for x in r["rows"])


def test_dataset_validate_upload_in_memory():
    good = (Path(__file__).resolve().parents[1] / "data/synthetic/threadmind_research_100.jsonl").read_text(encoding="utf-8")
    r = client.post("/api/datasets/validate", json={"content": "\n".join(good.splitlines()[:3])}).json()
    assert r["rows"] == 3 and r["rows_with_errors"] == 0
    bad = client.post("/api/datasets/validate", json={"content": "{not json}\n"}).json()
    assert bad["parse_errors"]


def test_demo_examples_are_recorded_outputs():
    lst = client.get("/api/demo/examples").json()
    assert len(lst) == 20
    e = client.get(f"/api/demo/examples/{lst[0]['example_id']}").json()
    assert set(e["outputs"]) >= {"gold", "baseline", "threadmind"}
    assert "recorded" in e["recorded"]["threadmind"]["source"]


def test_reports_listed_and_downloadable():
    keys = {d["key"] for d in client.get("/api/reports").json()}
    assert {"model-card", "dataset-card", "evaluation-20"} <= keys
    card = client.get("/api/reports/model-card").text
    assert "evaluation-200" in keys
    assert "200-example paired results (40 per category)" in card and "togethercomputer" in card
    assert "Historical 20-example stage" in card
