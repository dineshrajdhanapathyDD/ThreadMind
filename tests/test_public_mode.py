"""Public demo mode (THREADMIND_PUBLIC=1): the safeguards the deployed API must have."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app/backend"))
ORIGIN = "https://main.example123.amplifyapp.com"


@pytest.fixture(scope="module")
def client():
    mp = pytest.MonkeyPatch()
    mp.setenv("THREADMIND_PUBLIC", "1")
    mp.setenv("ALLOWED_ORIGINS", f"{ORIGIN}, http://insecure.example, https://*.wild.example")
    mp.setenv("MAX_BODY_BYTES", "1048576")
    mods = [m for m in sys.modules if m.startswith("threadmind_api")]
    saved = {m: sys.modules.pop(m) for m in mods}
    import threadmind_api.main as main
    main = importlib.reload(main)
    main.app.add_api_route("/api/_boom", lambda: 1 / 0)       # test-only route to exercise the 500 handler
    yield TestClient(main.app, raise_server_exceptions=False)
    for m in [m for m in sys.modules if m.startswith("threadmind_api")]:
        sys.modules.pop(m)
    sys.modules.update(saved)
    mp.undo()


def test_cors_allows_only_the_configured_https_origin(client):
    ok = client.get("/api/health", headers={"Origin": ORIGIN})
    assert ok.headers.get("access-control-allow-origin") == ORIGIN
    assert "access-control-allow-credentials" not in ok.headers
    for bad in ("https://evil.example", "http://insecure.example", "https://x.wild.example", "http://localhost:5173"):
        r = client.get("/api/health", headers={"Origin": bad})
        assert "access-control-allow-origin" not in r.headers, bad
    pre = client.options("/api/research/validate", headers={"Origin": "https://evil.example",
                                                            "Access-Control-Request-Method": "POST"})
    assert pre.status_code == 400 and "access-control-allow-origin" not in pre.headers


def test_docs_disabled(client):
    for p in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(p).status_code == 404


def test_health_mode_and_no_environment_leak(client):
    r = client.get("/api/health").json()
    assert r == {"status": "ok", "inference_backend": "not_configured", "mode": "public demo (recorded outputs)"}


def test_analyze_never_runs_inference(client):
    rec = [{"id": f"P00{i}", "text": "A synthetic record with enough text."} for i in (1, 2, 3)]
    r = client.post("/api/research/analyze", json={"records": rec, "model": "threadmind"})
    assert r.status_code == 503 and "not analysed by a model" in r.json()["detail"]


def test_validation_still_works(client):
    rec = [{"id": f"P00{i}", "text": "A synthetic record with enough text."} for i in (1, 2, 3)]
    assert client.post("/api/research/validate", json={"records": rec}).json()["valid"] is True


def test_body_limit(client):
    big = "x" * (1_048_576 + 10)
    r = client.post("/api/datasets/validate", content=f'{{"content": "{big}"}}', headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and "too large" in r.json()["detail"]


def test_training_rows_blocked_benchmark_rows_allowed(client):
    for k in ("train_v1", "seed_v0_1", "gen_v0_2"):
        assert client.get(f"/api/datasets/{k}/rows").status_code == 403
    assert client.get("/api/datasets/val_v1/rows").status_code == 404
    assert client.get("/api/datasets/bench_v1/rows", params={"limit": 2}).json()["total"] == 200
    big = client.get("/api/datasets/bench_v1/rows", params={"limit": 100})
    assert len(big.json()["rows"]) == 20 and big.json()["limit"] == 20 and len(big.content) < 100_000
    ds = {d["key"]: d for d in client.get("/api/datasets").json()}
    assert ds["train_v1"]["rows"] == 1020 and ds["train_v1"]["rows_available"] is False
    assert ds["bench_v1"]["rows_available"] is True


def test_validation_metadata_without_model_results(client):
    ds = {d["key"]: d for d in client.get("/api/datasets").json()}
    v = ds["val_v1"]
    assert v["rows"] == 200 and v["sha256"].startswith("1be7b1a8") and v["models_evaluated"] == []
    assert "No model has been evaluated" in v["role"] and v["rows_available"] is False


def test_document_whitelist(client):
    keys = {d["key"] for d in client.get("/api/reports").json()}
    assert {"evaluation-200", "remaining-errors", "val-dataset-card", "model-card"} <= keys
    for hidden in ("kaggle-readiness", "usage-log", "project-status", "repository-audit"):
        assert hidden not in keys
        assert client.get(f"/api/reports/{hidden}").status_code == 404


def test_generic_500_without_internals(client):
    r = client.get("/api/_boom")
    assert r.status_code == 500
    assert r.json() == {"detail": "Internal error. The public demo could not complete this request."}
    assert "ZeroDivision" not in r.text and "Traceback" not in r.text


def test_public_responses_contain_no_local_paths(client):
    import re
    pat = re.compile(r"(?i)[a-z]:[\\/]+(users|github work)|/mnt/[a-z]/|/home/|\barn:aws:iam::\d{12}|(?<![\d.])\d{12}(?![\d.])|DD-IAM")
    paths = ["/api/snapshot", "/api/models", "/api/datasets", "/api/evaluation/metrics", "/api/reports"]
    paths += [f"/api/reports/{d['key']}" for d in client.get("/api/reports").json()]
    for p in paths:
        assert not pat.search(client.get(p).text), p


def test_gzip_for_large_json(client):
    r = client.get("/api/snapshot", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip" and r.json()["product"]["name"] == "ThreadMind"
    assert "content-encoding" not in client.get("/api/health", headers={"Accept-Encoding": "gzip"}).headers  # tiny: not compressed


def test_unknown_route_is_plain_404(client):
    r = client.get("/api/../../etc/passwd")
    assert r.status_code == 404
