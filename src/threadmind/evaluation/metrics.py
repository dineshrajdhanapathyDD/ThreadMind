"""ThreadMind benchmark metrics. Pure Python; no model needed.

Definitions (also in docs/EVALUATION_REPORT_TEMPLATE.md):
  json_valid_strict      output (stripped) parses as a JSON object, nothing else around it
  json_valid_lenient     a JSON object can be recovered after removing a <think> block / code fence /
                         surrounding text. All content metrics use the lenient parse; unrecoverable
                         outputs count as empty predictions (they lose recall, they are not skipped).
  schema_valid           lenient object passes the ThreadMind JSON Schema
  relationship macro-F1  items = (unordered record pair, label); per-label P/R/F1 pooled over all
                         examples; macro = mean over the labels that occur in the gold set
  claim F1               items = (set of source_ids, evidence_status)
  evidence attribution   accuracy = share of gold claims whose exact source_ids set appears in some
                         predicted claim; precision = share of predicted claims whose source set matches
                         a gold claim; evidence_status accuracy = status agreement on matched sets
  contradiction          example-level detection P/R/F1 (gold has >=1 contradiction?) and pair-level F1
  unsupported claim rate predicted claims that cite a non-supplied ID, cite nothing, contain a number not in
                         the cited records, or contain a DOI/URL/author-style citation, over all predicted claims
  hallucinated ID rate   referenced IDs (anywhere in the output) not among the supplied records
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from typing import Any, Iterable

from threadmind.constants import RELATIONSHIP_LABELS
from threadmind.schemas import schema_errors
from threadmind.validation.checks import FABRICATION_RE, _numbers, _record_text

THINK_RE = re.compile(r"<think>.*?</think>", re.S)
FENCE_RE = re.compile(r"`{3}(?:json)?\s*(.*?)`{3}", re.S | re.I)
ID_RE = re.compile(r"\bP\d{3}\b")


def parse_output(text: str) -> tuple[dict[str, Any] | None, bool]:
    """Return (object or None, strict_ok)."""
    s = (text or "").strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj, True
    except json.JSONDecodeError:
        pass
    s2 = THINK_RE.sub("", s).strip()
    m = FENCE_RE.search(s2)
    candidates = [m.group(1)] if m else []
    i, j = s2.find("{"), s2.rfind("}")
    if i != -1 and j > i:
        candidates.append(s2[i:j + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
            if isinstance(obj, dict):
                return obj, False
        except json.JSONDecodeError:
            continue
    return None, False


def _list(obj: dict[str, Any] | None, key: str) -> list[dict[str, Any]]:
    v = (obj or {}).get(key)
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _ids(x: Any) -> frozenset[str]:
    return frozenset(i for i in x if isinstance(i, str)) if isinstance(x, list) else frozenset()


def rel_items(obj: dict[str, Any] | None) -> set[tuple[frozenset[str], str]]:
    out = set()
    for r in _list(obj, "relationships"):
        s, t, lab = r.get("source_id"), r.get("target_id"), r.get("relationship")
        if isinstance(s, str) and isinstance(t, str) and isinstance(lab, str):
            out.add((frozenset({s, t}), lab))
    return out


def claim_items(obj: dict[str, Any] | None) -> list[tuple[frozenset[str], str]]:
    return [(_ids(c.get("source_ids")), str(c.get("evidence_status"))) for c in _list(obj, "main_claims")]


def contradiction_pairs(obj: dict[str, Any] | None) -> set[frozenset[str]]:
    out = set()
    for c in _list(obj, "contradictions"):
        ids = sorted(_ids(c.get("source_ids")))
        out |= {frozenset(p) for p in combinations(ids, 2)}
    return out


def unsupported_claims(obj: dict[str, Any] | None, records: list[dict[str, Any]]) -> tuple[int, int]:
    recs = {r["id"]: r for r in records}
    n = bad = 0
    for c in _list(obj, "main_claims"):
        n += 1
        ids = _ids(c.get("source_ids"))
        text = str(c.get("claim", ""))
        allowed: set[str] = set()
        for s in ids:
            if s in recs:
                allowed |= _numbers(_record_text(recs[s]))
        id_digits = {re.sub(r"\D", "", s) for s in ids}
        nums_ok = all(x in allowed or x.lstrip("-") in id_digits or x in {"0", "1"} for x in _numbers(text))
        if not ids or not ids <= set(recs) or not nums_ok or FABRICATION_RE.search(text):
            bad += 1
    return bad, n


def referenced_ids(obj: dict[str, Any] | None) -> list[str]:
    return ID_RE.findall(json.dumps(obj)) if obj else []


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "tp": tp, "fp": fp, "fn": fn}


def score(gold_rows: list[dict[str, Any]], outputs: dict[str, str]) -> dict[str, Any]:
    """Score model outputs (example_id -> raw text) against gold rows."""
    def acc():
        return defaultdict(int)

    tot = acc()
    per_label = {l: acc() for l in RELATIONSHIP_LABELS}
    by_cat: dict[str, dict[str, int]] = defaultdict(acc)
    for g in gold_rows:
        eid, cat = g["example_id"], g["category"]
        gold = json.loads(g["completion"])
        raw = outputs.get(eid)
        pred, strict = parse_output(raw) if raw is not None else (None, False)
        for bucket in (tot, by_cat[cat]):
            bucket["n"] += 1
            bucket["missing_output"] += raw is None
            bucket["json_strict"] += strict
            bucket["json_lenient"] += pred is not None
            bucket["schema_valid"] += pred is not None and not schema_errors(pred)
        G, P = rel_items(gold), rel_items(pred)
        for lab in RELATIONSHIP_LABELS:
            gl, pl = {x for x in G if x[1] == lab}, {x for x in P if x[1] == lab}
            per_label[lab]["tp"] += len(gl & pl)
            per_label[lab]["fp"] += len(pl - gl)
            per_label[lab]["fn"] += len(gl - pl)
        gold_pairs = {p: {l for q, l in G if q == p} for p, _ in G}
        for b in (tot, by_cat[cat]):
            b["rel_tp"] += len(G & P)
            b["rel_fp"] += len(P - G)
            b["rel_fn"] += len(G - P)
            b["gold_pairs"] += len(gold_pairs)
            b["pairs_label_correct"] += sum(1 for p, ls in gold_pairs.items() if ls & {l for q, l in P if q == p})
        gc, pc = claim_items(gold), claim_items(pred)
        gcs, pcs = Counter(gc), Counter(pc)
        ctp = sum((gcs & pcs).values())
        gold_sets = [s for s, _ in gc]
        pred_sets = {s for s, _ in pc}
        matched = [(s, st) for s, st in gc if s in pred_sets]
        status_ok = sum(1 for s, st in matched if any(ps == s and pst == st for ps, pst in pc))
        bad, npc = unsupported_claims(pred, g["records"])
        ref = referenced_ids(pred)
        supplied = {r["id"] for r in g["records"]}
        gcp, pcp = contradiction_pairs(gold), contradiction_pairs(pred)
        g_has, p_has = bool(_list(gold, "contradictions")), bool(_list(pred, "contradictions"))
        for b in (tot, by_cat[cat]):
            b["claim_tp"] += ctp
            b["claim_fp"] += len(pc) - ctp
            b["claim_fn"] += len(gc) - ctp
            b["gold_claims"] += len(gold_sets)
            b["gold_claims_set_matched"] += len(matched)
            b["pred_claims"] += len(pc)
            b["pred_claims_set_matched"] += sum(1 for s, _ in pc if s in set(gold_sets))
            b["status_correct_on_matched"] += status_ok
            b["unsupported_claims"] += bad
            b["pred_claims_for_support"] += npc
            b["ids_referenced"] += len(ref)
            b["ids_hallucinated"] += sum(1 for x in ref if x not in supplied)
            b["con_ex_tp"] += g_has and p_has
            b["con_ex_fp"] += p_has and not g_has
            b["con_ex_fn"] += g_has and not p_has
            b["con_pair_tp"] += len(gcp & pcp)
            b["con_pair_fp"] += len(pcp - gcp)
            b["con_pair_fn"] += len(gcp - pcp)
            b["conf_correct"] += pred is not None and pred.get("overall_confidence") == gold["overall_confidence"]

    def summarise(b: dict[str, int]) -> dict[str, Any]:
        n = b["n"] or 1
        return {
            "examples": b["n"], "missing_outputs": b["missing_output"],
            "json_validity_strict": round(b["json_strict"] / n, 4),
            "json_validity_lenient": round(b["json_lenient"] / n, 4),
            "schema_validity": round(b["schema_valid"] / n, 4),
            "relationship_micro": _prf(b["rel_tp"], b["rel_fp"], b["rel_fn"]),
            "relationship_pair_label_accuracy": round(b["pairs_label_correct"] / b["gold_pairs"], 4) if b["gold_pairs"] else None,
            "claim_extraction": _prf(b["claim_tp"], b["claim_fp"], b["claim_fn"]),
            "evidence_attribution_accuracy": round(b["gold_claims_set_matched"] / b["gold_claims"], 4) if b["gold_claims"] else None,
            "evidence_attribution_precision": round(b["pred_claims_set_matched"] / b["pred_claims"], 4) if b["pred_claims"] else None,
            "evidence_status_accuracy_on_matched": round(b["status_correct_on_matched"] / b["gold_claims_set_matched"], 4) if b["gold_claims_set_matched"] else None,
            "unsupported_claim_rate": round(b["unsupported_claims"] / b["pred_claims_for_support"], 4) if b["pred_claims_for_support"] else None,
            "hallucinated_id_rate": round(b["ids_hallucinated"] / b["ids_referenced"], 4) if b["ids_referenced"] else None,
            "contradiction_detection_example": _prf(b["con_ex_tp"], b["con_ex_fp"], b["con_ex_fn"]),
            "contradiction_pairs": _prf(b["con_pair_tp"], b["con_pair_fp"], b["con_pair_fn"]),
            "overall_confidence_accuracy": round(b["conf_correct"] / n, 4),
        }

    labels = {l: _prf(v["tp"], v["fp"], v["fn"]) for l, v in per_label.items()}
    present = [l for l, v in per_label.items() if v["tp"] + v["fn"] > 0]
    macro = round(sum(labels[l]["f1"] for l in present) / len(present), 4) if present else None
    return {"overall": {**summarise(tot), "relationship_macro_f1": macro, "relationship_per_label": labels,
                        "macro_f1_labels": present},
            "by_category": {c: summarise(b) for c, b in sorted(by_cat.items())}}


def gold_as_outputs(rows: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Upper-bound sanity input: the gold completion as the model output."""
    return {r["example_id"]: r["completion"] for r in rows}
