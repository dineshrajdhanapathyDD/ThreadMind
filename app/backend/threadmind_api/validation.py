"""Input validation reusing the project's validators (threadmind.schemas / threadmind.validation)."""
from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from threadmind.schemas import schema_errors
from threadmind.validation.checks import FABRICATION_RE, check_row, dataset_checks

from .schemas import Issue, ResearchRecord, ValidateResponse

ID_IN_TEXT = re.compile(r"\bP\d{3}\b")


def validate_records(records: list[dict[str, Any]]) -> list[Issue]:
    issues: list[Issue] = []
    if not 3 <= len(records) <= 6:
        issues.append(Issue(level="error", code="record_count", message=f"expected 3-6 records, got {len(records)}"))
    seen: set[str] = set()
    for i, r in enumerate(records):
        try:
            rec = ResearchRecord.model_validate(r)
        except ValidationError as exc:
            for e in exc.errors():
                issues.append(Issue(level="error", code="record_field",
                                    message=f"record[{i}].{'.'.join(map(str, e['loc']))}: {e['msg']}"))
            continue
        if rec.id in seen:
            issues.append(Issue(level="error", code="duplicate_id", message=f"record id {rec.id} appears twice"))
        seen.add(rec.id)
        if FABRICATION_RE.search(rec.text):
            issues.append(Issue(level="warning", code="citation_marker",
                                message=f"{rec.id} contains a DOI/URL/author-style citation; it is kept as text, not resolved"))
    for r in records:
        for ref in set(ID_IN_TEXT.findall(str(r.get("text", "")))):
            if seen and ref not in seen:
                issues.append(Issue(level="warning", code="unknown_reference",
                                    message=f"{r.get('id')} mentions {ref}, which is not a supplied record"))
    return issues


def validate_reconstruction(rec: dict[str, Any], record_ids: set[str]) -> list[Issue]:
    issues = [Issue(level="error", code="schema", message=m) for m in schema_errors(rec)]
    if record_ids:
        refs: set[str] = set()
        for c in rec.get("main_claims", []) or []:
            refs |= set(c.get("source_ids", []) if isinstance(c, dict) else [])
        for r in rec.get("relationships", []) or []:
            if isinstance(r, dict):
                refs |= {r.get("source_id"), r.get("target_id")}
        for bad in sorted(x for x in refs if x and x not in record_ids):
            issues.append(Issue(level="error", code="invalid_source_id", message=f"{bad} is not a supplied record"))
    return issues


def validate_request(records: list[dict[str, Any]] | None, reconstruction: dict[str, Any] | None) -> ValidateResponse:
    issues: list[Issue] = []
    if records is None and reconstruction is None:
        issues.append(Issue(level="error", code="empty", message="provide records and/or a reconstruction"))
    if records is not None:
        issues += validate_records(records)
    ids = {str(r.get("id")) for r in records or [] if isinstance(r, dict) and r.get("id")}
    if reconstruction is not None:
        issues += validate_reconstruction(reconstruction, ids)
    return ValidateResponse(valid=not any(i.level == "error" for i in issues), record_count=len(records or []),
                            issues=issues, reconstruction_checked=reconstruction is not None)


def validate_dataset_text(content: str) -> dict[str, Any]:
    """Validate an uploaded JSONL/JSON dataset in memory. Nothing is written to disk."""
    text = content.strip()
    rows: list[dict[str, Any]] = []
    parse_errors: list[dict[str, Any]] = []
    if text.startswith("["):
        try:
            data = json.loads(text)
            rows = [r for r in data if isinstance(r, dict)]
        except json.JSONDecodeError as exc:
            parse_errors.append({"line": exc.lineno, "error": exc.msg})
    else:
        for n, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    rows.append(obj)
                else:
                    parse_errors.append({"line": n, "error": "not a JSON object"})
            except json.JSONDecodeError as exc:
                parse_errors.append({"line": n, "error": exc.msg})
    per_row = []
    codes: dict[str, int] = {}
    for r in rows[:5000]:
        errs = [i for i in check_row(r)[0] if i.level == "error"]
        for e in errs:
            codes[e.code] = codes.get(e.code, 0) + 1
        per_row.append({"example_id": r.get("example_id"), "errors": [f"{e.code}: {e.message}" for e in errs[:5]]})
    ds = [i.to_dict() for i in dataset_checks(rows[:5000])[0] if i.level == "error"]
    return {"rows": len(rows), "parse_errors": parse_errors[:50], "rows_with_errors": sum(bool(p["errors"]) for p in per_row),
            "errors_by_code": codes, "dataset_errors": ds[:50], "rows_checked": min(len(rows), 5000),
            "per_row": [p for p in per_row if p["errors"]][:100],
            "note": "Structural and grounding checks only; not a scientific review. Nothing was saved."}
