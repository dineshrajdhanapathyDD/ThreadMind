"""Offline tests for the approval gate and helpers (no network, no key needed)."""
import json

import pytest

from threadmind import adaption_client, adaption_workflow as wf
from threadmind.dataset.adapted import rebuild_rows
from threadmind.dataset.generator import generate_seed


@pytest.fixture()
def tmp_estimates(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "ESTIMATES", tmp_path / "estimates")
    return tmp_path


def test_paid_op_refused_without_quote(tmp_estimates):
    with pytest.raises(wf.ApprovalError, match="No estimate"):
        wf.require_approval("invent", {"rows": 100}, approved=True)


def test_paid_op_refused_when_params_change(tmp_estimates):
    wf.save_quote("invent", {"rows": 100}, {"estimated_credits": 1})
    with pytest.raises(wf.ApprovalError, match="differ"):
        wf.require_approval("invent", {"rows": 200}, approved=True)


def test_paid_op_refused_without_execute(tmp_estimates):
    wf.save_quote("invent", {"rows": 100}, {"estimated_credits": 1})
    with pytest.raises(wf.ApprovalError, match="approval"):
        wf.require_approval("invent", {"rows": 100}, approved=False)


def test_paid_op_allowed_with_matching_quote_and_execute(tmp_estimates):
    wf.save_quote("invent", {"rows": 100}, {"estimated_credits": 1})
    assert wf.require_approval("invent", {"rows": 100}, approved=True)["params_hash"] == wf.params_hash({"rows": 100})


def test_missing_key_raises_and_is_not_printed(monkeypatch, capsys):
    monkeypatch.setattr(adaption_client, "load_env", lambda *a, **k: False)
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    with pytest.raises(adaption_client.MissingAPIKey):
        adaption_client.get_client()
    result = adaption_client.connection_test()
    assert not result.ok and not result.key["key_present"]


def test_connection_result_never_contains_key(monkeypatch):
    secret = "sk-test-SECRET-123456"
    monkeypatch.setenv("ADAPTION_API_KEY", secret)
    assert secret not in json.dumps(adaption_client.key_status())
    assert adaption_client._describe_error(RuntimeError(f"bad {secret}")).count(secret) == 0


def test_rebuild_rows_matches_seed_by_original_prompt():
    seed = generate_seed()[:3]
    downloaded = [{"original_prompt": r["prompt"], "enhanced_prompt": r["prompt"],
                   "original_completion": r["completion"], "enhanced_completion": r["completion"]} for r in seed]
    downloaded.append({"enhanced_prompt": "new", "enhanced_completion": "{}"})
    rows, summary = rebuild_rows(downloaded, seed, "v-test")
    assert summary["matched_to_seed"] == 3 and summary["unmatched_rows"] == 1
    assert summary["completion_changed"] == 0 and summary["label_or_status_drift_vs_seed"] == 0
    assert rows[0]["seed_example_id"] == seed[0]["example_id"]
