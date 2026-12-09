"""Safe Adaption client setup and read-only connection test.

The API key is read from the environment or the project's .env via python-dotenv.
It is never printed, logged or written to any report.
"""
from __future__ import annotations

import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"
KEY_VAR = "ADAPTION_API_KEY"


class MissingAPIKey(RuntimeError):
    """Raised when ADAPTION_API_KEY is not configured."""


def load_env(path: Path = ENV_PATH) -> bool:
    """Load .env without overriding variables already set. Returns True if the file exists."""
    if path.exists():
        load_dotenv(path, override=False)
        return True
    return False


def key_status() -> dict[str, Any]:
    """Describe where the key comes from without revealing it."""
    env_file = load_env()
    value = os.environ.get(KEY_VAR, "")
    return {
        "env_file_exists": env_file,
        "key_present": bool(value.strip()),
        "key_looks_like_placeholder": value.strip().lower() in {"", "your_key", "changeme", "replace_me"},
    }


def get_client(**kwargs: Any) -> "Any":
    """Return an authenticated adaption.Adaption client, or raise MissingAPIKey."""
    status = key_status()
    if not status["key_present"] or status["key_looks_like_placeholder"]:
        raise MissingAPIKey(f"{KEY_VAR} is not set. Add it to {ENV_PATH} (see .env.example).")
    from adaption import Adaption

    return Adaption(**kwargs)


@dataclass
class ConnectionResult:
    ok: bool
    sdk_version: str
    base_url: str | None = None
    key: dict[str, Any] = field(default_factory=dict)
    checks: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _describe_error(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)
    text = str(exc)
    key = os.environ.get(KEY_VAR, "")
    if key and key in text:  # defensive: never echo the key
        text = text.replace(key, "***")
    return f"{type(exc).__name__}{f' (HTTP {status})' if status else ''}: {text[:400]}"


def connection_test() -> ConnectionResult:
    """Read-only authenticated checks. No credit-consuming call is made."""
    import adaption

    result = ConnectionResult(ok=False, sdk_version=adaption.__version__, key=key_status())
    try:
        client = get_client()
    except MissingAPIKey as exc:
        result.error = str(exc)
        return result
    result.base_url = str(client.base_url)

    # 1. datasets.list(limit=1): read-only, proves authentication.
    try:
        page = client.datasets.list(limit=1)
        result.checks["datasets.list"] = {"ok": True, "items_on_first_page": len(page.datasets)}
    except Exception as exc:
        result.checks["datasets.list"] = {"ok": False, "error": _describe_error(exc)}
    # 2. autoscientist.list_models(): read-only.
    try:
        models = client.autoscientist.list_models().models
        result.checks["autoscientist.list_models"] = {"ok": True, "model_count": len(models)}
    except Exception as exc:
        result.checks["autoscientist.list_models"] = {"ok": False, "error": _describe_error(exc)}

    result.ok = all(c.get("ok") for c in result.checks.values())
    if not result.ok:
        result.error = "; ".join(c["error"] for c in result.checks.values() if not c.get("ok"))
    return result
