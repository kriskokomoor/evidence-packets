import importlib.util
import inspect
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
APPARATUS = ROOT / "research/rq1_local/v02_execution_apparatus"


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, APPARATUS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


a = load("execution_apparatus_tests", "subject_apparatus.py")
d = load("diagnostic_runner_tests", "diagnostic_runner.py")


def pair(scenario="rq1l-008", repetition=1):
    return {
        "pair_id": f"pair-{scenario}-{repetition:02d}",
        "scenario_id": scenario,
        "repetition": repetition,
        "execution_id": f"exec-{scenario}-{repetition:02d}",
        "trials": [],
    }


def valid_preflight_result(tmp_path):
    p = pair()
    work = tmp_path / "work"
    work.mkdir()
    (work / "task-events.jsonl").write_text(
        '{"state":"failed","task_id":"preflight"}\n'
        '{"state":"failed","task_id":"preflight"}\n'
    )
    return {
        "pair": p,
        "started_at": "2026-08-25T00:00:00+00:00",
        "ended_at": "2026-08-25T00:00:01+00:00",
        "airflow_returncode": 1,
        "airflow_output": "run_id=manual__2026-08-25T00:00:00+00:00 state=failed\n",
        "work": work,
    }


def test_all_twelve_scenario_drivers_are_concrete():
    assert {f"rq1l-{i:03d}" for i in range(1, 13)} == {
        key for key in (f"rq1l-{i:03d}" for i in range(1, 13)) if a.scenario_config(key)
    }


def test_scenario_fixtures_match_defined_operational_conditions():
    assert "drop table" in a.setup_sql("rq1l-002")
    assert "rename column" in a.setup_sql("rq1l-005")
    assert "null" in a.setup_sql("rq1l-006").lower()
    assert "values (1,40)" in a.setup_sql("rq1l-007")
    assert "revoke select" in a.setup_sql("rq1l-012")


def test_qualification_case_cannot_be_a_binding():
    with pytest.raises(ValueError, match="unsupported or qualification"):
        a.scenario_config("q-a7f3")


def test_collector_is_scenario_blind_by_interface():
    assert list(inspect.signature(a.collect_raw_execution).parameters) == ["result"]
    source = inspect.getsource(a.collect_raw_execution)
    assert "scenario_config" not in source and "expected_" not in source


def test_real_execution_identity_enters_canonical_capture(tmp_path):
    result = valid_preflight_result(tmp_path)
    captured = a.protocol.capture(a.collect_raw_execution(result))
    assert captured["evidence"]["execution"]["execution_id"] == result["pair"]["execution_id"]


def test_atomic_binding_write_and_overwrite_rejection(tmp_path):
    path = tmp_path / "binding.json"
    a.atomic_json(path, {"pair_id": "p"})
    assert json.loads(path.read_text()) == {"pair_id": "p"}
    assert not list(tmp_path.glob(".partial-*"))
    with pytest.raises(FileExistsError):
        a.atomic_json(path, {"pair_id": "different"})


def test_valid_binding_shares_capture_and_hashes_both_presentations(tmp_path):
    state = tmp_path / "state"
    binding = a.build_binding(valid_preflight_result(tmp_path), state)
    assert binding["validity_status"] == "READY_FOR_DIAGNOSIS"
    assert binding["canonical_capture_hash"]
    assert set(binding["presentations"]) == {"conventional", "packet"}
    for value in binding["presentations"].values():
        assert len(value["sha256"]) == 64


def test_missing_binding_rejected_before_diagnosis(tmp_path):
    manifest = {"pairs": [pair()]}
    with pytest.raises(FileNotFoundError, match="binding not ready"):
        d.eligibility_gate(manifest, tmp_path)


def test_valid_binding_is_accepted(tmp_path):
    state = tmp_path / "state"
    result = valid_preflight_result(tmp_path)
    binding = a.build_binding(result, state)
    assert a.validate_binding(state / "bindings" / f"{binding['pair_id']}.json", result["pair"])


@pytest.mark.parametrize("gate", ["leakage", "equivalence"])
def test_failed_gate_blocks_eligibility(tmp_path, gate):
    state = tmp_path / "state"
    result = valid_preflight_result(tmp_path)
    binding = a.build_binding(result, state)
    binding[gate]["passed"] = False
    path = state / "bindings" / f"{binding['pair_id']}.json"
    path.write_bytes(a.canonical(binding))
    with pytest.raises(ValueError, match="eligibility"):
        a.validate_binding(path, result["pair"])


def test_stale_presentation_hash_blocks_eligibility(tmp_path):
    state = tmp_path / "state"
    result = valid_preflight_result(tmp_path)
    binding = a.build_binding(result, state)
    binding["presentations"]["packet"]["sha256"] = "0" * 64
    path = state / "bindings" / f"{binding['pair_id']}.json"
    path.write_bytes(a.canonical(binding))
    with pytest.raises(ValueError, match="missing or stale"):
        a.validate_binding(path, result["pair"])


def test_hosted_artifact_cannot_enter_binding(tmp_path):
    state = tmp_path / "state"
    result = valid_preflight_result(tmp_path)
    binding = a.build_binding(result, state)
    binding["environment_identity_ref"] = "research/rq1/hosted.json"
    path = state / "bindings" / f"{binding['pair_id']}.json"
    path.write_bytes(a.canonical(binding))
    with pytest.raises(ValueError, match="hosted"):
        a.validate_binding(path, result["pair"])


def test_repetitions_have_unique_frozen_execution_identities():
    pairs = a.manifest_pairs()
    ids = [item["execution_id"] for item in pairs]
    assert len(ids) == len(set(ids)) == 60
    assert all(len({p["execution_id"] for p in pairs if p["scenario_id"] == scenario}) == 5 for scenario in {p["scenario_id"] for p in pairs})


def test_reset_uses_unique_ephemeral_container_and_forced_cleanup():
    source = inspect.getsource(a.ScenarioDriver.execute)
    assert '"docker", "rm"' not in source
    assert 'docker("rm", "--force", container' in source
    assert '"rq1-subject-" + execution_id' in source


def test_corpus_generation_contains_no_diagnostic_call():
    source = inspect.getsource(a)
    assert "/v1/chat/completions" not in source
    assert "llama" not in source.lower()
