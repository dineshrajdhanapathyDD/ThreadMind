"""ThreadMind workflow over the Adaption SDK (adaption 0.20.0).

Safety model
------------
* Free calls (list, get, status, list_models, recommend_hyperparams, estimates) run freely.
* Every credit-consuming call has two steps:
    1. `quote_*`  calls the SDK with estimate=True and writes reports/estimates/<op>.json,
       including a hash of the exact parameters.
    2. `execute_*` refuses to run unless that estimate file exists, its parameters hash
       matches the call about to be made, and the caller passes approved=True
       (scripts set this only with --execute).
  AutoScientist has no estimate option in the API, so train_autoscientist.py requires the
  user to state the cost they saw in the app.
* IDs of everything created are appended to reports/adaption_state.json.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from threadmind.adaption_client import PROJECT_ROOT, get_client

log = logging.getLogger(__name__)

REPORTS = PROJECT_ROOT / "reports"
ESTIMATES = REPORTS / "estimates"
STATE_FILE = REPORTS / "adaption_state.json"


class ApprovalError(RuntimeError):
    """Raised when a paid operation is attempted without a matching approved estimate."""


# ------------------------------------------------------------------ utilities
def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_jsonable(obj: Any) -> Any:
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(x) for x in obj]
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    return obj


def write_json(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(to_jsonable(data), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    return path


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def params_hash(params: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(params, sort_keys=True, default=str).encode()).hexdigest()[:16]


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_state() -> dict[str, Any]:
    return read_json(STATE_FILE) if STATE_FILE.exists() else {"datasets": {}, "runs": {}, "events": []}


def record(kind: str, key: str, data: dict[str, Any]) -> None:
    """Store a created dataset/run under state[kind][key] and log an event."""
    state = load_state()
    state.setdefault(kind, {})[key] = {**data, "recorded_at": now()}
    state.setdefault("events", []).append({"at": now(), "kind": kind, "key": key,
                                           "id": data.get("dataset_id") or data.get("run_id")})
    write_json(STATE_FILE, state)


def dataset_id_for(key: str) -> str:
    entry = load_state().get("datasets", {}).get(key)
    if not entry:
        raise KeyError(f"no dataset recorded under '{key}' in {STATE_FILE}")
    return entry["dataset_id"]


# ------------------------------------------------------------------ approval gate
def save_quote(op: str, params: dict[str, Any], response: Any, extra: dict[str, Any] | None = None) -> Path:
    data = {"operation": op, "quoted_at": now(), "params": params, "params_hash": params_hash(params),
            "response": to_jsonable(response), "label": "Adaption quote (estimate=True); not consumption",
            **(extra or {})}
    return write_json(ESTIMATES / f"{op}.json", data)


def require_approval(op: str, params: dict[str, Any], approved: bool) -> dict[str, Any]:
    path = ESTIMATES / f"{op}.json"
    if not path.exists():
        raise ApprovalError(f"No estimate found for '{op}'. Run the quote step first.")
    quote = read_json(path)
    if quote["params_hash"] != params_hash(params):
        raise ApprovalError(f"Parameters differ from the quoted '{op}' call ({path}). Re-quote first.")
    if not approved:
        raise ApprovalError(f"'{op}' needs explicit approval (--execute) after reviewing {path}.")
    return quote


def _balance(client: Any) -> float | None:
    """Team balance via a free Invent estimate (the documented field available_credits)."""
    try:
        r = client.datasets.invent(rows=10, estimate=True, name="threadmind-balance-check",
                                   dataset_prompt="Balance check for ThreadMind scientific research reconstruction data.")
        return float(r.available_credits)
    except Exception as exc:  # balance is informative; do not fail the workflow on it
        log.warning("balance check failed: %s", type(exc).__name__)
        return None


def run_paid(op: str, params: dict[str, Any], approved: bool, call: Callable[[Any], Any]) -> Any:
    """Gate, record balance before/after, execute."""
    quote = require_approval(op, params, approved)
    client = get_client()
    before = _balance(client)
    log.info("executing %s (quote %s)", op, quote["params_hash"])
    response = call(client)
    ledger = {"operation": op, "executed_at": now(), "params_hash": quote["params_hash"],
              "quote": quote["response"], "available_credits_before": before,
              "response": to_jsonable(response),
              "note": "Actual consumption = balance before - balance after, read once the job finishes."}
    write_json(REPORTS / "ledger" / f"{op}-{int(time.time())}.json", ledger)
    return response


# ------------------------------------------------------------------ read-only helpers
def invent_domains() -> Any:
    return get_client().datasets.invent_domains()


def list_models() -> list[dict[str, Any]]:
    return [m.to_dict() for m in get_client().autoscientist.list_models().models]


def dataset_info(dataset_id: str) -> dict[str, Any]:
    c = get_client()
    return {"dataset": c.datasets.get(dataset_id).to_dict(), "status": c.datasets.get_status(dataset_id).to_dict()}


def wait_dataset(dataset_id: str, timeout: float = 3600.0) -> Any:
    return get_client().datasets.wait_for_completion(dataset_id, timeout=timeout)


def download_dataset(dataset_id: str, out: Path, file_format: str = "jsonl") -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with get_client().datasets.with_streaming_response.download(dataset_id, file_format=file_format) as resp:  # type: ignore[arg-type]
        resp.stream_to_file(out)
    return out


def evaluation(dataset_id: str) -> Any:
    return get_client().datasets.get_evaluation(dataset_id)


def recommend_hyperparams(dataset_id: str, model: str | None = None) -> Any:
    kwargs: dict[str, Any] = {"dataset_id": dataset_id}
    if model:
        kwargs["model"] = model
    return get_client().autoscientist.recommend_hyperparams(**kwargs)


def get_run(run_id: str) -> Any:
    return get_client().autoscientist.get(run_id)


# ------------------------------------------------------------------ Invent
def invent_params(name: str, rows: int, dataset_prompt: str, domains: list[str] | None = None,
                  subdomains: list[str] | None = None) -> dict[str, Any]:
    p: dict[str, Any] = {"name": name, "rows": rows, "dataset_prompt": dataset_prompt,
                         "training_type": "instruction_dataset"}
    if domains:
        p["domains"] = domains
    if subdomains:
        p["subdomains"] = subdomains
    return p


def quote_invent(params: dict[str, Any]) -> tuple[Any, Path]:
    r = get_client().datasets.invent(**params, estimate=True)
    return r, save_quote("invent", params, r)


def execute_invent(params: dict[str, Any], approved: bool, key: str = "invent") -> Any:
    idem = f"threadmind-invent-{params_hash(params)}"
    r = run_paid("invent", params, approved, lambda c: c.datasets.invent(**params, idempotency_key=idem))
    record("datasets", key, {"dataset_id": r.id, "source": "adaption_invent", "params": params, "rows_requested": params["rows"]})
    return r


# ------------------------------------------------------------------ upload (free) and adapt
def upload(path: Path, name: str, key: str, processing_mode: str = "adapt") -> Any:
    r = get_client().datasets.upload_file(path, name=name, processing_mode=processing_mode)  # type: ignore[arg-type]
    rd = to_jsonable(r)
    dataset_id = rd.get("dataset_id") or rd.get("id")
    record("datasets", key, {"dataset_id": dataset_id, "source": "local_upload", "file": str(path.relative_to(PROJECT_ROOT)),
                             "sha256": file_sha256(path), "processing_mode": processing_mode, "response": rd})
    return r


def adapt_params(column_mapping: dict[str, Any], blueprint: str, recipes: dict[str, bool],
                 max_rows: int | None = None, expand: dict[str, int] | None = None,
                 length: str | None = None) -> dict[str, Any]:
    brand: dict[str, Any] = {"blueprint": blueprint, "hallucination_mitigation": False}
    if length:
        brand["length"] = length
    p: dict[str, Any] = {"column_mapping": column_mapping, "brand_controls": brand,
                         "recipe_specification": {"recipes": recipes}, "training_type": "instruction_dataset"}
    if max_rows:
        p["job_specification"] = {"max_rows": max_rows}
    # Always state the expansion explicitly. An estimate=True call SAVES its expansion fields on the
    # dataset, and a later adapt call that omits them reuses the saved selection (docs: "With none of
    # them, the run uses the selection saved on the dataset"). `language_expansion: null` is the
    # documented way to clear it.
    if expand:
        p["expand"] = expand
    else:
        p["language_expansion"] = None
    return p


def _op_name(base: str, dataset_id: str, params: dict[str, Any]) -> str:
    return f"{base}-{dataset_id[-8:]}-{params_hash(params)[:6]}"


def quote_adapt(dataset_id: str, params: dict[str, Any]) -> tuple[Any, Path, str]:
    """Free estimate. WARNING: the server saves these settings on the dataset (see adapt_params)."""
    op = _op_name("adapt", dataset_id, params)
    r = get_client().datasets.adapt(dataset_id, **params, estimate=True)
    return r, save_quote(op, {"dataset_id": dataset_id, **params}, r), op


def execute_adapt(dataset_id: str, params: dict[str, Any], approved: bool, key: str) -> Any:
    op = _op_name("adapt", dataset_id, params)
    idem = f"threadmind-{op}"
    call_params = dict(params)
    if "job_specification" in call_params:
        call_params["job_specification"] = {**call_params["job_specification"], "idempotency_key": idem}
    else:
        call_params["job_specification"] = {"idempotency_key": idem}
    quote = read_json(ESTIMATES / f"{op}.json")
    r = run_paid(op, {"dataset_id": dataset_id, **params}, approved,
                 lambda c: c.datasets.adapt(dataset_id, **call_params))
    launched = to_jsonable(r)
    quoted = quote["response"].get("estimatedCreditsConsumed")
    charged = launched.get("estimatedCreditsConsumed")
    if quoted is not None and charged is not None and charged != quoted:
        log.error("LAUNCH DIFFERS FROM QUOTE: quoted %s credits, launch reports %s", quoted, charged)
    record("datasets", key, {"dataset_id": launched.get("dataset_id") or dataset_id, "input_dataset_id": dataset_id,
                             "source": "adaption_adapt", "run_id": r.run_id, "params": params,
                             "quoted_credits": quoted, "launch_reported_credits": charged})
    return r


# ------------------------------------------------------------------ AutoScientist
def train_params(dataset_id: str, model: str | None, column_mapping: dict[str, str] | None = None) -> dict[str, Any]:
    p: dict[str, Any] = {"dataset_id": dataset_id, "training_method": "instruction"}
    if model:
        p["model"] = model
    if column_mapping:
        p["column_mapping"] = column_mapping
    return p


def save_training_quote(params: dict[str, Any], recommendation: Any, app_cost_note: str) -> Path:
    """AutoScientist has no estimate=True; store the recommendation plus the cost the user saw in the app."""
    return save_quote("autoscientist", params, recommendation,
                      {"app_cost_note": app_cost_note,
                       "label": "No API estimate exists for AutoScientist; cost note supplied by the user from the app"})


def execute_training(params: dict[str, Any], approved: bool, key: str = "threadmind-sft") -> Any:
    idem = f"threadmind-train-{params_hash(params)}"
    r = run_paid("autoscientist", params, approved, lambda c: c.autoscientist.create(**params, idempotency_key=idem))
    record("runs", key, {"run_id": r.id, "dataset_id": params["dataset_id"], "model": r.model,
                         "params": params, "status": r.status})
    return r


def download_checkpoint(run_id: str, out: Path) -> Path:
    c = get_client()
    run = c.autoscientist.get(run_id)
    if run.status != "succeeded":
        raise RuntimeError(f"run {run_id} status is {run.status}; nothing to download")
    if not run.download_available:
        raise RuntimeError(f"run {run_id} succeeded but download_available is false")
    out.parent.mkdir(parents=True, exist_ok=True)
    with c.autoscientist.with_streaming_response.download(run_id) as resp:
        resp.stream_to_file(out)
    return out
