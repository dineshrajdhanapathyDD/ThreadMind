import copy
import json
from collections import Counter

import pytest

from threadmind.constants import CATEGORIES, DOMAINS
from threadmind.dataset.generator import generate_seed
from threadmind.validation.checks import check_row, dataset_checks


@pytest.fixture(scope="module")
def rows():
    return generate_seed()


def errors(row):
    return [i for i in check_row(row)[0] if i.level == "error"]


def test_seed_size_and_balance(rows):
    assert len(rows) == 100
    assert Counter(r["category"] for r in rows) == {c: 20 for c in CATEGORIES}
    assert set(r["domain"] for r in rows) == set(DOMAINS)


def test_generation_is_deterministic(rows):
    again = generate_seed()
    assert [r["prompt"] for r in again] == [r["prompt"] for r in rows]
    assert [r["completion"] for r in again] == [r["completion"] for r in rows]


def test_all_rows_pass_automatic_checks(rows):
    bad = {r["example_id"]: errors(r) for r in rows if errors(r)}
    assert not bad, bad
    ds_issues, _ = dataset_checks(rows)
    assert not [i for i in ds_issues if i.level == "error"]


def test_records_are_flagged_synthetic(rows):
    assert all(r["is_synthetic"] and all(rec["synthetic"] for rec in r["records"]) for r in rows)
    assert all("synthetic record" in r["prompt"] for r in rows)


def test_primary_record_position_varies(rows):
    # the first record should not always be the origin study
    firsts = Counter(json.loads(r["completion"])["research_progression"][0]["source_id"] for r in rows)
    assert len(firsts) > 1


def _mutate_completion(row, fn):
    row = copy.deepcopy(row)
    comp = json.loads(row["completion"])
    fn(comp)
    row["completion"] = json.dumps(comp)
    return row


def _codes(row):
    return {i.code for i in errors(row)}


def test_detects_unknown_source_id(rows):
    bad = _mutate_completion(rows[0], lambda c: c["main_claims"][0].update(source_ids=["P099"]))
    assert "unknown_source_id" in _codes(bad)


def test_detects_unsupported_number(rows):
    bad = _mutate_completion(rows[0], lambda c: c["main_claims"][0].update(claim="The method scored 99.9% in all tests"))
    assert "unsupported_number" in _codes(bad)


def test_detects_fabricated_doi(rows):
    bad = _mutate_completion(rows[0], lambda c: c["main_claims"][0].update(claim="See doi.org/10.1234/abcd for details"))
    assert "fabricated_identifier" in _codes(bad)


def test_detects_invalid_json(rows):
    bad = copy.deepcopy(rows[0])
    bad["completion"] = bad["completion"][:-5]
    assert "invalid_json" in _codes(bad)


def test_detects_contradictory_labels(rows):
    def add(c):
        r = c["relationships"][0]
        other = "contradicts" if r["relationship"] != "contradicts" else "supports"
        c["relationships"].append({**r, "relationship": other})
    row = next(r for r in rows if json.loads(r["completion"])["relationships"][0]["relationship"] in ("replicates", "supports"))
    bad = _mutate_completion(row, add)
    bad["relationship_labels"] = sorted({x["relationship"] for x in json.loads(bad["completion"])["relationships"]})
    assert "contradictory_labels" in _codes(bad)


def test_detects_causal_claim_from_observational(rows):
    row = next(r for r in rows if any(rec["study_design"] == "observational" for rec in r["records"]))
    obs = next(rec["id"] for rec in row["records"] if rec["study_design"] == "observational")
    bad = _mutate_completion(row, lambda c: c["main_claims"].append(
        {"claim": "Higher exposure causes the outcome", "source_ids": [obs], "evidence_status": "supported"}))
    bad["evidence_statuses"] = sorted({x["evidence_status"] for x in json.loads(bad["completion"])["main_claims"]})
    assert "causal_from_non_experimental" in _codes(bad)


def test_detects_supported_claim_from_citation_only(rows):
    row = next(r for r in rows if any(rec["study_design"] == "citation" for rec in r["records"]))
    cid = next(rec["id"] for rec in row["records"] if rec["study_design"] == "citation")
    bad = _mutate_completion(row, lambda c: c["main_claims"].append(
        {"claim": "The method works well", "source_ids": [cid], "evidence_status": "supported"}))
    bad["evidence_statuses"] = sorted({x["evidence_status"] for x in json.loads(bad["completion"])["main_claims"]})
    assert "supported_without_evidence" in _codes(bad)


def test_detects_duplicates(rows):
    issues, _ = dataset_checks([rows[0], copy.deepcopy(rows[0])])
    codes = {i.code for i in issues}
    assert {"duplicate_example_id", "duplicate_prompt"} <= codes


def test_detects_missing_field(rows):
    bad = copy.deepcopy(rows[0])
    del bad["source_ids"]
    assert "missing_field" in _codes(bad)
