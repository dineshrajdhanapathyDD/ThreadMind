"""Seeded generator for SYNTHETIC ThreadMind examples.

Each example is built from one invented scenario. Record texts and the expected
completion are rendered from the same scenario facts, so every number and label in
the completion traces back to a supplied record. Nothing refers to real publications.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from typing import Any

from threadmind.constants import CATEGORIES, DOMAINS
from threadmind.dataset.prompting import render_prompt
from threadmind.dataset.topics import TRAIN_TOPICS, Topic, topics_by_domain

DATASET_NAME = "ThreadMind-Research-100"
DATASET_VERSION = "threadmind-research-100-v0.1"


# --------------------------------------------------------------------------- helpers
def fmt(t: Topic, x: float) -> str:
    """Format a metric value with precision suited to its scale."""
    if abs(t.base) < 2 and abs(t.gain) < 2:
        return f"{x:.2f}"
    if abs(t.base) >= 100 or abs(t.gain) >= 100:
        return f"{x:.0f}"
    return f"{x:.1f}"


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def improved(t: Topic, v: float, b: float) -> bool:
    return v > b if t.higher_better else v < b


@dataclass
class Draft:
    role: str
    record_type: str
    design: str                       # experimental | observational | discussion | citation | report_without_results
    year: int
    title: str
    text: str                         # may contain <<role>> placeholders
    facts: dict[str, Any] = field(default_factory=dict)
    id: str = ""


@dataclass
class Scenario:
    topic: Topic
    category: str
    rng: random.Random
    drafts: list[Draft] = field(default_factory=list)
    variant: str = ""

    def by_role(self, role: str) -> Draft | None:
        return next((d for d in self.drafts if d.role == role), None)


# ------------------------------------------------------------------ record builders
def _measure(sc: Scenario, *, improve: bool = True, scale: float = 1.0) -> tuple[float, float]:
    t, rng = sc.topic, sc.rng
    b = t.base * (1 + rng.uniform(-0.04, 0.04)) if t.base else 0.0
    g = t.gain * rng.uniform(0.6, 1.3) * scale
    if not improve:
        g = -t.gain * rng.uniform(0.0, 0.5)
    v = b + g if t.higher_better else b - g
    if not t.higher_better and v < 0:
        v = abs(b) * 0.1
    # make sure the rounded numbers keep the intended direction
    if improve and not improved(t, float(fmt(t, v)), float(fmt(t, b))):
        v = b + abs(t.gain) if t.higher_better else b - abs(t.gain) * 0.5
    if not improve and improved(t, float(fmt(t, v)), float(fmt(t, b))):
        v = b
    return v, b


_PRIMARY_TEMPLATES = (
    "We evaluate {method} against {baseline} for {topic} in {setting}. Measured {metric}: "
    "{v}{u} for {method} and {b}{u} for {baseline}, {runs}.",
    "This study compares {method} with {baseline} on {topic} using {setting}. Reported {metric}: "
    "{method} {v}{u}, {baseline} {b}{u} ({runs}).",
    "Using {setting}, the authors measured {metric} for {topic}. {Method} scored {v}{u}; the {baseline} "
    "reference scored {b}{u}. Results: {runs}.",
)


def _runs_phrase(n: int) -> str:
    return "from a single run" if n == 1 else f"averaged over {n} runs"


def primary(sc: Scenario, year: int, *, runs: int | None = None, limitation: str | None = None) -> Draft:
    t, rng = sc.topic, sc.rng
    n = runs if runs is not None else rng.choice([3, 5, 10])
    v, b = _measure(sc)
    text = rng.choice(_PRIMARY_TEMPLATES).format(
        method=t.method, Method=cap(t.method), baseline=t.baseline, topic=t.topic, setting=t.setting_a,
        metric=t.metric, v=fmt(t, v), b=fmt(t, b), u=t.unit, runs=_runs_phrase(n))
    lim_text = None
    if limitation == "single_setting":
        lim_text = f"the evaluation covered only {t.setting_a}"
    elif limitation == "few_runs":
        lim_text = f"results are averaged over only {n} runs"
    if lim_text:
        text += f" The authors note a limitation: {lim_text}."
    title = rng.choice([
        f"Synthetic study: {t.method} versus {t.baseline} for {t.topic}",
        f"Synthetic study: evaluating {t.method} in {t.setting_a}",
    ])
    return Draft("primary", "experimental_report" if rng.random() < 0.5 else "paper_abstract", "experimental",
                 year, title, text, {"v": v, "b": b, "n": n, "setting": t.setting_a, "limitation": lim_text})


def replication(sc: Scenario, year: int, *, explicit_ref: bool = True) -> Draft:
    t, rng = sc.topic, sc.rng
    v, b = _measure(sc, scale=0.9)
    n = rng.choice([3, 5, 10])
    lead = "Repeating the protocol of <<primary>>" if explicit_ref else f"Repeating the original protocol for {t.method}"
    text = (f"{lead} in {t.setting_b}, this study measured {t.metric}: {fmt(t, v)}{t.unit} for {t.method} "
            f"and {fmt(t, b)}{t.unit} for {t.baseline} over {n} runs.")
    return Draft("replication", "follow_up_study", "experimental", year,
                 f"Synthetic replication: {t.method} in {t.setting_b}", text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_b})


def support(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    v, b = _measure(sc, scale=0.8)
    n = rng.choice([3, 5])
    text = (f"Using a different evaluation protocol in {t.setting_b}, this study also finds {t.method} ahead of "
            f"{t.baseline} on {t.metric} ({fmt(t, v)}{t.unit} vs {fmt(t, b)}{t.unit}, {n} runs).")
    return Draft("support", "paper_abstract", "experimental", year,
                 f"Synthetic study: an independent test of {t.method}", text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_b})


def contra(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    v, b = _measure(sc, improve=False)
    n = rng.choice([3, 5, 10])
    text = rng.choice([
        f"In {t.setting_b}, {t.method} did not outperform {t.baseline}: {t.metric} was {fmt(t, v)}{t.unit} "
        f"versus {fmt(t, b)}{t.unit} over {n} runs.",
        f"This study tests {t.method} in {t.setting_b} and reports {t.metric}: {fmt(t, v)}{t.unit} for {t.method}, against "
        f"{fmt(t, b)}{t.unit} for {t.baseline} ({n} runs). No advantage for {t.method} was observed.",
    ])
    return Draft("contra", "experimental_report", "experimental", year,
                 f"Synthetic study: {t.method} in {t.setting_b}", text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_b})


def extension(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    base_v = sc.by_role("primary").facts["v"]
    g = abs(t.gain) * rng.uniform(0.2, 0.6)
    v = base_v + g if t.higher_better else base_v - g
    n = rng.choice([3, 5])
    text = (f"Building on <<primary>>, this study adds {t.extension} to {t.method}. In {t.setting_a}, the "
            f"{t.metric} changed from {fmt(t, base_v)}{t.unit} without the addition to {fmt(t, v)}{t.unit} "
            f"with it ({n} runs).")
    return Draft("extension", "follow_up_study", "experimental", year,
                 f"Synthetic study: adding {t.extension} to {t.method}", text,
                 {"v": v, "b": base_v, "n": n, "setting": t.setting_a})


_CONCERNS = (
    "the {baseline} condition received less optimisation effort than {method}",
    "variance across runs was not reported",
    "the same data were used to choose settings and to report results",
)


def critique(sc: Scenario, year: int, target: str = "primary") -> Draft:
    t, rng = sc.topic, sc.rng
    concern = rng.choice(_CONCERNS).format(baseline=t.baseline, method=t.method)
    text = (f"A methodological commentary on <<{target}>> notes that {concern}. "
            f"The commentary reports no new measurements.")
    return Draft("critique", "scientific_discussion", "discussion", year,
                 f"Synthetic commentary on a {t.method} evaluation", text, {"concern": concern, "target": target})


def same_method(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = (f"This study applies {t.method} to {t.other_use}. It describes the implementation and reports "
            f"qualitative observations only; it does not evaluate {t.topic}.")
    return Draft("same_method", "paper_abstract", "report_without_results", year,
                 f"Synthetic study: {t.method} for {t.other_use}", text, {})


def unrelated(sc: Scenario, year: int, other: Topic) -> Draft:
    rng = sc.rng
    v = other.base + (other.gain if other.higher_better else -other.gain) * rng.uniform(0.6, 1.2)
    text = (f"This study evaluates {other.method} for {other.topic} in {other.setting_a}, reporting "
            f"{other.metric} of {fmt(other, v)}{other.unit}.")
    return Draft("unrelated", "paper_abstract", "experimental", year,
                 f"Synthetic study: {other.topic}", text, {"other": other})


def citation(sc: Scenario, year: int, target: str = "primary", causal_reading: bool = False) -> Draft:
    t = sc.topic
    if causal_reading:
        text = (f"This review cites <<{target}>> as evidence that {t.corr_x} drives {t.corr_y}. "
                f"It reports no data of its own.")
    else:
        text = (f"This record cites <<{target}>> as background on {t.topic} but reports no results of its own.")
    return Draft("citation", "citation_note", "citation", year,
                 f"Synthetic citation note on {t.topic}", text, {"target": target, "causal_reading": causal_reading})


def preprint(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = (f"A preprint announces that {t.method} improves {t.metric} in {t.setting_b}, but it does not report "
            f"numerical results or the number of runs.")
    return Draft("preprint", "preprint_announcement", "report_without_results", year,
                 f"Synthetic preprint announcement on {t.method}", text, {})


def discussion(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = (f"In a discussion thread, a contributor suggests that {t.method} may also help with {t.other_use}, "
            f"but presents no data.")
    return Draft("discussion", "scientific_discussion", "discussion", year,
                 f"Synthetic discussion on {t.method}", text, {})


def correlational(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    r = rng.choice([-1, 1]) * rng.uniform(0.25, 0.65)
    sites = rng.choice([18, 24, 36, 48, 60])
    direction = "higher" if r > 0 else "lower"
    text = (f"An observational analysis of {t.setting_b} found that higher {t.corr_x} was associated with "
            f"{direction} {t.corr_y} (Pearson r = {r:.2f}, {sites} sites). No intervention was performed.")
    return Draft("correlational", "paper_abstract", "observational", year,
                 f"Synthetic observational analysis of {t.corr_x} and {t.corr_y}", text,
                 {"r": r, "direction": direction, "sites": sites})


def followup(sc: Scenario, year: int, limitation_kind: str) -> Draft:
    t, rng = sc.topic, sc.rng
    holds = rng.random() < 0.75
    v, b = _measure(sc, improve=holds, scale=0.85)
    if limitation_kind == "single_setting":
        setting, n = t.setting_b, rng.choice([3, 5, 10])
        action = f"evaluates {t.method} in {t.setting_b}"
    else:
        setting, n = t.setting_a, 10
        action = f"repeats the evaluation in {t.setting_a} with 10 runs"
    outcome = "" if holds else f" No advantage for {t.method} was observed."
    text = (f"To address the limitation reported in <<primary>>, this follow-up study {action}. "
            f"Measured {t.metric}: {fmt(t, v)}{t.unit} for {t.method} versus {fmt(t, b)}{t.unit} for "
            f"{t.baseline} ({n} runs).{outcome}")
    return Draft("followup", "follow_up_study", "experimental", year,
                 f"Synthetic follow-up study on {t.method}", text,
                 {"v": v, "b": b, "n": n, "setting": setting, "holds": holds})


# ------------------------------------------------------------------ scenario recipes
def _other_topic(sc: Scenario) -> Topic:
    pool = [x for x in TRAIN_TOPICS if x.domain != sc.topic.domain]
    return sc.rng.choice(pool)


def build_records(sc: Scenario) -> None:
    rng, y0 = sc.rng, sc.rng.randint(2011, 2019)
    d = sc.drafts
    cat = sc.category
    if cat == "relationship_linking":
        d.append(primary(sc, y0))
        pool = ["replication", "support", "extension", "critique", "same_method", "citation"]
        picks = rng.sample(pool, rng.choice([3, 4]))
        for i, role in enumerate(picks):
            yr = y0 + 1 + i
            d.append({
                "replication": lambda: replication(sc, yr, explicit_ref=rng.random() < 0.6),
                "support": lambda: support(sc, yr),
                "extension": lambda: extension(sc, yr),
                "critique": lambda: critique(sc, yr),
                "same_method": lambda: same_method(sc, yr),
                "citation": lambda: citation(sc, yr),
            }[role]())
        d.append(unrelated(sc, rng.randint(2011, 2023), _other_topic(sc)))
    elif cat == "claim_evidence_extraction":
        d.append(primary(sc, y0, runs=rng.choice([1, 3, 5, 10])))
        extra = rng.sample(["replication", "support", "extension", "discussion"], rng.choice([2, 3]))
        for i, role in enumerate(extra):
            yr = y0 + 1 + i
            d.append({"replication": lambda: replication(sc, yr), "support": lambda: support(sc, yr),
                      "extension": lambda: extension(sc, yr), "discussion": lambda: discussion(sc, yr)}[role]())
    elif cat == "conflicting_findings":
        d.append(primary(sc, y0))
        d.append(contra(sc, y0 + rng.randint(1, 3)))
        extras = rng.sample(["critique", "replication", "unrelated"], rng.choice([1, 2]))
        for role in extras:
            yr = y0 + rng.randint(1, 4)
            if role == "critique":
                d.append(critique(sc, yr, target=rng.choice(["primary", "contra"])))
            elif role == "replication":
                rep = replication(sc, yr)
                # replication of the primary in its own setting keeps the conflict between settings
                rep.text = rep.text.replace(sc.topic.setting_b, sc.topic.setting_a)
                rep.title = rep.title.replace(sc.topic.setting_b, sc.topic.setting_a)
                rep.facts["setting"] = sc.topic.setting_a
                d.append(rep)
            else:
                d.append(unrelated(sc, yr, _other_topic(sc)))
    elif cat == "limitations_follow_up":
        kind = rng.choice(["single_setting", "few_runs"])
        d.append(primary(sc, y0, runs=2 if kind == "few_runs" else None, limitation=kind))
        d.append(followup(sc, y0 + rng.randint(1, 3), kind))
        sc.variant = kind
        extras = rng.sample(["extension", "critique", "citation"], rng.choice([1, 2]))
        for role in extras:
            yr = y0 + rng.randint(2, 5)
            d.append({"extension": lambda: extension(sc, yr), "critique": lambda: critique(sc, yr),
                      "citation": lambda: citation(sc, yr)}[role]())
    elif cat == "missing_evidence_uncertainty":
        if rng.random() < 0.5:
            sc.variant = "correlation"
            d.append(correlational(sc, y0))
            d.append(citation(sc, y0 + rng.randint(1, 3), target="correlational", causal_reading=True))
            for role in rng.sample(["discussion", "unrelated"], rng.choice([1, 2])):
                if role == "discussion":
                    d.append(discussion(sc, y0 + rng.randint(1, 4)))
                else:
                    d.append(unrelated(sc, rng.randint(2011, 2023), _other_topic(sc)))
        else:
            sc.variant = "unreported"
            d.append(primary(sc, y0, runs=1))
            d.append(preprint(sc, y0 + rng.randint(1, 3)))
            d.append(citation(sc, y0 + rng.randint(1, 4)))
            if rng.random() < 0.6:
                d.append(discussion(sc, y0 + rng.randint(1, 4)))
    else:
        raise ValueError(f"unknown category {cat}")


def assign_ids(sc: Scenario) -> dict[str, str]:
    sc.rng.shuffle(sc.drafts)
    ids: dict[str, str] = {}
    for i, dr in enumerate(sc.drafts, start=1):
        dr.id = f"P{i:03d}"
        ids[dr.role] = dr.id
    for dr in sc.drafts:
        for role, rid in ids.items():
            dr.text = dr.text.replace(f"<<{role}>>", rid)
    return ids


# ------------------------------------------------------------------ completion builder
def _exp_claim(t: Topic, dr: Draft, status: str) -> dict[str, Any]:
    v, b, setting = dr.facts["v"], dr.facts["b"], dr.facts["setting"]
    if dr.role == "extension":
        word = "higher" if v > b else "lower"
        claim = (f"Adding {t.extension} to {t.method} gave a {word} {t.metric} in {setting} "
                 f"({fmt(t, v)}{t.unit} vs {fmt(t, b)}{t.unit})")
    else:
        verb = "outperformed" if improved(t, v, b) else "did not outperform"
        claim = (f"{cap(t.method)} {verb} {t.baseline} on {t.metric} in {setting} "
                 f"({fmt(t, v)}{t.unit} vs {fmt(t, b)}{t.unit})")
    return {"claim": claim, "source_ids": [dr.id], "evidence_status": status}


def build_completion(sc: Scenario, ids: dict[str, str]) -> dict[str, Any]:
    t = sc.topic
    R = {dr.role: dr for dr in sc.drafts}
    claims: list[dict[str, Any]] = []
    rels: list[dict[str, Any]] = []
    limitations: list[dict[str, Any]] = []
    contradictions: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    critiqued = {R["critique"].facts["target"]} if "critique" in R else set()

    # ---- claims from measured records
    for role in ("primary", "replication", "support", "contra", "extension", "followup"):
        dr = R.get(role)
        if not dr:
            continue
        status = "supported"
        if dr.facts.get("n", 3) <= 2 or role in critiqued:
            status = "uncertain"
        claims.append(_exp_claim(t, dr, status))

    if "correlational" in R:
        c = R["correlational"]
        claims.append({"claim": f"Higher {t.corr_x} was associated with {c.facts['direction']} {t.corr_y} in "
                                f"{t.setting_b} (r = {c.facts['r']:.2f})",
                       "source_ids": [c.id], "evidence_status": "supported"})
        claims.append({"claim": f"A causal effect of {t.corr_x} on {t.corr_y} is not established by the supplied "
                                f"records, which contain only an observational association",
                       "source_ids": [c.id, R["citation"].id], "evidence_status": "insufficient"})
    if "preprint" in R:
        claims.append({"claim": f"The announced improvement of {t.method} in {t.setting_b} has no reported "
                                f"numerical results", "source_ids": [R["preprint"].id], "evidence_status": "insufficient"})
    if "discussion" in R:
        claims.append({"claim": f"{cap(t.method)} may help with {t.other_use}; this is a suggestion without data",
                       "source_ids": [R["discussion"].id], "evidence_status": "insufficient"})

    # ---- cross-record claims
    p = R.get("primary")
    if p and "contra" in R:
        claims.append({"claim": f"Whether {t.method} outperforms {t.baseline} on {t.metric} across the tested "
                                f"settings is disputed", "source_ids": [p.id, R["contra"].id], "evidence_status": "disputed"})
    if p and "followup" in R and not R["followup"].facts["holds"]:
        claims.append({"claim": f"Whether the advantage of {t.method} holds beyond the original evaluation is disputed",
                       "source_ids": [p.id, R["followup"].id], "evidence_status": "disputed"})

    # ---- relationships (source = later/derived record, target = the record it relates to)
    def rel(src: str, tgt: str, label: str, why: str) -> None:
        rels.append({"source_id": R[src].id, "target_id": R[tgt].id, "relationship": label, "explanation": why})

    if "replication" in R:
        r = R["replication"]
        rel("replication", "primary", "replicates",
            f"{r.id} repeats the protocol of {p.id} in {r.facts['setting']} and reports a consistent result "
            f"({fmt(t, r.facts['v'])}{t.unit} vs {fmt(t, r.facts['b'])}{t.unit}).")
    if "support" in R:
        s = R["support"]
        rel("support", "primary", "supports",
            f"{s.id} uses a different evaluation protocol and also finds {t.method} ahead of {t.baseline}, "
            f"consistent with {p.id}.")
    if "contra" in R:
        c = R["contra"]
        rel("contra", "primary", "contradicts",
            f"{c.id} finds that {t.method} did not outperform {t.baseline} in {t.setting_b} "
            f"({fmt(t, c.facts['v'])}{t.unit} vs {fmt(t, c.facts['b'])}{t.unit}), conflicting with {p.id}.")
        contradictions.append({"description": f"{p.id} reports an advantage for {t.method} in {t.setting_a}, while "
                                              f"{c.id} reports no advantage in {t.setting_b}.",
                               "source_ids": [p.id, c.id]})
        unresolved.append({"question": f"What explains the different results in {t.setting_a} and {t.setting_b}? "
                                       f"No supplied record tests this.", "source_ids": [p.id, c.id]})
    if "extension" in R:
        e = R["extension"]
        rel("extension", "primary", "extends", f"{e.id} adds {t.extension} to the method evaluated in {p.id}.")
    if "critique" in R:
        k = R["critique"]
        tgt = k.facts["target"]
        rel("critique", tgt, "critiques",
            f"{k.id} raises a methodological concern about {R[tgt].id}: {k.facts['concern']}. "
            f"It reports no new measurements.")
        limitations.append({"limitation": f"{cap(k.facts['concern'])} (raised by {k.id} about {R[tgt].id})",
                            "source_ids": [k.id, R[tgt].id]})
        unresolved.append({"question": f"Does the result in {R[tgt].id} hold once the concern raised in {k.id} is "
                                       f"addressed?", "source_ids": [R[tgt].id, k.id]})
    if "same_method" in R:
        m = R["same_method"]
        rel("same_method", "primary", "uses_same_method",
            f"{m.id} applies {t.method}, the method studied in {p.id}, to {t.other_use}; it does not test the "
            f"same claim.")
    if "citation" in R:
        ci = R["citation"]
        tgt = ci.facts["target"]
        if ci.facts["causal_reading"]:
            why = (f"{ci.id} cites {R[tgt].id} as causal evidence, but {R[tgt].id} reports only an observational "
                   f"association, so the citation does not establish a causal effect.")
        else:
            why = f"{ci.id} cites {R[tgt].id} but reports no results, so the citation alone does not establish agreement."
        rel("citation", tgt, "insufficient_evidence", why)
    if "preprint" in R and p:
        pr = R["preprint"]
        rel("preprint", "primary", "insufficient_evidence",
            f"{pr.id} announces an improvement related to {p.id} but reports no numerical results.")
        unresolved.append({"question": f"What numerical results support the improvement announced in {pr.id}?",
                           "source_ids": [pr.id]})
    if "followup" in R:
        f = R["followup"]
        rel("followup", "primary", "follow_up", f"{f.id} is a follow-up study that addresses the limitation reported in {p.id}.")
        if not f.facts["holds"]:
            contradictions.append({"description": f"{p.id} reports an advantage for {t.method}, while the follow-up "
                                                  f"{f.id} observes no advantage.", "source_ids": [p.id, f.id]})
    if "unrelated" in R:
        u = R["unrelated"]
        anchor = "primary" if p else "correlational"
        rel("unrelated", anchor, "unrelated",
            f"{u.id} studies {u.facts['other'].topic}, which does not address the question in {R[anchor].id}.")

    # ---- limitations stated by the records themselves
    if p and p.facts.get("limitation"):
        limitations.insert(0, {"limitation": f"{cap(p.facts['limitation'])} (stated in {p.id})", "source_ids": [p.id]})
    if p and p.facts.get("n") == 1:
        limitations.append({"limitation": f"{p.id} reports a single run, so run-to-run variation is unknown",
                            "source_ids": [p.id]})
        unresolved.append({"question": f"Does the result in {p.id} hold over repeated runs?", "source_ids": [p.id]})
    if "correlational" in R:
        c = R["correlational"]
        limitations.append({"limitation": f"{c.id} is observational; no intervention was performed",
                            "source_ids": [c.id]})
        unresolved.append({"question": f"Would an intervention on {t.corr_x} change {t.corr_y}? No supplied record "
                                       f"reports an intervention.", "source_ids": [c.id]})
    if "discussion" in R:
        unresolved.append({"question": f"Does {t.method} help with {t.other_use}? {R['discussion'].id} proposes this "
                                       f"without data.", "source_ids": [R["discussion"].id]})
    if not unresolved:
        exp_ids = [dr.id for dr in sc.drafts if dr.design == "experimental" and dr.role != "unrelated"]
        unresolved.append({"question": "Does the result transfer beyond the settings tested in the supplied records?",
                           "source_ids": exp_ids})

    # ---- progression (chronological, unrelated records excluded)
    desc = {
        "primary": f"Initial evaluation of {t.method} against {t.baseline} in {t.setting_a}.",
        "replication": "Replication of the original protocol.",
        "support": "Independent test with a different evaluation protocol.",
        "contra": f"Test in {t.setting_b} that found no advantage.",
        "extension": f"Extension that adds {t.extension}.",
        "critique": "Methodological commentary without new measurements.",
        "same_method": f"Application of the same method to {t.other_use}.",
        "citation": "Citation without new results.",
        "preprint": "Announcement without numerical results.",
        "discussion": "Speculative discussion without data.",
        "correlational": f"Observational association between {t.corr_x} and {t.corr_y}.",
        "followup": "Follow-up study addressing the stated limitation.",
    }
    order = list(desc)
    chain = sorted((dr for dr in sc.drafts if dr.role != "unrelated"),
                   key=lambda dr: (dr.year, order.index(dr.role)))
    progression = [{"step": i, "source_id": dr.id, "description": f"{dr.year}: {desc[dr.role]}"}
                   for i, dr in enumerate(chain, start=1)]

    # ---- confidence
    if sc.category in ("missing_evidence_uncertainty", "conflicting_findings") or contradictions:
        conf = "low"
    elif ("replication" in R or "support" in R) and not critiqued and p and p.facts.get("n", 0) > 1:
        conf = "high"
    else:
        conf = "moderate"

    if sc.variant == "correlation":
        question = (f"Is {t.corr_x} related to {t.corr_y} in {t.topic}, and do the records establish a causal "
                    f"effect?")
    else:
        question = t.question

    return {
        "research_question": question,
        "main_claims": claims,
        "relationships": rels,
        "limitations": limitations,
        "contradictions": contradictions,
        "research_progression": progression,
        "unresolved_questions": unresolved,
        "overall_confidence": conf,
    }


# ------------------------------------------------------------------ public API
def make_example(category: str, topic: Topic, rng: random.Random, example_id: str,
                 split: str = "train", dataset_version: str = DATASET_VERSION) -> dict[str, Any]:
    sc = Scenario(topic=topic, category=category, rng=rng)
    build_records(sc)
    ids = assign_ids(sc)
    completion = build_completion(sc, ids)
    records = [{"id": dr.id, "record_type": dr.record_type, "year": dr.year, "title": dr.title,
                "text": dr.text, "study_design": dr.design, "synthetic": True} for dr in sc.drafts]
    prompt = render_prompt(records, rng=rng, split=split)
    return {
        "example_id": example_id,
        "dataset_version": dataset_version,
        "split": split,
        "category": category,
        "domain": topic.domain,
        "topic_key": topic.key,
        "is_synthetic": True,
        "prompt": prompt,
        "completion": json.dumps(completion, ensure_ascii=False),
        "records": records,
        "source_ids": [r["id"] for r in records],
        "relationship_labels": sorted({r["relationship"] for r in completion["relationships"]}),
        "evidence_statuses": sorted({c["evidence_status"] for c in completion["main_claims"]}),
        "validation_status": "unreviewed",
    }


def generate_seed(seed: int = 20261207, per_category: int = 20) -> list[dict[str, Any]]:
    by_domain = topics_by_domain()
    rows: list[dict[str, Any]] = []
    n = 0
    for c_idx, category in enumerate(CATEGORIES):
        for i in range(per_category):
            domain = DOMAINS[(i + c_idx) % len(DOMAINS)]
            pool = by_domain[domain]
            topic = pool[(i // len(DOMAINS) + c_idx) % len(pool)]
            rng = random.Random(f"{seed}-{category}-{i}")
            n += 1
            rows.append(make_example(category, topic, rng, f"TM-R100-{n:04d}"))
    return rows
