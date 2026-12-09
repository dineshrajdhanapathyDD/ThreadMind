"""ThreadMind FastAPI app.

Run:  uvicorn threadmind_api.main:app --app-dir app/backend --port 8000

Serves verified project artifacts read-only. Live model inference is NOT configured: /api/research/analyze
returns 503 unless an inference backend is registered (none exists in this repository yet).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import PlainTextResponse

from . import documents, settings
from .paths import DATASET_FILES, read_jsonl
from .schemas import (AnalyzeRequest, DatasetValidateRequest, JobResult, JobStatus, ValidateRequest,
                      ValidateResponse)
from .security import BodyLimitMiddleware, GenericErrorMiddleware
from .snapshot import build_snapshot, demo_examples
from .validation import validate_dataset_text, validate_request


class InferenceBackend(Protocol):
    def analyze(self, records: list[dict[str, Any]], model: str) -> dict[str, Any]: ...


INFERENCE: InferenceBackend | None = None  # no verified serving exists yet
JOBS: dict[str, dict[str, Any]] = {}

_docs = {} if not settings.PUBLIC else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="ThreadMind API", version="0.1.0", debug=False,
              description="Research knowledge reconstruction: verified artifacts, validation, and (future) inference.",
              **_docs)
# Order: CORS (outermost) -> generic errors -> body limit -> routes. In public mode CORS allows only the
# exact HTTPS origins in ALLOWED_ORIGINS; no credentials; only the headers the frontend sends.
if settings.PUBLIC:
    # gzip JSON for browsers that ask for it (all do): ~5-8x less data transfer and faster pages.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.MAX_BODY_BYTES)
app.add_middleware(GenericErrorMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins(), allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"], max_age=600)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "inference_backend": "configured" if INFERENCE else "not_configured",
            "mode": "live" if INFERENCE else ("public demo (recorded outputs)" if settings.PUBLIC else "demo (recorded outputs)")}


@app.get("/api/snapshot")
def snapshot() -> dict[str, Any]:
    return build_snapshot()


@app.get("/api/evaluation/metrics")
def evaluation_metrics() -> dict[str, Any]:
    return build_snapshot()["evaluation"]


@app.get("/api/models")
def models() -> dict[str, Any]:
    m = build_snapshot()["model"]
    return {**m, "inference_backend": "configured" if INFERENCE else "not_configured"}


@app.get("/api/datasets")
def datasets() -> list[dict[str, Any]]:
    return build_snapshot()["datasets"]


@app.get("/api/datasets/{key}/rows")
def dataset_rows(key: str, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
                 category: str | None = None, domain: str | None = None, q: str | None = None) -> dict[str, Any]:
    if key not in DATASET_FILES:
        raise HTTPException(404, f"unknown dataset {key}")
    if settings.PUBLIC and key not in settings.PUBLIC_ROW_DATASETS:
        raise HTTPException(403, "Row browsing for this dataset is not available in the public demo. "
                                 "Statistics, hashes and validation results are shown instead.")
    if settings.PUBLIC:
        limit = min(limit, settings.PUBLIC_MAX_ROWS_PER_PAGE)
    rows = read_jsonl(DATASET_FILES[key])
    if category:
        rows = [r for r in rows if r.get("category") == category]
    if domain:
        rows = [r for r in rows if r.get("domain") == domain]
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in r.get("prompt", "").lower() or ql in r.get("example_id", "").lower()]
    page = rows[offset:offset + limit]
    keep = ("example_id", "category", "domain", "topic_key", "origin", "scenario_variant", "records", "completion",
            "relationship_labels", "evidence_statuses", "validation_status", "dataset_version", "is_synthetic")
    return {"total": len(rows), "offset": offset, "limit": limit, "rows": [{k: r.get(k) for k in keep} for r in page]}


@app.post("/api/datasets/validate")
def dataset_validate(req: DatasetValidateRequest) -> dict[str, Any]:
    return validate_dataset_text(req.content)


@app.get("/api/demo/examples")
def demo_list() -> list[dict[str, Any]]:
    return [{k: e[k] for k in ("example_id", "category", "domain", "scenario_variant")} for e in demo_examples()]


@app.get("/api/demo/examples/{example_id}")
def demo_example(example_id: str) -> dict[str, Any]:
    for e in demo_examples():
        if e["example_id"] == example_id:
            return e
    raise HTTPException(404, f"{example_id} is not a demo example")


@app.post("/api/research/validate", response_model=ValidateResponse)
def research_validate(req: ValidateRequest) -> ValidateResponse:
    return validate_request(req.records, req.reconstruction)


@app.post("/api/research/analyze", response_model=JobStatus, status_code=202)
def research_analyze(req: AnalyzeRequest) -> JobStatus:
    if INFERENCE is None:
        raise HTTPException(503, settings.PUBLIC_INFERENCE_MESSAGE if settings.PUBLIC else
                            "Live inference is not configured. ThreadMind outputs in this app are recorded Kaggle "
                            "evaluation outputs (demo mode).")
    job_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    job = {"job_id": job_id, "status": "running", "model": req.model, "created_at": now, "error": None}
    JOBS[job_id] = job
    try:
        job["result"] = INFERENCE.analyze([r.model_dump() for r in req.records], req.model)
        job["status"] = "succeeded"
    except Exception as exc:  # report the backend error to the caller
        job.update(status="failed", error=f"{type(exc).__name__}: {exc}")
    return JobStatus(**{k: job[k] for k in ("job_id", "status", "model", "created_at", "error")})


@app.get("/api/research/jobs/{job_id}", response_model=JobStatus)
def research_job(job_id: str) -> JobStatus:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "unknown job")
    return JobStatus(**{k: job[k] for k in ("job_id", "status", "model", "created_at", "error")})


@app.get("/api/research/results/{job_id}", response_model=JobResult)
def research_result(job_id: str) -> JobResult:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "unknown job")
    if job["status"] != "succeeded":
        raise HTTPException(409, f"job status is {job['status']}")
    return JobResult(job_id=job_id, model=job["model"], reconstruction=job["result"])


def _doc_visible(key: str) -> bool:
    return not settings.PUBLIC or key in settings.PUBLIC_DOCUMENTS


@app.get("/api/reports")
def reports() -> list[dict[str, Any]]:
    return [d for d in documents.list_documents() if _doc_visible(d["key"])]


@app.get("/api/reports/{key}", response_class=PlainTextResponse)
def report(key: str) -> PlainTextResponse:
    if not _doc_visible(key):
        raise HTTPException(404, "unknown or unavailable document")
    doc = documents.get_document(key)
    if not doc:
        raise HTTPException(404, "unknown or unavailable document")
    name, text = doc
    return PlainTextResponse(text, media_type="text/markdown",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})
