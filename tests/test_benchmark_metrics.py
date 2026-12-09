import json

import pytest

from threadmind.dataset.benchmark_topics import BENCH_TOPICS
from threadmind.dataset.generator_bench import generate_benchmark
from threadmind.dataset.generator_v2 import ALL_TOPICS, generate_v2
from threadmind.evaluation.metrics import gold_as_outputs, parse_output, score


@pytest.fixture(scope="module")
def bench():
    return generate_benchmark(per_category=6)


def test_no_topic_overlap():
    for f in ("key", "topic", "method", "setting_a", "setting_b"):
        assert not {getattr(b, f) for b in BENCH_TOPICS} & {getattr(t, f) for t in ALL_TOPICS}, f


def test_benchmark_builders_restored_after_use(bench):
    # generating the benchmark must not change training generation
    a = generate_v2(2)
    generate_benchmark(per_category=1)
    assert [r["completion"] for r in generate_v2(2)] == [r["completion"] for r in a]


def test_unrelated_records_use_benchmark_topics(bench):
    train_topics = {t.topic for t in ALL_TOPICS}
    for r in bench:
        for rec in r["records"]:
            assert not any(tt in rec["text"] for tt in train_topics), r["example_id"]


def test_gold_scores_perfect(bench):
    o = score(bench, gold_as_outputs(bench))["overall"]
    assert o["json_validity_strict"] == 1 and o["schema_validity"] == 1
    assert o["relationship_macro_f1"] == 1 and o["claim_extraction"]["f1"] == 1
    assert o["evidence_attribution_accuracy"] == 1 and o["unsupported_claim_rate"] == 0
    assert o["contradiction_detection_example"]["f1"] == 1 and o["hallucinated_id_rate"] == 0


def test_garbage_scores_zero(bench):
    o = score(bench, {r["example_id"]: "I cannot help with that." for r in bench})["overall"]
    assert o["json_validity_lenient"] == 0 and o["relationship_macro_f1"] == 0
    assert o["evidence_attribution_accuracy"] == 0


def test_missing_outputs_count_as_failures(bench):
    o = score(bench, {})["overall"]
    assert o["missing_outputs"] == len(bench) and o["claim_extraction"]["recall"] == 0


def test_lenient_parse_handles_think_and_fence(bench):
    comp = bench[0]["completion"]
    obj, strict = parse_output("<think>hmm</think>\n```json\n" + comp + "\n```")
    assert obj == json.loads(comp) and not strict
    assert parse_output(comp)[1]


def test_hallucinated_id_and_unsupported_claim_detected(bench):
    r = bench[0]
    comp = json.loads(r["completion"])
    comp["main_claims"].append({"claim": "It improved by 97.3%", "source_ids": ["P099"], "evidence_status": "supported"})
    o = score([r], {r["example_id"]: json.dumps(comp)})["overall"]
    assert o["unsupported_claim_rate"] > 0 and o["hallucinated_id_rate"] > 0
