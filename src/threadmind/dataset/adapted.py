"""Turn an Adaption download back into ThreadMind rows so the full validator can run.

Adapted downloads carry original_prompt / original_completion and enhanced_prompt /
enhanced_completion (documented column names). Rows are matched to the local seed by
example_id when that column survives, otherwise by exact original_prompt text.
"""
from __future__ import annotations

import json
import re
from typing import Any

PROMPT_COLS = ("enhanced_prompt", "original_prompt", "prompt")
COMPLETION_COLS = ("enhanced_completion", "original_completion", "completion")


RECORD_BLOCK_RE = re.compile(
    r"^\[(?P<id>[A-Za-z0-9._:-]+)\] type: (?P<type>[^|\n]+?) \| year: (?P<year>\d{4}) \| (?P<tag>[^\n]+)\n"
    r"Title: (?P<title>[^\n]*)\nText: (?P<text>.*?)(?=\n\n\[|\Z)", re.M | re.S)
DESIGN_BY_TYPE = {"citation_note": "citation", "scientific_discussion": "discussion",
                  "preprint_announcement": "report_without_results"}


def parse_prompt_records(prompt: str) -> list[dict[str, Any]]:
    """Recover records from a prompt rendered in the ThreadMind format (used for Expand rows).

    study_design is inferred only from record_type; experimental vs observational vs
    no-results cannot be told apart from the type alone, so those stay 'unspecified'.
    """
    body = prompt.split("Research records:", 1)[-1].strip()
    out = []
    for m in RECORD_BLOCK_RE.finditer(body):
        rtype = m.group("type").strip()
        out.append({"id": m.group("id"), "record_type": rtype, "year": int(m.group("year")),
                    "title": m.group("title").strip(), "text": m.group("text").strip(),
                    "study_design": DESIGN_BY_TYPE.get(rtype, "unspecified"),
                    "synthetic": "synthetic" in m.group("tag")})
    return out


def _first(row: dict[str, Any], cols: tuple[str, ...]) -> str | None:
    for c in cols:
        v = row.get(c)
        if isinstance(v, str) and v.strip():
            return v
    return None


def _labels(completion: str) -> tuple[list[str], list[str]]:
    try:
        obj = json.loads(completion)
        return (sorted({r.get("relationship") for r in obj.get("relationships", []) if isinstance(r, dict)}),
                sorted({c.get("evidence_status") for c in obj.get("main_claims", []) if isinstance(c, dict)}))
    except (json.JSONDecodeError, AttributeError, TypeError):
        return [], []


def rebuild_rows(downloaded: list[dict[str, Any]], seed: list[dict[str, Any]],
                 version: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    by_id = {r["example_id"]: r for r in seed}
    by_prompt = {r["prompt"]: r for r in seed}
    rows: list[dict[str, Any]] = []
    unmatched = 0
    prompt_changed = completion_changed = label_drift = 0
    columns: set[str] = set()
    for i, d in enumerate(downloaded):
        columns |= set(d)
        src = by_id.get(d.get("example_id")) or by_prompt.get(d.get("original_prompt") or "")
        prompt = _first(d, PROMPT_COLS) or ""
        completion = _first(d, COMPLETION_COLS) or ""
        if src is None:
            unmatched += 1
            from threadmind.dataset.invent_normalize import normalize_completion, parse_records

            recs = parse_prompt_records(prompt)
            free_form = not recs
            if free_form:  # Expand writes its own prompt style; parse it like Invent output
                recs = parse_records(prompt)
            obj, norm_log, reason = normalize_completion(completion)
            if obj is not None:
                completion = json.dumps(obj, ensure_ascii=False)
            labels, statuses = _labels(completion)
            rows.append({"example_id": f"TM-EXP-{i:05d}", "dataset_version": version, "split": "train",
                         "category": "unassigned", "domain": "unassigned", "topic_key": None,
                         "prompt": prompt, "completion": completion, "origin": "adaption_expand",
                         "records": recs, "source_ids": [r["id"] for r in recs],
                         "relationship_labels": labels, "evidence_statuses": statuses,
                         "is_synthetic": True, "records_free_form": free_form,
                         "normalization_log": sorted(set(norm_log)), "normalization_rejection": reason,
                         "expand_row_source": d.get("expand_row_source"),
                         "validation_status": "unreviewed"})
            continue
        norm_log: list[str] = []
        if completion.lstrip().startswith("`"):
            from threadmind.dataset.invent_normalize import FENCE_RE

            m = FENCE_RE.match(completion)
            if m:
                completion = m.group(1)
                norm_log.append("stripped code fence")
        labels, statuses = _labels(completion)
        prompt_changed += prompt != src["prompt"]
        completion_changed += completion != src["completion"]
        label_drift += labels != src["relationship_labels"] or statuses != src["evidence_statuses"]
        rows.append({**src, "dataset_version": version, "prompt": prompt, "completion": completion,
                     "relationship_labels": labels, "evidence_statuses": statuses,
                     "origin": "adaption_adapted", "seed_example_id": src["example_id"],
                     "normalization_log": norm_log,
                     "validation_status": "unreviewed"})
    summary = {"downloaded_rows": len(downloaded), "matched_to_seed": len(downloaded) - unmatched,
               "unmatched_rows": unmatched, "prompt_changed": prompt_changed,
               "completion_changed": completion_changed, "label_or_status_drift_vs_seed": label_drift,
               "download_columns": sorted(columns)}
    return rows, summary
