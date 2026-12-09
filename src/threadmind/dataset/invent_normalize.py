"""Normalize Adaption Invent rows into ThreadMind rows without changing their meaning.

Allowed mechanical transformations (each logged per row):
  * strip a markdown code fence around the JSON completion
  * a list item written as a plain string becomes an object, with source_ids set to the record
    IDs that the string itself mentions (limitations, unresolved_questions, contradictions)
  * a string-valued limitations / unresolved_questions / contradictions field becomes a one-item list
  * a progression item written as a string becomes {step, source_id, description} when it names
    exactly one record ID
Not done (row is rejected instead): remapping label values, inventing source IDs, dropping keys.
Rows that mention real-world citation markers or named public benchmarks are excluded.
"""
from __future__ import annotations

import json
import re
from typing import Any

ID_RE = re.compile(r"\bP\d{3}\b")
FENCE_RE = re.compile(r"^\s*`{3}(?:json)?\s*(.*?)\s*`{3}\s*$", re.S | re.I)
# Markers of real-world publication metadata or named public benchmarks.
REAL_WORLD_RE = re.compile(r"(\bet al\.?|\bdoi\b|10\.\d{4,9}/|arXiv|https?://|\bPMID\b|\bImageNet\b|\bCIFAR|\bMNIST\b|"
                           r"\bCOCO\b|\bGLUE\b|\bSQuAD\b|\bPDBbind\b|\bResNet|\bGPT-\d|\bBERT\b)", re.I)
RECORD_START_RE = re.compile(r"(?m)^[ \t>*#\-]*(?:Record\s+|ID:\s*|\[)?\**(P\d{3})\b\**\]?")


def parse_records(prompt: str) -> list[dict[str, Any]]:
    starts = [(m.start(), m.group(1)) for m in RECORD_START_RE.finditer(prompt)]
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, (pos, rid) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(prompt)
        seg = prompt[pos:end].strip()
        if rid in seen:  # a later line mentioning the ID at line start; keep the first block
            records[-1]["text"] += "\n" + seg
            continue
        seen.add(rid)
        head = seg.splitlines()[0]
        m = re.search(r"[\[(]([^\])]{3,80})[\])]", head)
        records.append({"id": rid, "record_type": (m.group(1).strip() if m else "unspecified"),
                        "year": None, "title": head[:160], "text": seg, "study_design": "unspecified",
                        "synthetic": True})
    return records


def _ids(text: str) -> list[str]:
    return list(dict.fromkeys(ID_RE.findall(text)))


def normalize_completion(raw: str) -> tuple[dict[str, Any] | None, list[str], str | None]:
    """Return (object, transformation log, rejection reason)."""
    log: list[str] = []
    text = raw or ""
    m = FENCE_RE.match(text)
    if m:
        text = m.group(1)
        log.append("stripped code fence")
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, log, f"completion is not JSON: {exc.msg}"
    if not isinstance(obj, dict):
        return None, log, "completion JSON is not an object"

    def as_list(key: str) -> list[Any]:
        val = obj.get(key)
        if isinstance(val, str):
            log.append(f"{key}: string -> one-item list")
            return [val]
        return val if isinstance(val, list) else []

    specs = {"limitations": "limitation", "unresolved_questions": "question", "contradictions": "description"}
    for key, field in specs.items():
        if key not in obj:
            continue
        out = []
        for item in as_list(key):
            if isinstance(item, str):
                ids = _ids(item)
                if key == "limitations" and not ids:
                    return None, log, f"{key} item names no record ID: {item[:80]!r}"
                if key == "contradictions" and len(ids) < 2:
                    return None, log, f"contradiction names fewer than two record IDs: {item[:80]!r}"
                out.append({field: item, "source_ids": ids})
                log.append(f"{key}: string item -> object (ids from text)")
            elif isinstance(item, dict) and "source_ids" not in item and isinstance(item.get(field), str):
                ids = _ids(item[field])
                if (key == "contradictions" and len(ids) < 2) or (key == "limitations" and not ids):
                    return None, log, f"{key} object has no source_ids and its text names too few IDs"
                out.append({**item, "source_ids": ids})
                log.append(f"{key}: missing source_ids filled from the item's own text")
            else:
                out.append(item)
        obj[key] = out
    conf = obj.get("overall_confidence")
    if isinstance(conf, str) and conf != conf.lower() and conf.lower() in ("low", "moderate", "high"):
        obj["overall_confidence"] = conf.lower()
        log.append("overall_confidence: lower-cased")
    if isinstance(obj.get("research_progression"), list):
        prog = []
        for i, item in enumerate(obj["research_progression"], start=1):
            if isinstance(item, str):
                ids = _ids(item)
                if len(ids) != 1:
                    return None, log, f"progression string names {len(ids)} record IDs: {item[:80]!r}"
                prog.append({"step": i, "source_id": ids[0], "description": item})
                log.append("research_progression: string item -> object")
            else:
                prog.append(item)
        obj["research_progression"] = prog
    return obj, log, None


def normalize_rows(raw_rows: list[dict[str, Any]], dataset_id: str, version: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (normalized rows, rejected rows with reasons)."""
    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for i, r in enumerate(raw_rows):
        eid = f"TM-INV-{i + 1:04d}"
        prompt, comp = r.get("enhanced_prompt") or "", r.get("enhanced_completion") or ""
        hit = REAL_WORLD_RE.search(prompt + "\n" + comp)
        if hit:
            rejected.append({"example_id": eid, "reason": f"real-world reference: {hit.group(0)!r}"})
            continue
        obj, log, reason = normalize_completion(comp)
        if reason:
            rejected.append({"example_id": eid, "reason": reason})
            continue
        records = parse_records(prompt)
        rel = sorted({x.get("relationship") for x in obj.get("relationships", []) if isinstance(x, dict)})
        st = sorted({x.get("evidence_status") for x in obj.get("main_claims", []) if isinstance(x, dict)})
        kept.append({"example_id": eid, "dataset_version": version, "split": "train", "category": "unassigned",
                     "domain": "unassigned", "topic_key": None, "is_synthetic": True, "origin": "adaption_invent",
                     "source_dataset_id": dataset_id, "source_row_index": i, "prompt": prompt,
                     "completion": json.dumps(obj, ensure_ascii=False), "records": records,
                     "source_ids": [x["id"] for x in records], "relationship_labels": rel, "evidence_statuses": st,
                     "validation_status": "unreviewed", "normalization_log": sorted(set(log))})
    return kept, rejected
