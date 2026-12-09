"""Output contract for ThreadMind completions."""
from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator

__all__ = ["load_output_schema", "output_validator", "schema_errors"]


@lru_cache(maxsize=1)
def load_output_schema() -> dict[str, Any]:
    text = resources.files(__package__).joinpath("output_schema.json").read_text(encoding="utf-8")
    return json.loads(text)


@lru_cache(maxsize=1)
def output_validator() -> Draft202012Validator:
    schema = load_output_schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def schema_errors(obj: Any) -> list[str]:
    """Return human-readable schema violations (empty list when valid)."""
    errors = sorted(output_validator().iter_errors(obj), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in errors]
