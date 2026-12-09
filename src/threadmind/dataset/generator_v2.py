"""Generator v2 for additional SYNTHETIC ThreadMind training examples.

v1 (generator.py) stays frozen so ThreadMind-Research-100 regenerates byte-for-byte.
v2 adds: 35 new topics, several phrasing templates per record kind, domain-appropriate
replicate wording, randomized instruction phrasing, varied explanation wording, and new
scenario variants:
  conflicting_findings:   moderator study that tests both settings; failed replication in
                          the same setting
  missing_evidence:       citation that relies on a source not among the supplied records
  limitations_follow_up:  small-sample limitation
Every number and label in a completion is derived from the same facts used to write the
records, so claims stay grounded in the cited records.
"""
from __future__ import annotations

import json
import random
from typing import Any

from threadmind.constants import CATEGORIES, DOMAINS
from threadmind.dataset.generator import Draft, Scenario, _measure, assign_ids, cap, fmt, improved
from threadmind.dataset.prompting import OUTPUT_KEYS_HINT, RULES, TRAIN_INSTRUCTIONS, render_record
from threadmind.dataset.topics import TRAIN_TOPICS, Topic
from threadmind.dataset.topics_v2 import TRAIN_TOPICS_V2

DATASET_VERSION_V2 = "threadmind-research-gen-v0.2"
ALL_TOPICS: tuple[Topic, ...] = TRAIN_TOPICS + TRAIN_TOPICS_V2

COMPUTE_DOMAINS = {"artificial_intelligence", "machine_learning", "computer_science"}

INSTRUCTIONS_V2: tuple[str, ...] = TRAIN_INSTRUCTIONS + (
    "Read the research records below and map the state of evidence: what each record claims, how the records "
    "relate to one another, where they disagree, what limits them and what is still open. Respond with a single "
    "JSON object containing {keys}. {rules}",
    "Below are fragments of a research thread. Link them into one evidence-grounded reconstruction and return it "
    "as JSON with the keys {keys}. Every claim must cite the record IDs it rests on. {rules}",
    "Task: scientific knowledge reconstruction. Input: the research records listed below. Output: one JSON "
    "object with {keys}. Mark evidence that is missing or disputed explicitly. {rules}",
)


# ------------------------------------------------------------------ wording helpers
def reps(t: Topic, n: int) -> str:
    noun = "run" if t.domain in COMPUTE_DOMAINS else "replicate"
    return f"a single {noun}" if n == 1 else f"{n} {noun}s"


def pick(sc: Scenario, options: list[str]) -> str:
    return sc.rng.choice(options)


def vb(t: Topic, v: float, b: float) -> str:
    return f"{fmt(t, v)}{t.unit} vs {fmt(t, b)}{t.unit}"


# ------------------------------------------------------------------ record builders
def primary(sc: Scenario, year: int, *, n: int | None = None, limitation: str | None = None) -> Draft:
    t, rng = sc.topic, sc.rng
    n = n if n is not None else rng.choice([3, 4, 5, 6, 8, 10, 12])
    v, b = _measure(sc)
    V, B, R = f"{fmt(t, v)}{t.unit}", f"{fmt(t, b)}{t.unit}", reps(t, n)
    text = pick(sc, [
        f"We evaluate {t.method} against {t.baseline} for {t.topic} in {t.setting_a}. Measured {t.metric}: "
        f"{V} for {t.method} and {B} for {t.baseline} ({R}).",
        f"In {t.setting_a}, {t.method} was compared with {t.baseline}. The study reports {t.metric} of {V} with "
        f"{t.method} and {B} with {t.baseline}, based on {R}.",
        f"This report asks whether {t.method} improves on {t.baseline} for {t.topic}. Across {R} in "
        f"{t.setting_a}, {t.metric} was {V} for {t.method} and {B} for {t.baseline}.",
        f"Results ({R}, {t.setting_a}): {t.metric} reached {V} under {t.method} and {B} under {t.baseline}. "
        f"The comparison targets {t.topic}.",
        f"Our experiment on {t.topic} used {t.setting_a}. {cap(t.baseline)} gave a {t.metric} of {B}; "
        f"{t.method} gave {V} ({R}).",
    ])
    lim = None
    if limitation == "single_setting":
        lim = f"the evaluation covered only {t.setting_a}"
    elif limitation == "few_runs":
        lim = f"results rest on only {reps(t, n)}"
    elif limitation == "small_sample":
        lim = "the evaluation sample was small"
    if lim:
        text += pick(sc, [f" The authors note a limitation: {lim}.", f" Stated limitation: {lim}.",
                          f" The report acknowledges that {lim}."])
    title = pick(sc, [f"Synthetic study: {t.method} versus {t.baseline}", f"Synthetic study: {t.method} in {t.setting_a}",
                      f"Synthetic report on {t.topic}"])
    rtype = rng.choice(["experimental_report", "paper_abstract"])
    return Draft("primary", rtype, "experimental", year, title, text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_a, "limitation": lim})


def replication(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    v, b = _measure(sc, scale=0.9)
    n = rng.choice([3, 5, 6, 10])
    text = pick(sc, [
        f"Repeating the protocol of <<primary>> in {t.setting_b}, this study measured {t.metric}: {fmt(t, v)}{t.unit} "
        f"for {t.method} and {fmt(t, b)}{t.unit} for {t.baseline} ({reps(t, n)}).",
        f"An independent team reran the procedure described in <<primary>>, this time in {t.setting_b}. "
        f"{cap(t.method)}: {fmt(t, v)}{t.unit}; {t.baseline}: {fmt(t, b)}{t.unit} ({t.metric}, {reps(t, n)}).",
        f"Following the original protocol of <<primary>> without changes except the setting ({t.setting_b}), "
        f"the replication found {t.metric} of {fmt(t, v)}{t.unit} versus {fmt(t, b)}{t.unit} for {t.baseline} "
        f"over {reps(t, n)}.",
    ])
    return Draft("replication", "follow_up_study", "experimental", year,
                 pick(sc, [f"Synthetic replication in {t.setting_b}", f"Synthetic replication of a {t.method} study"]),
                 text, {"v": v, "b": b, "n": n, "setting": t.setting_b})


def support(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    v, b = _measure(sc, scale=0.8)
    n = rng.choice([3, 4, 5, 8])
    text = pick(sc, [
        f"Using a different evaluation protocol in {t.setting_b}, this study also finds {t.method} ahead of "
        f"{t.baseline} on {t.metric} ({vb(t, v, b)}, {reps(t, n)}).",
        f"With its own measurement procedure, this study tested {t.method} in {t.setting_b} and recorded "
        f"{t.metric} of {fmt(t, v)}{t.unit} against {fmt(t, b)}{t.unit} for {t.baseline} ({reps(t, n)}).",
        f"A separately designed comparison in {t.setting_b} reports {t.metric}: {t.method} {fmt(t, v)}{t.unit}, "
        f"{t.baseline} {fmt(t, b)}{t.unit}; {reps(t, n)}.",
    ])
    return Draft("support", "paper_abstract", "experimental", year,
                 pick(sc, [f"Synthetic study: an independent test of {t.method}", f"Synthetic study in {t.setting_b}"]),
                 text, {"v": v, "b": b, "n": n, "setting": t.setting_b})


def contra(sc: Scenario, year: int, *, same_setting: bool = False) -> Draft:
    t, rng = sc.topic, sc.rng
    v, b = _measure(sc, improve=False)
    n = rng.choice([3, 5, 6, 10])
    setting = t.setting_a if same_setting else t.setting_b
    if same_setting:
        text = pick(sc, [
            f"Repeating the protocol of <<primary>> in the same setting ({setting}), this study found no advantage: "
            f"{t.metric} was {fmt(t, v)}{t.unit} for {t.method} and {fmt(t, b)}{t.unit} for {t.baseline} ({reps(t, n)}).",
            f"A replication attempt of <<primary>> in {setting} reports {t.metric} of {fmt(t, v)}{t.unit} with "
            f"{t.method} against {fmt(t, b)}{t.unit} with {t.baseline} ({reps(t, n)}); the original advantage was not reproduced.",
        ])
    else:
        text = pick(sc, [
            f"In {setting}, {t.method} did not outperform {t.baseline}: {t.metric} was {fmt(t, v)}{t.unit} "
            f"versus {fmt(t, b)}{t.unit} ({reps(t, n)}).",
            f"This study tests {t.method} in {setting} and reports {t.metric}: {fmt(t, v)}{t.unit} for {t.method}, "
            f"against {fmt(t, b)}{t.unit} for {t.baseline} ({reps(t, n)}). No advantage for {t.method} was observed.",
            f"Contrary to expectations, {t.method} showed no benefit in {setting}. Measured {t.metric}: "
            f"{fmt(t, v)}{t.unit} ({t.method}) and {fmt(t, b)}{t.unit} ({t.baseline}), {reps(t, n)}.",
        ])
    return Draft("contra", "experimental_report" if not same_setting else "follow_up_study", "experimental", year,
                 pick(sc, [f"Synthetic study: {t.method} in {setting}", f"Synthetic test of {t.method}"]), text,
                 {"v": v, "b": b, "n": n, "setting": setting, "same_setting": same_setting})


def moderator(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    va, ba = _measure(sc, scale=0.9)
    vbb, bbb = _measure(sc, improve=False)
    n = rng.choice([4, 5, 6, 8])
    text = pick(sc, [
        f"To compare settings directly, this study ran {t.method} and {t.baseline} in both {t.setting_a} and "
        f"{t.setting_b} with one protocol. {cap(t.setting_a)}: {fmt(t, va)}{t.unit} vs {fmt(t, ba)}{t.unit}. "
        f"{cap(t.setting_b)}: {fmt(t, vbb)}{t.unit} vs {fmt(t, bbb)}{t.unit} ({t.metric}, {reps(t, n)} each).",
        f"Testing both {t.setting_a} and {t.setting_b} under identical conditions, the authors measured {t.metric} "
        f"of {fmt(t, va)}{t.unit} ({t.method}) and {fmt(t, ba)}{t.unit} ({t.baseline}) in the first, and "
        f"{fmt(t, vbb)}{t.unit} and {fmt(t, bbb)}{t.unit} in the second ({reps(t, n)} each).",
    ])
    return Draft("moderator", "experimental_report", "experimental", year,
                 f"Synthetic study: {t.method} across two settings", text,
                 {"va": va, "ba": ba, "vb": vbb, "bb": bbb, "n": n})


def extension(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    base_v = sc.by_role("primary").facts["v"]
    g = abs(t.gain) * rng.uniform(0.2, 0.6)
    v = base_v + g if t.higher_better else base_v - g
    n = rng.choice([3, 4, 5])
    text = pick(sc, [
        f"Building on <<primary>>, this study adds {t.extension} to {t.method}. In {t.setting_a}, {t.metric} "
        f"changed from {fmt(t, base_v)}{t.unit} without the addition to {fmt(t, v)}{t.unit} with it ({reps(t, n)}).",
        f"This work extends the method of <<primary>> with {t.extension}. Measured in {t.setting_a}: "
        f"{fmt(t, v)}{t.unit} with the addition and {fmt(t, base_v)}{t.unit} without ({t.metric}, {reps(t, n)}).",
        f"Starting from the configuration in <<primary>>, the authors introduce {t.extension}. {cap(t.metric)} "
        f"moved from {fmt(t, base_v)}{t.unit} to {fmt(t, v)}{t.unit} in {t.setting_a} ({reps(t, n)}).",
    ])
    return Draft("extension", "follow_up_study", "experimental", year,
                 f"Synthetic study: adding {t.extension}", text,
                 {"v": v, "b": base_v, "n": n, "setting": t.setting_a})


CONCERNS = (
    "the {baseline} condition received less optimisation effort than {method}",
    "variation between {noun}s was not reported",
    "the same data were used to choose settings and to report results",
    "the comparison groups were not assigned at random",
    "measurement was not blinded to condition",
    "several outcome measures were collected but only one is reported",
)


def critique(sc: Scenario, year: int, target: str = "primary") -> Draft:
    t, rng = sc.topic, sc.rng
    noun = "run" if t.domain in COMPUTE_DOMAINS else "replicate"
    concern = rng.choice(CONCERNS).format(baseline=t.baseline, method=t.method, noun=noun)
    text = pick(sc, [
        f"A methodological commentary on <<{target}>> notes that {concern}. The commentary reports no new measurements.",
        f"Commenting on <<{target}>>, this letter argues that {concern}. It presents no new data.",
        f"This critique of <<{target}>> raises one concern: {concern}. No re-analysis or new results are given.",
    ])
    return Draft("critique", "scientific_discussion", "discussion", year,
                 pick(sc, ["Synthetic methodological commentary", f"Synthetic letter on a {t.method} study"]), text,
                 {"concern": concern, "target": target})


def same_method(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = pick(sc, [
        f"This study applies {t.method} to {t.other_use}. It describes the implementation and reports qualitative "
        f"observations only; it does not evaluate {t.topic}.",
        f"Here {t.method} is adapted for {t.other_use}. The report covers design choices and practical lessons but "
        f"gives no comparison relevant to {t.topic}.",
    ])
    return Draft("same_method", "paper_abstract", "report_without_results", year,
                 f"Synthetic study: {t.method} for {t.other_use}", text, {})


def unrelated(sc: Scenario, year: int, other: Topic) -> Draft:
    rng = sc.rng
    v = other.base + (other.gain if other.higher_better else -other.gain) * rng.uniform(0.6, 1.2)
    text = pick(sc, [
        f"This study evaluates {other.method} for {other.topic} in {other.setting_a}, reporting {other.metric} of "
        f"{fmt(other, v)}{other.unit}.",
        f"Working on {other.topic}, the authors report {other.metric} of {fmt(other, v)}{other.unit} for "
        f"{other.method} in {other.setting_a}.",
    ])
    return Draft("unrelated", "paper_abstract", "experimental", year, f"Synthetic study: {other.topic}", text,
                 {"other": other})


def citation(sc: Scenario, year: int, target: str = "primary", causal_reading: bool = False) -> Draft:
    t = sc.topic
    if causal_reading:
        text = pick(sc, [
            f"This review cites <<{target}>> as evidence that {t.corr_x} drives {t.corr_y}. It reports no data of its own.",
            f"Summarising prior work, this overview treats <<{target}>> as showing that {t.corr_x} determines "
            f"{t.corr_y}. No new data are reported.",
        ])
    else:
        text = pick(sc, [
            f"This record cites <<{target}>> as background on {t.topic} but reports no results of its own.",
            f"A short note lists <<{target}>> among relevant prior work on {t.topic}; it contains no results.",
            f"In its introduction, this record refers to <<{target}>>. It does not report any measurements.",
        ])
    return Draft("citation", "citation_note", "citation", year, f"Synthetic citation note on {t.topic}", text,
                 {"target": target, "causal_reading": causal_reading})


def external(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = pick(sc, [
        f"This note states that an internal report, which is not among these records, confirms the advantage of "
        f"{t.method} reported in <<primary>>. No numbers from that report are given.",
        f"According to this summary, unpublished measurements not included here agree with <<primary>> on "
        f"{t.method}. The measurements themselves are not provided.",
    ])
    return Draft("external", "citation_note", "citation", year, "Synthetic summary citing an unavailable source", text, {})


def preprint(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = pick(sc, [
        f"A preprint announces that {t.method} improves {t.metric} in {t.setting_b}, but it does not report numerical "
        f"results or the number of {('runs' if t.domain in COMPUTE_DOMAINS else 'replicates')}.",
        f"An early announcement claims gains in {t.metric} from {t.method} in {t.setting_b}. Figures and methods are "
        f"promised for a later version.",
    ])
    return Draft("preprint", "preprint_announcement", "report_without_results", year,
                 f"Synthetic preprint announcement on {t.method}", text, {})


def discussion(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = pick(sc, [
        f"In a discussion thread, a contributor suggests that {t.method} may also help with {t.other_use}, but presents no data.",
        f"A panel discussion speculates that {t.method} could transfer to {t.other_use}. No evidence is offered.",
        f"An opinion piece proposes using {t.method} for {t.other_use}; it is based on reasoning, not measurements.",
    ])
    return Draft("discussion", "scientific_discussion", "discussion", year, f"Synthetic discussion on {t.method}", text, {})


def correlational(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    r = rng.choice([-1, 1]) * rng.uniform(0.22, 0.68)
    units = rng.choice([18, 24, 31, 36, 48, 60, 75])
    direction = "higher" if r > 0 else "lower"
    text = pick(sc, [
        f"An observational analysis of {t.setting_b} found that higher {t.corr_x} was associated with {direction} "
        f"{t.corr_y} (Pearson r = {r:.2f}, {units} sites). No intervention was performed.",
        f"Across {units} sites in {t.setting_b}, records of {t.corr_x} and {t.corr_y} were compared without any "
        f"intervention. Higher {t.corr_x} went with {direction} {t.corr_y} (r = {r:.2f}).",
    ])
    return Draft("correlational", "paper_abstract", "observational", year,
                 f"Synthetic observational analysis of {t.corr_x}", text, {"r": r, "direction": direction, "sites": units})


def followup(sc: Scenario, year: int, kind: str) -> Draft:
    t, rng = sc.topic, sc.rng
    holds = rng.random() < 0.72
    v, b = _measure(sc, improve=holds, scale=0.85)
    if kind == "single_setting":
        setting, n = t.setting_b, rng.choice([3, 5, 6, 10])
        action = f"evaluates {t.method} in {t.setting_b}"
    elif kind == "few_runs":
        setting, n = t.setting_a, rng.choice([10, 12, 15])
        action = f"repeats the evaluation in {t.setting_a} with {reps(t, n)}"
    else:  # small_sample
        setting, n = t.setting_a, rng.choice([5, 6, 8])
        action = f"repeats the evaluation in {t.setting_a} with a larger sample"
    outcome = "" if holds else pick(sc, [f" No advantage for {t.method} was observed.",
                                         " The earlier advantage did not appear."])
    text = pick(sc, [
        f"To address the limitation reported in <<primary>>, this follow-up study {action}. Measured {t.metric}: "
        f"{fmt(t, v)}{t.unit} for {t.method} versus {fmt(t, b)}{t.unit} for {t.baseline} ({reps(t, n)}).{outcome}",
        f"Responding to the stated limitation of <<primary>>, the authors {action.replace('evaluates', 'evaluate').replace('repeats', 'repeat')}. "
        f"{cap(t.metric)}: {fmt(t, v)}{t.unit} ({t.method}) and {fmt(t, b)}{t.unit} ({t.baseline}), {reps(t, n)}.{outcome}",
    ])
    return Draft("followup", "follow_up_study", "experimental", year, f"Synthetic follow-up study on {t.method}", text,
                 {"v": v, "b": b, "n": n, "setting": setting, "holds": holds})


# ------------------------------------------------------------------ scenarios
def _other(sc: Scenario) -> Topic:
    return sc.rng.choice([x for x in ALL_TOPICS if x.domain != sc.topic.domain])


def build_records(sc: Scenario) -> None:
    rng, y0, d = sc.rng, sc.rng.randint(2009, 2020), sc.drafts
    cat = sc.category
    if cat == "relationship_linking":
        d.append(primary(sc, y0))
        pool = ["replication", "support", "extension", "critique", "same_method", "citation"]
        for i, role in enumerate(rng.sample(pool, rng.choice([2, 3, 4]))):
            yr = y0 + 1 + i + rng.randint(0, 1)
            d.append({"replication": lambda: replication(sc, yr), "support": lambda: support(sc, yr),
                      "extension": lambda: extension(sc, yr), "critique": lambda: critique(sc, yr),
                      "same_method": lambda: same_method(sc, yr), "citation": lambda: citation(sc, yr)}[role]())
        if rng.random() < 0.7 or len(d) < 3:
            d.append(unrelated(sc, rng.randint(2009, 2024), _other(sc)))
    elif cat == "claim_evidence_extraction":
        d.append(primary(sc, y0, n=rng.choice([1, 2, 3, 5, 8, 10])))
        for i, role in enumerate(rng.sample(["replication", "support", "extension", "discussion", "critique"],
                                            rng.choice([2, 3]))):
            yr = y0 + 1 + i
            d.append({"replication": lambda: replication(sc, yr), "support": lambda: support(sc, yr),
                      "extension": lambda: extension(sc, yr), "discussion": lambda: discussion(sc, yr),
                      "critique": lambda: critique(sc, yr)}[role]())
    elif cat == "conflicting_findings":
        sc.variant = rng.choice(["settings", "settings", "moderator", "failed_replication"])
        d.append(primary(sc, y0))
        d.append(contra(sc, y0 + rng.randint(1, 3), same_setting=sc.variant == "failed_replication"))
        if sc.variant == "moderator":
            d.append(moderator(sc, y0 + rng.randint(4, 6)))
        extras = rng.sample(["critique", "unrelated", "citation"], rng.choice([0, 1]) if sc.variant == "moderator"
                            else rng.choice([1, 2]))
        for role in extras:
            yr = y0 + rng.randint(1, 4)
            if role == "critique":
                d.append(critique(sc, yr, target=rng.choice(["primary", "contra"])))
            elif role == "citation":
                d.append(citation(sc, yr))
            else:
                d.append(unrelated(sc, yr, _other(sc)))
    elif cat == "limitations_follow_up":
        kind = rng.choice(["single_setting", "few_runs", "small_sample"])
        sc.variant = kind
        d.append(primary(sc, y0, n=2 if kind == "few_runs" else None, limitation=kind))
        d.append(followup(sc, y0 + rng.randint(1, 3), kind))
        for role in rng.sample(["extension", "critique", "citation", "discussion"], rng.choice([1, 2])):
            yr = y0 + rng.randint(2, 5)
            d.append({"extension": lambda: extension(sc, yr), "critique": lambda: critique(sc, yr),
                      "citation": lambda: citation(sc, yr), "discussion": lambda: discussion(sc, yr)}[role]())
    elif cat == "missing_evidence_uncertainty":
        sc.variant = rng.choice(["correlation", "unreported", "external"])
        if sc.variant == "correlation":
            d.append(correlational(sc, y0))
            d.append(citation(sc, y0 + rng.randint(1, 3), target="correlational", causal_reading=True))
            for role in rng.sample(["discussion", "unrelated"], rng.choice([1, 2])):
                d.append(discussion(sc, y0 + rng.randint(1, 4)) if role == "discussion"
                         else unrelated(sc, rng.randint(2009, 2024), _other(sc)))
        elif sc.variant == "unreported":
            d.append(primary(sc, y0, n=1))
            d.append(preprint(sc, y0 + rng.randint(1, 3)))
            d.append(citation(sc, y0 + rng.randint(1, 4)))
            if rng.random() < 0.5:
                d.append(discussion(sc, y0 + rng.randint(1, 4)))
        else:
            d.append(primary(sc, y0, n=rng.choice([1, 2, 3])))
            d.append(external(sc, y0 + rng.randint(1, 3)))
            for role in rng.sample(["preprint", "discussion", "unrelated"], rng.choice([1, 2])):
                yr = y0 + rng.randint(1, 4)
                d.append({"preprint": lambda: preprint(sc, yr), "discussion": lambda: discussion(sc, yr),
                          "unrelated": lambda: unrelated(sc, yr, _other(sc))}[role]())
    else:
        raise ValueError(cat)


# ------------------------------------------------------------------ completion
def _claim(t: Topic, dr: Draft, status: str) -> dict[str, Any]:
    v, b, s = dr.facts["v"], dr.facts["b"], dr.facts["setting"]
    if dr.role == "extension":
        word = "higher" if v > b else "lower"
        text = f"Adding {t.extension} to {t.method} gave a {word} {t.metric} in {s} ({vb(t, v, b)})"
    else:
        verb = "outperformed" if improved(t, v, b) else "did not outperform"
        text = f"{cap(t.method)} {verb} {t.baseline} on {t.metric} in {s} ({vb(t, v, b)})"
    return {"claim": text, "source_ids": [dr.id], "evidence_status": status}


def build_completion(sc: Scenario) -> dict[str, Any]:
    t, rng = sc.topic, sc.rng
    R = {dr.role: dr for dr in sc.drafts}
    p = R.get("primary")
    claims: list[dict[str, Any]] = []
    rels: list[dict[str, Any]] = []
    lims: list[dict[str, Any]] = []
    contras: list[dict[str, Any]] = []
    unres: list[dict[str, Any]] = []
    critiqued = {R["critique"].facts["target"]} if "critique" in R else set()

    for role in ("primary", "replication", "support", "contra", "extension", "followup"):
        dr = R.get(role)
        if dr:
            weak = dr.facts.get("n", 3) <= 2 or role in critiqued
            claims.append(_claim(t, dr, "uncertain" if weak else "supported"))
    if "moderator" in R:
        m = R["moderator"]
        f = m.facts
        claims.append({"claim": f"In {t.setting_a}, {t.method} outperformed {t.baseline} ({vb(t, f['va'], f['ba'])})",
                       "source_ids": [m.id], "evidence_status": "supported"})
        claims.append({"claim": f"In {t.setting_b}, {t.method} did not outperform {t.baseline} ({vb(t, f['vb'], f['bb'])})",
                       "source_ids": [m.id], "evidence_status": "supported"})
        claims.append({"claim": f"The advantage of {t.method} depends on the setting: it appears in {t.setting_a} "
                                f"but not in {t.setting_b}", "source_ids": [p.id, R["contra"].id, m.id],
                       "evidence_status": "supported"})
    if "correlational" in R:
        c = R["correlational"]
        claims.append({"claim": f"Higher {t.corr_x} was associated with {c.facts['direction']} {t.corr_y} in "
                                f"{t.setting_b} (r = {c.facts['r']:.2f})", "source_ids": [c.id], "evidence_status": "supported"})
        claims.append({"claim": pick(sc, [
            f"A causal effect of {t.corr_x} on {t.corr_y} is not established by the supplied records, which contain only an observational association",
            f"The supplied records do not show that {t.corr_x} changes {t.corr_y}; they report only an association"]),
            "source_ids": [c.id, R["citation"].id], "evidence_status": "insufficient"})
    if "preprint" in R:
        claims.append({"claim": f"The announced improvement of {t.method} in {t.setting_b} has no reported numerical results",
                       "source_ids": [R["preprint"].id], "evidence_status": "insufficient"})
    if "external" in R:
        claims.append({"claim": f"The confirmation of {t.method} claimed by {R['external'].id} relies on a source that is "
                                f"not among the supplied records", "source_ids": [R["external"].id], "evidence_status": "insufficient"})
    if "discussion" in R:
        claims.append({"claim": f"{cap(t.method)} may help with {t.other_use}; this is a suggestion without data",
                       "source_ids": [R["discussion"].id], "evidence_status": "insufficient"})
    if p and "contra" in R and "moderator" not in R:
        claims.append({"claim": pick(sc, [
            f"Whether {t.method} outperforms {t.baseline} on {t.metric} is disputed across the supplied records",
            f"The supplied records disagree on whether {t.method} improves {t.metric} over {t.baseline}"]),
            "source_ids": [p.id, R["contra"].id], "evidence_status": "disputed"})
    if p and "followup" in R and not R["followup"].facts["holds"]:
        claims.append({"claim": f"Whether the advantage of {t.method} holds beyond the original evaluation is disputed",
                       "source_ids": [p.id, R["followup"].id], "evidence_status": "disputed"})

    def rel(src: str, tgt: str, label: str, why: str) -> None:
        rels.append({"source_id": R[src].id, "target_id": R[tgt].id, "relationship": label, "explanation": why})

    if "replication" in R:
        r = R["replication"]
        rel("replication", "primary", "replicates", pick(sc, [
            f"{r.id} repeats the protocol of {p.id} in {r.facts['setting']} and reports a consistent result ({vb(t, r.facts['v'], r.facts['b'])}).",
            f"{r.id} reruns the procedure of {p.id} in a new setting and again finds {t.method} ahead ({vb(t, r.facts['v'], r.facts['b'])})."]))
    if "support" in R:
        s = R["support"]
        rel("support", "primary", "supports", pick(sc, [
            f"{s.id} uses a different evaluation protocol and also finds {t.method} ahead of {t.baseline}, consistent with {p.id}.",
            f"{s.id} reaches the same direction of result as {p.id} with an independently designed comparison."]))
    if "contra" in R:
        c = R["contra"]
        cv = vb(t, c.facts["v"], c.facts["b"])
        if c.facts["same_setting"]:
            rel("contra", "primary", "contradicts",
                f"{c.id} repeats {p.id} in the same setting and does not reproduce its advantage ({cv}).")
            contras.append({"description": f"{p.id} reports an advantage for {t.method} in {t.setting_a}; {c.id} repeats "
                                           f"the protocol in the same setting and finds none.", "source_ids": [p.id, c.id]})
            unres.append({"question": f"Why did {c.id} not reproduce the result of {p.id} in the same setting? Neither "
                                      f"record identifies a cause.", "source_ids": [p.id, c.id]})
        else:
            rel("contra", "primary", "contradicts",
                f"{c.id} finds that {t.method} did not outperform {t.baseline} in {t.setting_b} ({cv}), conflicting with {p.id}.")
            contras.append({"description": f"{p.id} reports an advantage for {t.method} in {t.setting_a}, while {c.id} "
                                           f"reports no advantage in {t.setting_b}.", "source_ids": [p.id, c.id]})
            if "moderator" in R:
                m = R["moderator"]
                rel("moderator", "primary", "supports",
                    f"{m.id} reproduces an advantage in {t.setting_a}, the setting of {p.id}.")
                rel("moderator", "contra", "supports",
                    f"{m.id} also finds no advantage in {t.setting_b}, the setting of {c.id}.")
                unres.append({"question": f"Which property of {t.setting_b} removes the advantage? {m.id} shows the "
                                          f"dependence on setting but does not isolate a cause.", "source_ids": [m.id]})
            else:
                unres.append({"question": f"What explains the different results in {t.setting_a} and {t.setting_b}? No "
                                          f"supplied record tests this.", "source_ids": [p.id, c.id]})
    if "extension" in R:
        e = R["extension"]
        rel("extension", "primary", "extends", f"{e.id} adds {t.extension} to the method evaluated in {p.id}.")
    if "critique" in R:
        k = R["critique"]
        tgt = k.facts["target"]
        rel("critique", tgt, "critiques", f"{k.id} raises a methodological concern about {R[tgt].id}: "
                                          f"{k.facts['concern']}. It reports no new measurements.")
        lims.append({"limitation": f"{cap(k.facts['concern'])} (raised by {k.id} about {R[tgt].id})",
                     "source_ids": [k.id, R[tgt].id]})
        unres.append({"question": f"Does the result in {R[tgt].id} hold once the concern raised in {k.id} is addressed?",
                      "source_ids": [R[tgt].id, k.id]})
    if "same_method" in R:
        m = R["same_method"]
        rel("same_method", "primary", "uses_same_method",
            f"{m.id} applies {t.method}, the method studied in {p.id}, to {t.other_use}; it does not test the same claim.")
    if "citation" in R:
        ci = R["citation"]
        tgt = ci.facts["target"]
        why = (f"{ci.id} cites {R[tgt].id} as causal evidence, but {R[tgt].id} reports only an observational association, "
               f"so the citation does not establish a causal effect." if ci.facts["causal_reading"] else
               pick(sc, [f"{ci.id} cites {R[tgt].id} but reports no results, so the citation alone does not establish agreement.",
                         f"{ci.id} only refers to {R[tgt].id}; a reference without results is not evidence of agreement."]))
        rel("citation", tgt, "insufficient_evidence", why)
    if "external" in R:
        x = R["external"]
        rel("external", "primary", "insufficient_evidence",
            f"{x.id} claims agreement with {p.id} based on a source that is not supplied, so it cannot be checked.")
        unres.append({"question": f"What does the source referred to in {x.id} actually report? It is not among the "
                                  f"supplied records.", "source_ids": [x.id]})
    if "preprint" in R and p:
        pr = R["preprint"]
        rel("preprint", "primary", "insufficient_evidence",
            f"{pr.id} announces an improvement related to {p.id} but reports no numerical results.")
        unres.append({"question": f"What numerical results support the improvement announced in {pr.id}?",
                      "source_ids": [pr.id]})
    if "followup" in R:
        f = R["followup"]
        rel("followup", "primary", "follow_up", f"{f.id} is a follow-up study that addresses the limitation reported in {p.id}.")
        if not f.facts["holds"]:
            contras.append({"description": f"{p.id} reports an advantage for {t.method}, while the follow-up {f.id} "
                                           f"observes no advantage.", "source_ids": [p.id, f.id]})
    if "unrelated" in R:
        u = R["unrelated"]
        anchor = "primary" if p else "correlational"
        rel("unrelated", anchor, "unrelated",
            f"{u.id} studies {u.facts['other'].topic}, which does not address the question in {R[anchor].id}.")

    if p and p.facts.get("limitation"):
        lims.insert(0, {"limitation": f"{cap(p.facts['limitation'])} (stated in {p.id})", "source_ids": [p.id]})
    if p and p.facts.get("n") == 1:
        lims.append({"limitation": f"{p.id} reports a single {'run' if t.domain in COMPUTE_DOMAINS else 'replicate'}, "
                                   f"so variation between repeats is unknown", "source_ids": [p.id]})
        unres.append({"question": f"Does the result in {p.id} hold when repeated?", "source_ids": [p.id]})
    if "correlational" in R:
        c = R["correlational"]
        lims.append({"limitation": f"{c.id} is observational; no intervention was performed", "source_ids": [c.id]})
        unres.append({"question": f"Would an intervention on {t.corr_x} change {t.corr_y}? No supplied record reports one.",
                      "source_ids": [c.id]})
    if "discussion" in R:
        unres.append({"question": f"Does {t.method} help with {t.other_use}? {R['discussion'].id} proposes this without data.",
                      "source_ids": [R["discussion"].id]})
    if not unres:
        exp_ids = [dr.id for dr in sc.drafts if dr.design == "experimental" and dr.role != "unrelated"]
        unres.append({"question": "Does the result transfer beyond the settings tested in the supplied records?",
                      "source_ids": exp_ids})

    desc = {
        "primary": f"Initial evaluation of {t.method} against {t.baseline} in {t.setting_a}.",
        "replication": "Replication of the original protocol in a new setting.",
        "support": "Independent test with a different evaluation protocol.",
        "contra": ("Repetition in the same setting that did not reproduce the advantage." if R.get("contra") and
                   R["contra"].facts.get("same_setting") else f"Test in {t.setting_b} that found no advantage."),
        "moderator": "Direct comparison of both settings under one protocol.",
        "extension": f"Extension that adds {t.extension}.",
        "critique": "Methodological commentary without new measurements.",
        "same_method": f"Application of the same method to {t.other_use}.",
        "citation": "Citation without new results.",
        "external": "Claim of confirmation based on a source that is not supplied.",
        "preprint": "Announcement without numerical results.",
        "discussion": "Speculative discussion without data.",
        "correlational": f"Observational association between {t.corr_x} and {t.corr_y}.",
        "followup": "Follow-up study addressing the stated limitation.",
    }
    order = list(desc)
    chain = sorted((dr for dr in sc.drafts if dr.role != "unrelated"), key=lambda dr: (dr.year, order.index(dr.role)))
    prog = [{"step": i, "source_id": dr.id, "description": f"{dr.year}: {desc[dr.role]}"} for i, dr in enumerate(chain, 1)]

    if "moderator" in R:
        conf = "moderate"
    elif sc.category in ("missing_evidence_uncertainty", "conflicting_findings") or contras:
        conf = "low"
    elif ("replication" in R or "support" in R) and not critiqued and p and p.facts.get("n", 0) > 2:
        conf = "high"
    else:
        conf = "moderate"
    question = (f"Is {t.corr_x} related to {t.corr_y} in {t.topic}, and do the records establish a causal effect?"
                if sc.variant == "correlation" else t.question)
    return {"research_question": question, "main_claims": claims, "relationships": rels, "limitations": lims,
            "contradictions": contras, "research_progression": prog, "unresolved_questions": unres,
            "overall_confidence": conf}


def render_prompt_v2(records: list[dict[str, Any]], rng: random.Random) -> str:
    instr = rng.choice(INSTRUCTIONS_V2).format(keys=OUTPUT_KEYS_HINT, rules=RULES)
    return f"{instr}\n\nResearch records:\n\n" + "\n\n".join(render_record(r) for r in records)


def make_example_v2(category: str, topic: Topic, rng: random.Random, example_id: str) -> dict[str, Any]:
    sc = Scenario(topic=topic, category=category, rng=rng)
    build_records(sc)
    assign_ids(sc)
    comp = build_completion(sc)
    records = [{"id": dr.id, "record_type": dr.record_type, "year": dr.year, "title": dr.title, "text": dr.text,
                "study_design": dr.design, "synthetic": True} for dr in sc.drafts]
    return {"example_id": example_id, "dataset_version": DATASET_VERSION_V2, "split": "train", "category": category,
            "domain": topic.domain, "topic_key": topic.key, "scenario_variant": sc.variant or "base",
            "is_synthetic": True, "origin": "local_generator_v2", "prompt": render_prompt_v2(records, rng),
            "completion": json.dumps(comp, ensure_ascii=False), "records": records,
            "source_ids": [r["id"] for r in records],
            "relationship_labels": sorted({r["relationship"] for r in comp["relationships"]}),
            "evidence_statuses": sorted({c["evidence_status"] for c in comp["main_claims"]}),
            "validation_status": "unreviewed"}


def generate_v2(n_per_category: int, seed: int = 20261208) -> list[dict[str, Any]]:
    """Round-robin over all 70 topics within each category so topics are evenly used."""
    rows: list[dict[str, Any]] = []
    k = 0
    topics = list(ALL_TOPICS)
    for c_idx, cat in enumerate(CATEGORIES):
        order = random.Random(f"{seed}-order-{cat}").sample(topics, len(topics))
        for i in range(n_per_category):
            topic = order[i % len(order)]
            rng = random.Random(f"{seed}-{cat}-{i}")
            k += 1
            rows.append(make_example_v2(cat, topic, rng, f"TM-G2-{k:05d}"))
    assert {r["domain"] for r in rows} <= set(DOMAINS)
    return rows
