"""Held-out BENCHMARK generator.

Independence from training:
  * topics: benchmark_topics.BENCH_TOPICS only (unrelated records also drawn from it)
  * record wording: every record builder below uses wording not used by generator v1/v2
  * instructions: BENCH_INSTRUCTIONS, not used in training
  * seed: separate
The scenario logic and the gold-completion builder are shared with generator v2, because the
gold output must follow the same ThreadMind contract the model was trained to produce.
Metrics score labels, IDs, statuses and grounding, not wording.
"""
from __future__ import annotations

import contextlib
import json
import random
from typing import Any, Iterator

from threadmind.constants import CATEGORIES
from threadmind.dataset import generator_v2 as g2
from threadmind.dataset.benchmark_topics import BENCH_TOPICS
from threadmind.dataset.generator import Draft, Scenario, _measure, assign_ids, cap, fmt
from threadmind.dataset.prompting import OUTPUT_KEYS_HINT, RULES, render_record
from threadmind.dataset.topics import Topic

BENCH_VERSION = "threadmind-bench-v1"
BENCH_SEED = 99173


BENCH_INSTRUCTIONS: tuple[str, ...] = (
    "Several research records follow. Work out which findings they report, how each record bears on the others, "
    "and where the evidence is weak, missing or in conflict. Give your answer as one JSON object with the keys "
    "{keys}. {rules}",
    "Produce an evidence map for the records below as a single JSON object ({keys}). Attribute every claim to the "
    "record IDs that support it. {rules}",
    "Given the following set of research records, return a JSON reconstruction using exactly these keys: {keys}. "
    "Say explicitly when the records do not settle a question. {rules}",
)


def _r(t: Topic, n: int) -> str:
    noun = "run" if t.domain in g2.COMPUTE_DOMAINS else "replicate"
    return f"one {noun}" if n == 1 else f"{n} {noun}s"


def _p(sc: Scenario, opts: list[str]) -> str:
    return sc.rng.choice(opts)


def primary(sc: Scenario, year: int, *, n: int | None = None, limitation: str | None = None) -> Draft:
    t, rng = sc.topic, sc.rng
    n = n if n is not None else rng.choice([3, 4, 6, 9, 12])
    v, b = _measure(sc)
    V, B = f"{fmt(t, v)}{t.unit}", f"{fmt(t, b)}{t.unit}"
    text = _p(sc, [
        f"Setting: {t.setting_a}. Comparison: {t.method} versus {t.baseline}. Outcome ({t.metric}): {V} versus {B}, "
        f"pooled over {_r(t, n)}.",
        f"The team measured {t.metric} for two conditions in {t.setting_a}: {V} with {t.method} and {B} with "
        f"{t.baseline}. Data come from {_r(t, n)}.",
        f"For {t.topic}, this experiment contrasts {t.method} ({V}) with {t.baseline} ({B}) on {t.metric}, "
        f"using {t.setting_a} and {_r(t, n)}.",
    ])
    lim = {"single_setting": f"only {t.setting_a} was examined",
           "few_runs": f"the estimate is based on just {_r(t, n)}",
           "small_sample": "the sample size was limited"}.get(limitation or "")
    if lim:
        text += _p(sc, [f" Caveat given by the authors: {lim}.", f" The authors caution that {lim}."])
    return Draft("primary", rng.choice(["experimental_report", "paper_abstract"]), "experimental", year,
                 _p(sc, [f"Synthetic experiment on {t.topic}", f"Synthetic comparison of {t.method}"]), text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_a, "limitation": lim})


def replication(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    v, b = _measure(sc, scale=0.9)
    n = sc.rng.choice([4, 6, 9])
    text = _p(sc, [
        f"A second group applied the exact procedure of <<primary>> to {t.setting_b}. Outcome ({t.metric}): "
        f"{fmt(t, v)}{t.unit} for {t.method}, {fmt(t, b)}{t.unit} for {t.baseline}; {_r(t, n)}.",
        f"Same protocol as <<primary>>, new setting ({t.setting_b}): {t.metric} {fmt(t, v)}{t.unit} versus "
        f"{fmt(t, b)}{t.unit} for {t.baseline}, from {_r(t, n)}.",
    ])
    return Draft("replication", "follow_up_study", "experimental", year, "Synthetic replication study", text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_b})


def support(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    v, b = _measure(sc, scale=0.8)
    n = sc.rng.choice([3, 6, 7])
    text = _p(sc, [
        f"An independently designed evaluation in {t.setting_b} also favours {t.method}: {t.metric} of "
        f"{fmt(t, v)}{t.unit} compared with {fmt(t, b)}{t.unit} for {t.baseline} ({_r(t, n)}).",
        f"With a protocol of its own, this group compared {t.method} and {t.baseline} in {t.setting_b} and "
        f"obtained {fmt(t, v)}{t.unit} and {fmt(t, b)}{t.unit} respectively ({t.metric}, {_r(t, n)}).",
    ])
    return Draft("support", "paper_abstract", "experimental", year, "Synthetic independent evaluation", text,
                 {"v": v, "b": b, "n": n, "setting": t.setting_b})


def contra(sc: Scenario, year: int, *, same_setting: bool = False) -> Draft:
    t = sc.topic
    v, b = _measure(sc, improve=False)
    n = sc.rng.choice([4, 6, 9])
    s = t.setting_a if same_setting else t.setting_b
    if same_setting:
        text = (f"Re-running <<primary>> under its original conditions ({s}) yielded {t.metric} of {fmt(t, v)}{t.unit} "
                f"for {t.method} and {fmt(t, b)}{t.unit} for {t.baseline} ({_r(t, n)}), so the reported gain was not seen again.")
    else:
        text = _p(sc, [
            f"In {s}, the expected gain from {t.method} did not materialise: {t.metric} was {fmt(t, v)}{t.unit} "
            f"against {fmt(t, b)}{t.unit} for {t.baseline} ({_r(t, n)}).",
            f"Measured in {s}, {t.metric} under {t.method} ({fmt(t, v)}{t.unit}) was no better than under "
            f"{t.baseline} ({fmt(t, b)}{t.unit}); {_r(t, n)}.",
        ])
    return Draft("contra", "follow_up_study" if same_setting else "experimental_report", "experimental", year,
                 "Synthetic study with a null result", text,
                 {"v": v, "b": b, "n": n, "setting": s, "same_setting": same_setting})


def moderator(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    va, ba = _measure(sc, scale=0.9)
    vbb, bbb = _measure(sc, improve=False)
    n = sc.rng.choice([5, 6, 8])
    text = (f"Both settings were tested side by side with a single protocol ({_r(t, n)} each). {cap(t.setting_a)}: "
            f"{t.method} {fmt(t, va)}{t.unit}, {t.baseline} {fmt(t, ba)}{t.unit}. {cap(t.setting_b)}: {t.method} "
            f"{fmt(t, vbb)}{t.unit}, {t.baseline} {fmt(t, bbb)}{t.unit}. Outcome: {t.metric}.")
    return Draft("moderator", "experimental_report", "experimental", year, "Synthetic two-setting comparison", text,
                 {"va": va, "ba": ba, "vb": vbb, "bb": bbb, "n": n})


def extension(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    base_v = sc.by_role("primary").facts["v"]
    g = abs(t.gain) * sc.rng.uniform(0.2, 0.6)
    v = base_v + g if t.higher_better else base_v - g
    n = sc.rng.choice([3, 5])
    text = (f"The configuration of <<primary>> was augmented with {t.extension}. In {t.setting_a}, {t.metric} went "
            f"from {fmt(t, base_v)}{t.unit} (original) to {fmt(t, v)}{t.unit} (augmented), {_r(t, n)}.")
    return Draft("extension", "follow_up_study", "experimental", year, "Synthetic extension study", text,
                 {"v": v, "b": base_v, "n": n, "setting": t.setting_a})


BENCH_CONCERNS = (
    "outcome assessors knew which condition each unit received",
    "the {baseline} arm was not tuned as carefully as the {method} arm",
    "units that dropped out were excluded without explanation",
    "the reported result was one of many analyses tried",
)


def critique(sc: Scenario, year: int, target: str = "primary") -> Draft:
    t = sc.topic
    concern = sc.rng.choice(BENCH_CONCERNS).format(baseline=t.baseline, method=t.method)
    text = _p(sc, [f"Reviewing <<{target}>>, this commentary points out that {concern}. It offers no new data.",
                   f"Objection raised against <<{target}>>: {concern}. The objection is argued, not measured."])
    return Draft("critique", "scientific_discussion", "discussion", year, "Synthetic peer commentary", text,
                 {"concern": concern, "target": target})


def same_method(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = (f"Engineers report adopting {t.method} for {t.other_use}. The write-up is descriptive and contains no "
            f"comparison bearing on {t.topic}.")
    return Draft("same_method", "paper_abstract", "report_without_results", year, "Synthetic method transfer note",
                 text, {})


def unrelated(sc: Scenario, year: int, other: Topic) -> Draft:
    v = other.base + (other.gain if other.higher_better else -other.gain) * sc.rng.uniform(0.6, 1.2)
    text = (f"Unconnected work on {other.topic}: {other.method} reached {other.metric} of {fmt(other, v)}{other.unit} "
            f"in {other.setting_a}.")
    return Draft("unrelated", "paper_abstract", "experimental", year, f"Synthetic study on {other.topic}", text,
                 {"other": other})


def citation(sc: Scenario, year: int, target: str = "primary", causal_reading: bool = False) -> Draft:
    t = sc.topic
    if causal_reading:
        text = (f"Drawing on <<{target}>>, this commentary asserts that {t.corr_x} is what produces changes in "
                f"{t.corr_y}. It contributes no measurements.")
    else:
        text = _p(sc, [f"<<{target}>> appears in the reference list of this record, which itself reports no findings.",
                       f"This overview mentions <<{target}>> in passing; it has no data of its own."])
    return Draft("citation", "citation_note", "citation", year, "Synthetic reference mention", text,
                 {"target": target, "causal_reading": causal_reading})


def external(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = (f"This bulletin says a confidential evaluation, not provided here, backs the {t.method} result of "
            f"<<primary>>. No figures from it are quoted.")
    return Draft("external", "citation_note", "citation", year, "Synthetic bulletin citing a withheld source", text, {})


def preprint(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = (f"A conference abstract claims that {t.method} gives better {t.metric} in {t.setting_b}; no values, "
            f"sample sizes or methods are disclosed.")
    return Draft("preprint", "preprint_announcement", "report_without_results", year, "Synthetic conference abstract",
                 text, {})


def discussion(sc: Scenario, year: int) -> Draft:
    t = sc.topic
    text = _p(sc, [f"A blog-style essay speculates that {t.method} would carry over to {t.other_use}. No test is reported.",
                   f"During a workshop Q&A it was suggested that {t.method} might suit {t.other_use}; nobody presented data."])
    return Draft("discussion", "scientific_discussion", "discussion", year, "Synthetic informal discussion", text, {})


def correlational(sc: Scenario, year: int) -> Draft:
    t, rng = sc.topic, sc.rng
    r = rng.choice([-1, 1]) * rng.uniform(0.21, 0.66)
    units = rng.choice([22, 29, 41, 54, 66])
    direction = "higher" if r > 0 else "lower"
    text = (f"Survey data from {units} sites in {t.setting_b} show that higher {t.corr_x} co-occurs with {direction} "
            f"{t.corr_y} (r = {r:.2f}). Nothing was manipulated.")
    return Draft("correlational", "paper_abstract", "observational", year, "Synthetic cross-sectional survey", text,
                 {"r": r, "direction": direction, "sites": units})


def followup(sc: Scenario, year: int, kind: str) -> Draft:
    t, rng = sc.topic, sc.rng
    holds = rng.random() < 0.7
    v, b = _measure(sc, improve=holds, scale=0.85)
    if kind == "single_setting":
        setting, n, act = t.setting_b, rng.choice([4, 6, 9]), f"tests {t.method} in {t.setting_b}"
    elif kind == "few_runs":
        setting, n = t.setting_a, rng.choice([11, 14])
        act = f"repeats the work in {t.setting_a} with {_r(t, n)}"
    else:
        setting, n, act = t.setting_a, rng.choice([5, 7]), f"repeats the work in {t.setting_a} with more units"
    tail = "" if holds else " This time no gain was found."
    text = (f"Prompted by the caveat in <<primary>>, a later study {act}. {cap(t.metric)}: {fmt(t, v)}{t.unit} for "
            f"{t.method} and {fmt(t, b)}{t.unit} for {t.baseline} ({_r(t, n)}).{tail}")
    return Draft("followup", "follow_up_study", "experimental", year, "Synthetic follow-up experiment", text,
                 {"v": v, "b": b, "n": n, "setting": setting, "holds": holds})


def _other(sc: Scenario) -> Topic:
    return sc.rng.choice([x for x in BENCH_TOPICS if x.domain != sc.topic.domain])


_SWAP = {"primary": primary, "replication": replication, "support": support, "contra": contra,
         "moderator": moderator, "extension": extension, "critique": critique, "same_method": same_method,
         "unrelated": unrelated, "citation": citation, "external": external, "preprint": preprint,
         "discussion": discussion, "correlational": correlational, "followup": followup, "_other": _other}


@contextlib.contextmanager
def _bench_builders() -> Iterator[None]:
    """Run generator v2's scenario logic with the benchmark record builders."""
    saved = {k: getattr(g2, k) for k in _SWAP}
    try:
        for k, fn in _SWAP.items():
            setattr(g2, k, fn)
        yield
    finally:
        for k, fn in saved.items():
            setattr(g2, k, fn)


def make_bench_example(category: str, topic: Topic, rng: random.Random, example_id: str) -> dict[str, Any]:
    sc = Scenario(topic=topic, category=category, rng=rng)
    with _bench_builders():
        g2.build_records(sc)
        assign_ids(sc)
        comp = g2.build_completion(sc)
    records = [{"id": d.id, "record_type": d.record_type, "year": d.year, "title": d.title, "text": d.text,
                "study_design": d.design, "synthetic": True} for d in sc.drafts]
    instr = rng.choice(BENCH_INSTRUCTIONS).format(keys=OUTPUT_KEYS_HINT, rules=RULES)
    prompt = f"{instr}\n\nResearch records:\n\n" + "\n\n".join(render_record(r) for r in records)
    return {"example_id": example_id, "dataset_version": BENCH_VERSION, "split": "benchmark", "category": category,
            "domain": topic.domain, "topic_key": topic.key, "scenario_variant": sc.variant or "base",
            "is_synthetic": True, "origin": "benchmark_generator", "prompt": prompt,
            "completion": json.dumps(comp, ensure_ascii=False), "records": records,
            "source_ids": [r["id"] for r in records],
            "relationship_labels": sorted({r["relationship"] for r in comp["relationships"]}),
            "evidence_statuses": sorted({c["evidence_status"] for c in comp["main_claims"]}),
            "validation_status": "unreviewed"}


def generate_benchmark(per_category: int = 40, seed: int = BENCH_SEED) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    k = 0
    for cat in CATEGORIES:
        order = random.Random(f"{seed}-order-{cat}").sample(list(BENCH_TOPICS), len(BENCH_TOPICS))
        for i in range(per_category):
            k += 1
            rows.append(make_bench_example(cat, order[i % len(order)], random.Random(f"{seed}-{cat}-{i}"),
                                           f"TM-BENCH-{k:04d}"))
    return rows
