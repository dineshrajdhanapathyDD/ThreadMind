import copy
import json

import pytest

from threadmind.dataset.generator import generate_seed
from threadmind.dataset.generator_v2 import generate_v2
from threadmind.validation.checks import check_row
from threadmind.validation.semantic import semantic_check


@pytest.fixture(scope="module")
def v2():
    return generate_v2(12)


def _codes(row, seed=None):
    return {i.code for i in semantic_check(row, seed) if i.level == "error"}


def test_v2_rows_pass_all_checks(v2):
    for r in v2:
        assert not [i for i in check_row(r)[0] if i.level == "error"], r["example_id"]
        assert not _codes(r), r["example_id"]


def test_v2_is_deterministic(v2):
    assert [r["completion"] for r in generate_v2(12)] == [r["completion"] for r in v2]


def test_v2_does_not_duplicate_seed(v2):
    seed_prompts = {r["prompt"] for r in generate_seed()}
    assert not seed_prompts & {r["prompt"] for r in v2}


def test_disputed_without_disagreement_is_flagged(v2):
    row = next(r for r in v2 if "disputed" in r["evidence_statuses"])
    comp = json.loads(row["completion"])
    comp["contradictions"] = []
    comp["relationships"] = [x for x in comp["relationships"] if x["relationship"] != "contradicts"]
    bad = dict(row, completion=json.dumps(comp))
    assert "disputed_without_disagreement" in _codes(bad)


def test_direction_mismatch_is_flagged(v2):
    row = copy.deepcopy(v2[0])
    comp = json.loads(row["completion"])
    c = next(x for x in comp["main_claims"] if " outperformed " in x["claim"])
    c["claim"] = c["claim"].replace(" outperformed ", " did not outperform ", 1)
    row["completion"] = json.dumps(comp)
    assert "direction_mismatch" in _codes(row)


def test_label_change_vs_seed_is_flagged():
    seed = generate_seed()[0]
    comp = json.loads(seed["completion"])
    rel = next(x for x in comp["relationships"] if x["relationship"] == "replicates") if any(
        x["relationship"] == "replicates" for x in comp["relationships"]) else comp["relationships"][0]
    rel["relationship"] = "contradicts" if rel["relationship"] != "contradicts" else "supports"
    adapted = dict(seed, completion=json.dumps(comp))
    assert "label_changed_vs_seed" in _codes(adapted, seed)
