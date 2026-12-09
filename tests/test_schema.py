import copy

import pytest

from threadmind.schemas import load_output_schema, schema_errors

VALID = {
    "research_question": "Does method A beat method B?",
    "main_claims": [{"claim": "A beat B in setting X (5.0 vs 4.0)", "source_ids": ["P001"], "evidence_status": "supported"}],
    "relationships": [{"source_id": "P002", "target_id": "P001", "relationship": "follow_up",
                       "explanation": "P002 follows up P001."}],
    "limitations": [{"limitation": "Single setting", "source_ids": ["P001"]}],
    "contradictions": [],
    "research_progression": [{"step": 1, "source_id": "P001", "description": "2015: first test."}],
    "unresolved_questions": [{"question": "Does it transfer?", "source_ids": []}],
    "overall_confidence": "moderate",
}


def test_schema_is_valid_draft_2020_12():
    assert load_output_schema()["$schema"].endswith("2020-12/schema")


def test_valid_object_passes():
    assert schema_errors(VALID) == []


@pytest.mark.parametrize("mutate, fragment", [
    (lambda o: o.pop("relationships"), "relationships"),
    (lambda o: o.update(extra=1), "Additional properties"),
    (lambda o: o["relationships"][0].update(relationship="agrees"), "agrees"),
    (lambda o: o["main_claims"][0].update(evidence_status="proven"), "proven"),
    (lambda o: o.update(overall_confidence="certain"), "certain"),
    (lambda o: o["main_claims"][0].update(source_ids=[]), "should be non-empty"),
    (lambda o: o["contradictions"].append({"description": "x vs y", "source_ids": ["P001"]}), "is too short"),
    (lambda o: o["research_progression"][0].update(step=0), "less than the minimum"),
    (lambda o: o["main_claims"][0].update(source_ids=["P 001"]), "does not match"),
])
def test_invalid_objects_fail(mutate, fragment):
    obj = copy.deepcopy(VALID)
    mutate(obj)
    errs = schema_errors(obj)
    assert errs, "expected a schema error"
    assert any(fragment in e for e in errs), errs
