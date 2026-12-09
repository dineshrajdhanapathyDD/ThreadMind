"""Remaining-error analysis for the 200-example stage (local, read-only, no model calls).

  python scripts/analyze_remaining_errors.py

Reads the frozen benchmark, train v1, recorded outputs and reports/eval/paired_full.json.
Writes reports/eval/remaining_errors_full.json. Does not modify any input file.
Record roles are taken from the GOLD relationships (contradicts / follow_up / critiques edges),
so no heuristic text matching decides which record is the original or the replication.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Any

from _common import ROOT

from threadmind.adaption_workflow import file_sha256, now
from threadmind.constants import RELATIONSHIP_LABELS
from threadmind.evaluation.metrics import parse_output

BENCH = ROOT / "data/benchmarks/threadmind_bench_v1.jsonl"
TRAIN = ROOT / "data/training/threadmind_train_v1.jsonl"
PAIRED = ROOT / "reports/eval/paired_full.json"
OUTS = {lab: ROOT / f"reports/eval/{lab}_full_outputs.jsonl" for lab in ("baseline", "threadmind")}
OUT = ROOT / "reports/eval/remaining_errors_full.json"


def load(p) -> list[dict[str, Any]]:
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def gold(r: dict) -> dict:
    return json.loads(r["completion"])


def opening(text: str, n: int = 4) -> str:
    return " ".join(text.split()[:n])


def single_status(g: dict) -> dict[str, str]:
    return {c["source_ids"][0]: c["evidence_status"] for c in g["main_claims"] if len(c["source_ids"]) == 1}


def critique_targets(g: dict) -> set[str]:
    return {x["target_id"] for x in g["relationships"] if x["relationship"] == "critiques"}


# ------------------------------------------------------------------ A. failed replication
def failed_rep_profile(r: dict) -> dict[str, Any] | None:
    g = gold(r)
    con = [x for x in g["relationships"] if x["relationship"] == "contradicts"]
    if not con:
        return None
    rep, orig = con[0]["source_id"], con[0]["target_id"]
    crit = critique_targets(g)
    target = "none" if not crit else "original" if orig in crit else "replication" if rep in crit else "other"
    st = single_status(g)
    recs = {x["id"]: x for x in r["records"]}
    return {"original": orig, "replication": rep, "critique_target": target,
            "gold_original": st.get(orig), "gold_replication": st.get(rep),
            "replication_opening": opening(recs[rep]["text"]),
            "critique_opening": next((opening(recs[x["source_id"]]["text"]) for x in g["relationships"]
                                      if x["relationship"] == "critiques"), None)}


def classify_status(prof: dict, errs: list[dict]) -> str:
    e = {(x["source_ids"][0], x["gold"], x["pred"]) for x in errs if len(x["source_ids"]) == 1}
    o, rp = prof["original"], prof["replication"]
    lowered_orig = any(s == o and gd == "supported" and pd == "uncertain" for s, gd, pd in e)
    raised_rep = any(s == rp and gd == "uncertain" and pd == "supported" for s, gd, pd in e)
    if lowered_orig and raised_rep:
        return "full_swap"
    if lowered_orig:
        return "original_lowered"
    if raised_rep:
        return "replication_raised"
    return "other_error" if errs else "correct"


def section_a(bench, train, pe) -> dict[str, Any]:
    rows = []
    for r in bench:
        if r.get("scenario_variant") != "failed_replication":
            continue
        p = failed_rep_profile(r)
        tm = pe[r["example_id"]]["threadmind"]["status_errors"]
        bl = pe[r["example_id"]]["baseline"]["status_errors"]
        rows.append({"example_id": r["example_id"], **p, "threadmind_status_errors": tm,
                     "threadmind_outcome": classify_status(p, tm), "baseline_status_error_count": len(bl)})
    by_target = Counter((x["critique_target"], x["threadmind_outcome"]) for x in rows)
    train_rows = [failed_rep_profile(r) for r in train if r.get("scenario_variant") == "failed_replication"]
    train_rows = [x for x in train_rows if x]
    return {
        "benchmark_examples": len(rows),
        "examples_with_threadmind_status_errors": sum(bool(x["threadmind_status_errors"]) for x in rows),
        "threadmind_status_errors": sum(len(x["threadmind_status_errors"]) for x in rows),
        "examples_with_baseline_status_errors": sum(x["baseline_status_error_count"] > 0 for x in rows),
        "outcome_by_critique_target": {f"{t}|{o}": n for (t, o), n in sorted(by_target.items())},
        "benchmark_profile": dict(Counter(f"critique={x['critique_target']}|orig={x['gold_original']}|rep={x['gold_replication']}"
                                          for x in rows)),
        "train_v1_profile": dict(Counter(f"critique={x['critique_target']}|orig={x['gold_original']}|rep={x['gold_replication']}"
                                         for x in train_rows)),
        "train_v1_examples": len(train_rows),
        "replication_openings": {"train_v1": dict(Counter(x["replication_opening"] for x in train_rows)),
                                 "benchmark": dict(Counter(x["replication_opening"] for x in rows))},
        "critique_openings": {"train_v1": dict(Counter(x["critique_opening"] for x in train_rows if x["critique_opening"])),
                              "benchmark": dict(Counter(x["critique_opening"] for x in rows if x["critique_opening"]))},
        "examples": rows,
    }


# ------------------------------------------------------------------ B. relationship classification
def section_b(bench, train, pe, outs) -> dict[str, Any]:
    benchd = {r["example_id"]: r for r in bench}
    fu_as_contra, invalid = [], []
    for eid, v in pe.items():
        t = v["threadmind"]
        miss = {(tuple(p), lab) for p, lab in t["rel_missing"]}
        extra = {(tuple(p), lab) for p, lab in t["rel_extra"]}
        for p, lab in miss:
            if lab == "follow_up" and (p, "contradicts") in extra:
                g = gold(benchd[eid])
                in_contra = any(set(c["source_ids"]) == set(p) for c in g["contradictions"])
                recs = {x["id"]: x for x in benchd[eid]["records"]}
                fu = next(x["source_id"] for x in g["relationships"] if x["relationship"] == "follow_up")
                fu_as_contra.append({"example_id": eid, "category": v["category"], "variant": v.get("scenario_variant"),
                                     "pair": list(p), "gold_pair_also_in_contradictions": in_contra,
                                     "follow_up_opening": opening(recs[fu]["text"], 6)})
        obj, _ = parse_output(outs["threadmind"][eid]["output"])
        for rel in (obj or {}).get("relationships", []) or []:
            lab = rel.get("relationship")
            if lab not in RELATIONSHIP_LABELS:
                recs = {x["id"]: x for x in benchd[eid]["records"]}
                src = recs.get(rel.get("source_id"), {}).get("text", "")
                invalid.append({"example_id": eid, "category": v["category"], "label": lab,
                                "pair": [rel.get("source_id"), rel.get("target_id")], "source_record_opening": opening(src, 6)})

    def contra_pair_labels(rows):
        c = Counter()
        for r in rows:
            if r["category"] != "limitations_follow_up":
                continue
            g = gold(r)
            cs = {frozenset(x["source_ids"]) for x in g["contradictions"] if len(x["source_ids"]) == 2}
            for x in g["relationships"]:
                if frozenset((x["source_id"], x["target_id"])) in cs:
                    c[x["relationship"]] += 1
        return dict(c)

    def fu_openings(rows):
        c = Counter()
        for r in rows:
            g, recs = gold(r), {x["id"]: x for x in r["records"]}
            for x in g["relationships"]:
                if x["relationship"] == "follow_up":
                    c[opening(recs[x["source_id"]]["text"])] += 1
        return dict(c)

    train_labels = Counter(x["relationship"] for r in train for x in gold(r)["relationships"])
    return {
        "follow_up_predicted_as_contradicts": fu_as_contra,
        "invalid_labels": invalid,
        "gold_label_for_follow_up_pairs_that_also_contradict": {"train_v1": contra_pair_labels(train),
                                                                 "benchmark": contra_pair_labels(bench)},
        "follow_up_openings": {"train_v1": fu_openings(train), "benchmark": fu_openings(bench)},
        "train_v1_relationship_label_counts": dict(train_labels),
        "train_v1_labels_outside_schema": sorted(set(train_labels) - set(RELATIONSHIP_LABELS)),
    }


# ------------------------------------------------------------------ C. regressions and caveat status
def error_score(x: dict) -> int:
    return (len(x["rel_missing"]) + len(x["rel_extra"]) + len(x["claim_sets_missing"]) + len(x["claim_sets_extra"])
            + len(x["status_errors"]) + (1 if x["schema_errors"] else 0) + len(x["invalid_ids"]) + x["unsupported_claims"])


def section_c(bench, train, pe, outs) -> dict[str, Any]:
    benchd = {r["example_id"]: r for r in bench}
    regs = []
    for eid, v in pe.items():
        b, t = error_score(v["baseline"]), error_score(v["threadmind"])
        if t > b:
            r, g = benchd[eid], gold(benchd[eid])
            pred = {}
            for lab in ("baseline", "threadmind"):
                o, _ = parse_output(outs[lab][eid]["output"])
                o = o or {}
                pred[lab] = {"claims": [[c.get("source_ids"), c.get("evidence_status")] for c in o.get("main_claims", []) or []],
                             "relationships": [[x.get("source_id"), x.get("target_id"), x.get("relationship")]
                                               for x in o.get("relationships", []) or []]}
            regs.append({"example_id": eid, "category": v["category"], "variant": v.get("scenario_variant"),
                         "baseline_error_score": b, "threadmind_error_score": t,
                         "records": [{"id": x["id"], "record_type": x["record_type"], "year": x["year"], "text": x["text"]}
                                     for x in r["records"]],
                         "gold": {"claims": [[c["source_ids"], c["evidence_status"]] for c in g["main_claims"]],
                                  "relationships": [[x["source_id"], x["target_id"], x["relationship"]] for x in g["relationships"]],
                                  "contradictions": [x["source_ids"] for x in g["contradictions"]]},
                         "predictions": pred, "threadmind_diff": {k: v["threadmind"][k] for k in
                                                                  ("status_errors", "rel_missing", "rel_extra", "claim_sets_missing")}})

    def primary_status(rows):
        """limitations_follow_up: gold status of the record the follow-up responds to."""
        c = Counter()
        for r in rows:
            if r["category"] != "limitations_follow_up":
                continue
            g = gold(r)
            fu = [x for x in g["relationships"] if x["relationship"] == "follow_up"]
            if not fu:
                continue
            p = fu[0]["target_id"]
            c[f"{r.get('scenario_variant')}|{'critiqued' if p in critique_targets(g) else 'not_critiqued'}|{single_status(g).get(p)}"] += 1
        return dict(c)

    # stated-caveat, not critiqued, gold supported -> how often did ThreadMind lower it?
    lowered = []
    for r in bench:
        if r["category"] != "limitations_follow_up":
            continue
        g = gold(r)
        fu = [x for x in g["relationships"] if x["relationship"] == "follow_up"]
        if not fu:
            continue
        p = fu[0]["target_id"]
        if p in critique_targets(g) or single_status(g).get(p) != "supported":
            continue
        errs = [e for e in pe[r["example_id"]]["threadmind"]["status_errors"]
                if e["source_ids"] == [p] and e["pred"] == "uncertain"]
        berrs = [e for e in pe[r["example_id"]]["baseline"]["status_errors"]
                 if e["source_ids"] == [p] and e["pred"] != "supported"]
        lowered.append({"example_id": r["example_id"], "variant": r.get("scenario_variant"), "lowered": bool(errs),
                        "baseline_lowered": bool(berrs)})
    return {"regressions": regs,
            "limitations_primary_status_rule": {"train_v1": primary_status(train), "benchmark": primary_status(bench)},
            "caveat_not_critiqued_gold_supported": {"examples": len(lowered),
                                                    "threadmind_lowered_to_uncertain": sum(x["lowered"] for x in lowered),
                                                    "baseline_lowered": sum(x["baseline_lowered"] for x in lowered),
                                                    "example_ids_lowered": [x["example_id"] for x in lowered if x["lowered"]],
                                                    "by_variant": dict(Counter(f"{x['variant']}|{'lowered' if x['lowered'] else 'kept'}"
                                                                               for x in lowered))}}


def status_error_summary(pe) -> dict[str, Any]:
    by_var, direction = Counter(), Counter()
    for v in pe.values():
        for e in v["threadmind"]["status_errors"]:
            by_var[f"{v['category']}|{v.get('scenario_variant')}"] += 1
            direction[f"{e['gold']}->{e['pred']}"] += 1
    return {"total": sum(by_var.values()), "by_variant": dict(by_var.most_common()), "direction": dict(direction.most_common())}


def main() -> int:
    bench, train = load(BENCH), load(TRAIN)
    paired = json.loads(PAIRED.read_text(encoding="utf-8"))
    pe = paired["per_example"]
    outs = {lab: {o["example_id"]: o for o in load(p)} for lab, p in OUTS.items()}
    report = {
        "generated_at": now(), "stage": "full", "examples": len(pe),
        "inputs": {"benchmark_sha256": file_sha256(BENCH), "train_v1_sha256": file_sha256(TRAIN),
                   "paired_full_sha256": file_sha256(PAIRED),
                   **{f"{lab}_outputs_sha256": file_sha256(p) for lab, p in OUTS.items()}},
        "gold_status_rule": "single-source claim is 'uncertain' if its record has <=2 runs or is the target of a critique; "
                            "otherwise 'supported' (generator_v2.build_completion, shared by the benchmark generator)",
        "status_errors": status_error_summary(pe),
        "A_failed_replication": section_a(bench, train, pe),
        "B_relationship_classification": section_b(bench, train, pe, outs),
        "C_regressions_and_caveats": section_c(bench, train, pe, outs),
        "note": "Synthetic benchmark. Hypotheses about causes are not proven by this analysis.",
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    a, b, c = report["A_failed_replication"], report["B_relationship_classification"], report["C_regressions_and_caveats"]
    print(json.dumps({"status_errors": report["status_errors"],
                      "A": {k: a[k] for k in ("benchmark_examples", "examples_with_threadmind_status_errors",
                                              "threadmind_status_errors", "examples_with_baseline_status_errors",
                                              "outcome_by_critique_target", "train_v1_profile", "benchmark_profile")},
                      "B": {"follow_up_as_contradicts": [(x["example_id"], x["gold_pair_also_in_contradictions"]) for x in b["follow_up_predicted_as_contradicts"]],
                            "invalid": [(x["example_id"], x["label"], x["source_record_opening"]) for x in b["invalid_labels"]],
                            "gold_follow_up_contra_pairs": b["gold_label_for_follow_up_pairs_that_also_contradict"],
                            "outside_schema_in_train": b["train_v1_labels_outside_schema"]},
                      "C": {"regressions": [(x["example_id"], x["baseline_error_score"], x["threadmind_error_score"]) for x in c["regressions"]],
                            "caveat": c["caveat_not_critiqued_gold_supported"]}}, indent=1))
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
