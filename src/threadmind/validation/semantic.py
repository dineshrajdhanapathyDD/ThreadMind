"""Semantic checks that go beyond schema and grounding.

S1 disputed_without_disagreement  A 'disputed' claim must cite at least two records that
                                  disagree: a pair listed in `contradictions` or linked by a
                                  'contradicts' relationship.
S2 direction_mismatch             A claim of the form "X outperformed / did not outperform Y ...
                                  (a vs b)" must agree with a and b given whether higher is better
                                  for the topic's metric (needs topic_key).
S3 supported_by_non_results       A 'supported' claim must cite at least one record with results
                                  (experimental or observational design).
S4 relationship_source_has_no_results  'supports'/'replicates'/'contradicts' must come from a
                                  record with results.
S5 (adapted rows) label_changed_vs_seed  For record pairs the seed labels, the adapted label must
                                  match (allowed: supports<->replicates).
S6 (adapted rows) status_changed_vs_seed For claims citing exactly one record, the status must
                                  match the seed's claim(s) on that record.
S7 (adapted rows) confidence_changed_vs_seed  warning only.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from threadmind.dataset.topics import TRAIN_TOPICS
from threadmind.dataset.topics_v2 import TRAIN_TOPICS_V2

from threadmind.dataset.benchmark_topics import BENCH_TOPICS  # noqa: E402

TOPIC_BY_KEY = {t.key: t for t in TRAIN_TOPICS + TRAIN_TOPICS_V2 + BENCH_TOPICS}
RESULT_DESIGNS = {"experimental", "observational"}
DIRECTION_RE = re.compile(r"\b(outperformed|did not outperform)\b.*\((-?[\d.,]+)\D{0,12}? vs (-?[\d.,]+)", re.I)
EQUIVALENT = {frozenset({"supports", "replicates"})}


@dataclass
class SemIssue:
    example_id: str
    level: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return self.__dict__.copy()


def _num(s: str) -> float:
    return float(s.replace(",", "").rstrip("."))


def semantic_check(row: dict[str, Any], seed_row: dict[str, Any] | None = None) -> list[SemIssue]:
    eid = row["example_id"]
    out: list[SemIssue] = []
    try:
        comp = json.loads(row["completion"])
    except (json.JSONDecodeError, TypeError):
        return [SemIssue(eid, "error", "unparseable", "completion is not JSON")]
    recs = {r["id"]: r for r in row.get("records", [])}

    disagree: set[frozenset[str]] = set()
    for c in comp.get("contradictions", []):
        for a, b in combinations(c.get("source_ids", []), 2):
            disagree.add(frozenset({a, b}))
    for r in comp.get("relationships", []):
        if r.get("relationship") == "contradicts":
            disagree.add(frozenset({r["source_id"], r["target_id"]}))

    topic = TOPIC_BY_KEY.get(row.get("topic_key") or "")
    for i, c in enumerate(comp.get("main_claims", [])):
        ids, status, text = c.get("source_ids", []), c.get("evidence_status"), c.get("claim", "")
        if status == "disputed" and not any(frozenset(p) in disagree for p in combinations(ids, 2)):
            out.append(SemIssue(eid, "error", "disputed_without_disagreement",
                                f"main_claims[{i}] is disputed but its records {ids} are not shown to disagree"))
        designs = {recs[s]["study_design"] for s in ids if s in recs}
        if status == "supported" and designs and "unspecified" not in designs and not designs & RESULT_DESIGNS:
            out.append(SemIssue(eid, "error", "supported_by_non_results",
                                f"main_claims[{i}] is supported but cites only {sorted(designs)}"))
        m = DIRECTION_RE.search(text)
        if m and topic:
            a, b = _num(m.group(2)), _num(m.group(3))
            better = a > b if topic.higher_better else a < b
            says_better = m.group(1).lower() == "outperformed"
            if better != says_better:
                out.append(SemIssue(eid, "error", "direction_mismatch",
                                    f"main_claims[{i}] says '{m.group(1)}' but numbers are {a} vs {b} "
                                    f"(higher is {'better' if topic.higher_better else 'worse'})"))
    for i, r in enumerate(comp.get("relationships", [])):
        if r.get("relationship") in ("supports", "replicates", "contradicts"):
            d = recs.get(r["source_id"], {}).get("study_design")
            if d and d != "unspecified" and d not in RESULT_DESIGNS:
                out.append(SemIssue(eid, "error", "relationship_source_has_no_results",
                                    f"relationships[{i}] '{r['relationship']}' from {r['source_id']} ({d})"))

    if seed_row is not None:
        seed = json.loads(seed_row["completion"])
        seed_pairs: dict[frozenset[str], set[str]] = {}
        for r in seed["relationships"]:
            seed_pairs.setdefault(frozenset({r["source_id"], r["target_id"]}), set()).add(r["relationship"])
        for i, r in enumerate(comp.get("relationships", [])):
            pair = frozenset({r["source_id"], r["target_id"]})
            if pair in seed_pairs:
                lab = r["relationship"]
                ok = lab in seed_pairs[pair] or any(frozenset({lab, s}) in EQUIVALENT for s in seed_pairs[pair])
                if not ok:
                    out.append(SemIssue(eid, "error", "label_changed_vs_seed",
                                        f"relationships[{i}] {sorted(pair)} is '{lab}', seed says {sorted(seed_pairs[pair])}"))
            else:
                out.append(SemIssue(eid, "warning", "new_relationship_vs_seed",
                                    f"relationships[{i}] adds {sorted(pair)} '{r['relationship']}' not in the seed"))
        seed_status: dict[str, set[str]] = {}
        for c in seed["main_claims"]:
            if len(c["source_ids"]) == 1:
                seed_status.setdefault(c["source_ids"][0], set()).add(c["evidence_status"])
        for i, c in enumerate(comp.get("main_claims", [])):
            if len(c.get("source_ids", [])) == 1 and c["source_ids"][0] in seed_status:
                if c["evidence_status"] not in seed_status[c["source_ids"][0]]:
                    out.append(SemIssue(eid, "error", "status_changed_vs_seed",
                                        f"main_claims[{i}] on {c['source_ids'][0]} is '{c['evidence_status']}', "
                                        f"seed says {sorted(seed_status[c['source_ids'][0]])}"))
        if comp.get("overall_confidence") != seed["overall_confidence"]:
            out.append(SemIssue(eid, "warning", "confidence_changed_vs_seed",
                                f"overall_confidence '{comp.get('overall_confidence')}' vs seed '{seed['overall_confidence']}'"))
    return out
