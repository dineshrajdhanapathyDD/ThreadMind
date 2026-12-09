"""Runtime settings. Local development needs none of these; the public demo sets them on Lambda.

THREADMIND_PUBLIC=1        public demo mode: document whitelist, no training rows, no API docs,
                           1 MB body limit, generic errors. Inference stays disabled in every mode.
ALLOWED_ORIGINS            comma-separated exact origins for CORS (public mode). No wildcard is accepted.
MAX_BODY_BYTES             request body limit in public mode (default 1,048,576).
"""
from __future__ import annotations

import os

PUBLIC = os.environ.get("THREADMIND_PUBLIC", "") == "1"
LOCAL_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
MAX_BODY_BYTES = int(os.environ.get("MAX_BODY_BYTES", "1048576"))


def allowed_origins() -> list[str]:
    if not PUBLIC:
        return LOCAL_ORIGINS
    raw = [o.strip().rstrip("/") for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
    return [o for o in raw if o.startswith("https://") and "*" not in o]


# Document keys served in public mode. Internal working notes with local/Kaggle paths, CLI commands or
# account-specific details (kaggle-readiness, usage-log, project-status, repository-audit) are excluded.
PUBLIC_DOCUMENTS = frozenset({
    "evaluation-200", "remaining-errors", "evaluation-20", "preflight-200", "val-dataset-card",
    "val-independence-audit", "gold-label-policy", "enhancement-proposal", "validation-plan",
    "release-checklist", "dataset-card", "model-card", "reproducibility",
})
# Dataset row browsing in public mode: the held-out benchmark only. Training rows are not served.
PUBLIC_ROW_DATASETS = frozenset({"bench_v1"})
# Rows per page in public mode (the UI asks for 15). Caps the largest response at about 85 KB, which bounds
# data-transfer cost under abuse; the local limit stays 100.
PUBLIC_MAX_ROWS_PER_PAGE = 20

PUBLIC_INFERENCE_MESSAGE = ("Live inference is currently unavailable in this public demo. Submissions are not analysed "
                            "by a model; recorded outputs from the Kaggle evaluation runs are shown instead.")
