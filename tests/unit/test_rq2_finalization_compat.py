from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

import evidence_packets.rq2.finalization_compat as compat
import evidence_packets.rq2.finalize_primary as finalizer


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def _synthetic_cycle2_run(root: Path) -> None:
    order = compat._load(compat.ORDER)["order"]
    manifest = compat._load(compat.EXECUTION_MANIFEST)
    requests = {
        arm["request_id"]: (event, arm)
        for event in manifest["events"]
        for arm in event["arms"]
    }
    for order_item in order:
        ordinal = order_item["execution_ordinal"]
        request_id = order_item["request_id"]
        event, arm = requests[request_id]
        attempt = root / f"requests/{ordinal:03d}/provider-attempts/attempt-001"
        presentation = compat._load(compat.ROOT / arm["presentation_path"])
        payload_hash = (
            "sha256:" + hashlib.sha256(compat._payload(presentation)).hexdigest()
        )
        context_id = f"context-{ordinal:03d}"
        response_id = f"response-{ordinal:03d}"
        grade = {
            "correct": False,
            "justified_abstention": False,
            "unsupported_assertions": 0,
        }
        observation = {
            "schema_version": "synthetic-cycle-2-observation",
            "completion_status": "COMPLETED",
            "event_id": event["event_id"],
            "arm": "durable" if arm["arm"] == "durable_t0" else "reconstruction",
            "request_id": request_id,
            "execution_ordinal": ordinal,
            "context_id": context_id,
            "provider_response_id": response_id,
            "provider": "google-gemini-generate-content-v1beta",
            "requested_model_identifier": "gemini-3.1-flash-lite",
            "returned_model_version": "gemini-3.1-flash-lite",
            "provider_api_surface": "generativelanguage.googleapis.com/v1beta:generateContent",
            "renderer_identity": compat.RENDERER_IDENTITY,
            "grader_identity": compat.GRADER_IDENTITY,
            "diagnostic_adapter_identity": compat.ADAPTER_IDENTITY,
            "structured_output_valid": True,
            "resolver_executed": True,
            "grader_executed": True,
            "stateless_request": True,
            "tools": [],
            "input_tokens": 1,
            "output_tokens": 1,
            "latency_seconds": 1.0,
            "retry_count": 0,
            "grader_result": grade,
        }
        _write(root / f"requests/{ordinal:03d}/observation.json", observation)
        _write(
            attempt / "intent.json",
            {
                "request_id": request_id,
                "request_payload_sha256": payload_hash,
                "context_id": context_id,
            },
        )
        _write(
            attempt / "provider-response.json",
            {
                "provider_response_id": response_id,
                "returned_model": "gemini-3.1-flash-lite",
            },
        )
        _write(attempt / "completion.json", {"grader_result": {"grade": grade}})
    _write(
        root / "PRIMARY_EXECUTION_COMPLETE.json",
        {"status": "PASS", "requests_completed": 50},
    )


def test_adapter_projection_is_closed_and_deterministic():
    stage_b = compat._load(compat.STAGE_B_CONTRACT)
    first, first_hash = compat.adapter_config_identity(stage_b)
    second, second_hash = compat.adapter_config_identity(stage_b)
    assert first == second
    assert first_hash == second_hash
    assert set(first) == {
        "provider_binding",
        "generation_runtime",
        "failure_policy",
        "persist_complete_response_before_local_processing",
        "scientific_hashes",
        "operational_prep_commit",
        "primary_execution_blob_sha256",
        "adapter_identity",
    }


def test_closed_leakage_matching_is_exact():
    assert compat._scan({"Ground_Truth": "safe"}, compat.GROUND_KEYS, set())
    assert compat._scan("INVALID-SQL", set(), compat.GROUND_TOKENS)
    assert not compat._scan("invalid sql", set(), compat.GROUND_TOKENS)
    assert compat._scan({"arm": "safe"}, compat.FIXTURE_KEYS, set())
    assert not compat._scan({"harmless": "durability"}, set(), compat.FIXTURE_TOKENS)


def test_payload_hash_rejects_symlink_hidden_temp_and_unexpected(tmp_path: Path):
    view = tmp_path / "view"
    view.mkdir()
    for name in compat.PAYLOAD_FILES:
        (view / name).write_text("{}")
    baseline = compat.compatibility_payload_hash(view)
    assert baseline == compat.compatibility_payload_hash(view)
    (view / "VIEW_PROVENANCE.json").write_text("{}")
    assert baseline == compat.compatibility_payload_hash(view)
    (view / ".hidden").write_text("x")
    with pytest.raises(ValueError, match="unexpected"):
        compat.compatibility_payload_hash(view)
    (view / ".hidden").unlink()
    (view / "bad.tmp").write_text("x")
    with pytest.raises(ValueError, match="unexpected"):
        compat.compatibility_payload_hash(view)
    (view / "bad.tmp").unlink()
    (view / "link").symlink_to(view / "EVENT_MANIFEST.json")
    with pytest.raises(ValueError, match="symlink"):
        compat.compatibility_payload_hash(view)


def test_manipulation_verifier_recomputes_all_nine_checks():
    manifest = compat._load(compat.EVENT_MANIFEST)
    execution = compat._load(compat.EXECUTION_MANIFEST)
    event, execution_event = manifest["events"][0], execution["events"][0]
    intents = {}
    for arm in execution_event["arms"]:
        presentation = compat._load(compat.ROOT / arm["presentation_path"])
        intents[arm["request_id"]] = {
            "request_payload_sha256": "sha256:"
            + hashlib.sha256(compat._payload(presentation)).hexdigest()
        }
    result = compat.verify_manipulation(event, execution_event, intents)
    for name in (
        "t0_equivalent",
        "durable_equals_t0",
        "reconstruction_only_expected_changes",
        "unrelated_artifacts_unchanged",
        "same_renderer_schema",
        "ground_truth_isolated",
        "fixture_metadata_isolated",
        "deterministic_replay",
        "provenance_preserved",
    ):
        assert result[name] is True
    intents[execution_event["arms"][0]["request_id"]]["request_payload_sha256"] = (
        "sha256:wrong"
    )
    with pytest.raises(ValueError, match="payload hash mismatch"):
        compat.verify_manipulation(event, execution_event, intents)


def test_materialization_is_one_to_one_deterministic_and_read_only(tmp_path: Path):
    source = tmp_path / "synthetic-run"
    _synthetic_cycle2_run(source)
    before = compat.strict_tree_hash(source / "requests")
    fixed = lambda: datetime(2026, 8, 28, tzinfo=UTC)
    first = compat.materialize(source, tmp_path / "view-a", fixed)
    second = compat.materialize(source, tmp_path / "view-b", fixed)
    assert compat.strict_tree_hash(source / "requests") == before
    assert compat.compatibility_payload_hash(
        first
    ) == compat.compatibility_payload_hash(second)
    assert (
        first / "EVENT_MANIFEST.json"
    ).read_bytes() == compat.EVENT_MANIFEST.read_bytes()
    observations = list(first.glob("observations/*/completion.json"))
    assert len(observations) == 50
    assert all("evidence_completeness" not in path.read_text() for path in observations)
    assert all(
        json.loads(path.read_text())["provider_cost_usd"] is None
        for path in observations
    )
    assert len(list(first.glob("manipulations/*.json"))) == 25
    provenance = json.loads((first / "VIEW_PROVENANCE.json").read_text())
    mapped_targets = {item["target"] for item in provenance["source_to_target"]}
    assert mapped_targets == {
        path.as_posix() for path in compat.compatibility_payload_files(first)
    }
    assert (first / "VIEW_PROVENANCE.json").read_bytes() == (
        second / "VIEW_PROVENANCE.json"
    ).read_bytes()


@pytest.mark.parametrize(
    "mutation, message",
    [("missing", "missing verdict-gating"), ("ambiguous", "ambiguous attempt")],
)
def test_materializer_rejects_missing_or_ambiguous_verdict_inputs(
    tmp_path: Path, mutation: str, message: str
):
    source = tmp_path / "synthetic-run"
    _synthetic_cycle2_run(source)
    request = source / "requests/001"
    if mutation == "missing":
        (request / "observation.json").unlink()
    else:
        original = request / "provider-attempts/attempt-001"
        duplicate = request / "provider-attempts/attempt-002"
        duplicate.mkdir()
        for item in original.iterdir():
            (duplicate / item.name).write_bytes(item.read_bytes())
    with pytest.raises(ValueError, match=message):
        compat.materialize(
            source,
            tmp_path / "view",
            lambda: datetime(2026, 8, 28, tzinfo=UTC),
        )


def test_materializer_module_has_no_network_provider_call_path():
    for module in (compat, finalizer):
        source = Path(module.__file__).read_text()
        for forbidden in ("urllib", "requests.", "http.client", "socket", "urlopen"):
            assert forbidden not in source
