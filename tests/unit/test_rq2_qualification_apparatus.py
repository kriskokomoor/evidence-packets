from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import jsonschema
import pytest

from evidence_packets.rq1.diagnosis import (
    DiagnosticClaim,
    DiagnosticOutput,
    _diagnostic_schema,
)
from evidence_packets.rq1.references import EvidenceReference
from evidence_packets.rq2.qualification_apparatus import (
    AmbiguousProviderOutcome,
    DefinitelyNotExecuted,
    ExecutionClassification,
    LocalProcessingFailure,
    ProviderSuccess,
    UnpersistedProviderSuccess,
    classify_persisted_attempt,
    execute_provider_once,
    execute_with_bounded_retry,
    make_attempt_intent,
    normalize_diagnostic_output,
    reconcile_after_restart,
    recover_persisted_response,
)
from evidence_packets.util import canonical_json, sha256_bytes


def _output() -> DiagnosticOutput:
    reference = EvidenceReference(
        "synthetic status",
        "synthetic-canary",
        "canary.json",
        "/status",
        "unavailable",
    )
    return DiagnosticOutput(
        "Synthetic widget unavailable",
        0.75,
        False,
        (reference,),
        ("Synthetic widget healthy",),
        (DiagnosticClaim("Synthetic status is unavailable", (reference,)),),
    )


def _provider_body() -> str:
    output = normalize_diagnostic_output(_output())
    return json.dumps(
        {
            "candidates": [{"content": {"parts": [{"text": json.dumps(output)}]}}],
            "modelVersion": "canary-model-version",
            "responseId": "canary-response-id",
            "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 7},
        },
        sort_keys=True,
    )


def _success() -> ProviderSuccess:
    return ProviderSuccess(
        _provider_body(),
        {"x-request-id": "canary-http-request"},
        "gemini-3.1-flash-lite",
        "3.1-flash-lite-canary",
        "canary-response-id",
        "canary-http-request",
        11,
        7,
        0.25,
    )


def _intent(attempt_number: int = 1, **extra: object) -> dict:
    return make_attempt_intent(
        event_id="synthetic-canary",
        attempt_number=attempt_number,
        requested_provider="google-gemini-generate-content-v1beta",
        requested_model="gemini-3.1-flash-lite",
        request_payload_sha256="sha256:synthetic-payload",
        watermark="SYNTHETIC NON-STUDY CANARY",
        **extra,
    )


def test_json_normalization_repairs_exact_tuple_array_boundary():
    raw = asdict(_output())
    assert isinstance(raw["supporting_references"], tuple)
    assert isinstance(raw["alternatives_considered"], tuple)
    assert isinstance(raw["factual_claims"], tuple)
    assert isinstance(raw["factual_claims"][0]["supporting_references"], tuple)
    with pytest.raises(jsonschema.ValidationError, match="is not of type 'array'"):
        jsonschema.validate(raw, _diagnostic_schema())

    normalized = normalize_diagnostic_output(_output())
    assert isinstance(normalized["supporting_references"], list)
    assert isinstance(normalized["alternatives_considered"], list)
    assert isinstance(normalized["factual_claims"], list)
    assert isinstance(normalized["factual_claims"][0]["supporting_references"], list)
    jsonschema.validate(normalized, _diagnostic_schema())
    assert normalized == json.loads(json.dumps(raw))


@pytest.mark.parametrize("failure_stage", ["schema", "resolver", "grader"])
def test_provider_response_precedes_processing_and_local_recovery_never_reinvokes(
    tmp_path: Path, failure_stage: str
):
    calls = 0
    resolver_attempts = 0
    grader_attempts = 0

    def invoke() -> ProviderSuccess:
        nonlocal calls
        calls += 1
        return _success()

    def resolver(output: DiagnosticOutput) -> dict:
        nonlocal resolver_attempts
        resolver_attempts += 1
        if failure_stage == "resolver" and resolver_attempts == 1:
            raise RuntimeError("simulated local resolver failure")
        return {"resolved": len(output.supporting_references)}

    def grader(output: DiagnosticOutput, resolution: dict) -> dict:
        nonlocal grader_attempts
        grader_attempts += 1
        if failure_stage == "grader" and grader_attempts == 1:
            raise RuntimeError("simulated local grader failure")
        return {
            "executed": True,
            "diagnosis_preserved": output.diagnosis_text,
            **resolution,
        }

    request_root = tmp_path / "request"
    first_schema = (
        {"type": "object", "required": ["deliberately_missing_canary_field"]}
        if failure_stage == "schema"
        else None
    )
    with pytest.raises(LocalProcessingFailure):
        execute_provider_once(
            request_root,
            _intent(),
            invoke,
            resolver=resolver,
            grader=grader,
            schema=first_schema,
        )

    persisted_before_recovery = (request_root / "provider-response.json").read_bytes()
    assert calls == 1
    assert (request_root / "normalized-output-001.json").exists()
    assert (request_root / "processing-attempt-001.json").exists()

    completion = recover_persisted_response(
        request_root,
        resolver=resolver,
        grader=grader,
    )
    assert calls == 1
    assert completion["local_recovery"] is True
    assert completion["additional_provider_inference"] is False
    assert (
        request_root / "provider-response.json"
    ).read_bytes() == persisted_before_recovery
    first = json.loads((request_root / "normalized-output-001.json").read_text())
    second = json.loads((request_root / "normalized-output-002.json").read_text())
    assert first["normalized_output_sha256"] == second["normalized_output_sha256"]
    assert first["normalized_output"] == second["normalized_output"]


def test_unpersisted_provider_success_is_terminal_and_not_recoverable(tmp_path: Path):
    calls = 0

    def invoke() -> ProviderSuccess:
        nonlocal calls
        calls += 1
        return _success()

    def fail_response_persistence(_path: Path, _value: object) -> None:
        raise OSError("simulated response persistence failure")

    request_root = tmp_path / "request"
    with pytest.raises(UnpersistedProviderSuccess, match="persistence failure"):
        execute_provider_once(
            request_root,
            _intent(),
            invoke,
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
            response_writer=fail_response_persistence,
        )
    terminal = json.loads(
        (request_root / "terminal-unpersisted-provider-success.json").read_text()
    )
    assert calls == 1
    assert terminal["event_consumed"] is True
    assert terminal["provider_rerequest_permitted"] is False
    assert terminal["qualification_status"] == "INCOMPLETE_INVALID"
    with pytest.raises(FileNotFoundError, match="not recoverable"):
        recover_persisted_response(
            request_root,
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
        )


def test_persisted_provider_content_is_byte_and_canonical_equivalent(tmp_path: Path):
    request_root = tmp_path / "request"
    completion = execute_provider_once(
        request_root,
        _intent(),
        _success,
        resolver=lambda output: {"executed": True},
        grader=lambda output, resolution: {"executed": True},
    )
    persisted = json.loads((request_root / "provider-response.json").read_text())
    assert persisted["response_body_text"] == _provider_body()
    normalized = json.loads(
        (request_root / completion["normalized_output_path"]).read_text()
    )
    assert normalized["normalized_output_sha256"] == sha256_bytes(
        canonical_json(normalized["normalized_output"])
    )


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (TimeoutError("provider timed out"), "provider timed out"),
        (ConnectionResetError("connection dropped"), "connection dropped"),
    ],
)
def test_post_submission_transport_unknown_is_ambiguous_and_consumed(
    tmp_path: Path, error: Exception, message: str
):
    calls = 0

    def invoke() -> ProviderSuccess:
        nonlocal calls
        calls += 1
        raise error

    root = tmp_path / "request"
    with pytest.raises(AmbiguousProviderOutcome, match=message):
        execute_provider_once(
            root,
            _intent(),
            invoke,
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
        )
    assert calls == 1
    assert (
        classify_persisted_attempt(root)
        is ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS
    )
    latest = json.loads(max(root.glob("request-state-*.json")).read_text())
    assert latest["event_consumed"] is True
    assert latest["provider_retry_permitted"] is False


def test_crash_marker_reconciles_to_persisted_ambiguity_without_invocation(
    tmp_path: Path,
):
    root = tmp_path / "request"
    intent = _intent()
    # Simulate process death after the durable submission marker and before a response.
    from evidence_packets.rq2 import qualification_apparatus as apparatus

    apparatus._atomic_write_new(root / "intent.json", intent)
    apparatus._record_state(
        root,
        intent,
        apparatus.ProviderCallState.PREPARED,
        ExecutionClassification.DEFINITELY_NOT_EXECUTED,
    )
    apparatus._record_state(
        root,
        intent,
        apparatus.ProviderCallState.SUBMISSION_ATTEMPTED,
        ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS,
        submission_marker=True,
    )

    assert reconcile_after_restart(root) is ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS
    assert reconcile_after_restart(root) is ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS
    states = [json.loads(path.read_text())["state"] for path in root.glob("request-state-*.json")]
    assert states.count("OUTCOME_AMBIGUOUS") == 1


def test_restart_before_submission_marker_remains_definitely_not_executed(
    tmp_path: Path,
):
    root = tmp_path / "request"
    intent = _intent()
    from evidence_packets.rq2 import qualification_apparatus as apparatus

    apparatus._atomic_write_new(root / "intent.json", intent)
    apparatus._record_state(
        root,
        intent,
        apparatus.ProviderCallState.PREPARED,
        ExecutionClassification.DEFINITELY_NOT_EXECUTED,
    )
    assert reconcile_after_restart(root) is ExecutionClassification.DEFINITELY_NOT_EXECUTED


def test_explicit_pre_inference_rejection_is_the_only_post_marker_retry_class(
    tmp_path: Path,
):
    root = tmp_path / "request"
    with pytest.raises(DefinitelyNotExecuted, match="rejected before inference"):
        execute_provider_once(
            root,
            _intent(),
            lambda: (_ for _ in ()).throw(
                DefinitelyNotExecuted("provider rejected before inference")
            ),
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
        )
    assert (
        classify_persisted_attempt(root)
        is ExecutionClassification.DEFINITELY_NOT_EXECUTED
    )


def test_local_failure_before_invocation_is_definitely_not_executed(tmp_path: Path):
    calls = 0

    def invoke() -> ProviderSuccess:
        nonlocal calls
        calls += 1
        return _success()

    root = tmp_path / "request"
    with pytest.raises(DefinitelyNotExecuted, match="bad local payload"):
        execute_provider_once(
            root,
            _intent(),
            invoke,
            pre_submission_check=lambda: (_ for _ in ()).throw(
                ValueError("bad local payload")
            ),
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
        )
    assert calls == 0
    assert classify_persisted_attempt(root) is ExecutionClassification.DEFINITELY_NOT_EXECUTED


@pytest.mark.parametrize("request_kind", ["canary", "qualification"])
def test_retry_loop_retries_only_definitely_not_executed(
    tmp_path: Path, request_kind: str
):
    calls = 0

    def invoke() -> ProviderSuccess:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise DefinitelyNotExecuted("affirmative pre-inference rejection")
        return _success()

    execute_with_bounded_retry(
        tmp_path / request_kind,
        lambda attempt: _intent(attempt, request_kind=request_kind),
        invoke,
        resolver=lambda output: {},
        grader=lambda output, resolution: {},
        maximum_retries=1,
    )
    assert calls == 2


@pytest.mark.parametrize("request_kind", ["canary", "qualification"])
def test_ambiguity_mechanically_prevents_second_provider_invocation(
    tmp_path: Path, request_kind: str
):
    calls = 0

    def invoke() -> ProviderSuccess:
        nonlocal calls
        calls += 1
        raise TimeoutError("unknown provider outcome")

    with pytest.raises(AmbiguousProviderOutcome):
        execute_with_bounded_retry(
            tmp_path / request_kind,
            lambda attempt: _intent(attempt, request_kind=request_kind),
            invoke,
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
            maximum_retries=1,
        )
    assert calls == 1


def test_persisted_response_hash_mismatch_blocks_recovery(tmp_path: Path):
    root = tmp_path / "request"
    with pytest.raises(LocalProcessingFailure):
        execute_provider_once(
            root,
            _intent(),
            _success,
            schema={"type": "object", "required": ["missing"]},
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
        )
    response_path = root / "provider-response.json"
    response = json.loads(response_path.read_text())
    response["response_body_text"] += " "
    response_path.write_text(json.dumps(response))
    with pytest.raises(ValueError, match="hash mismatch"):
        recover_persisted_response(
            root,
            resolver=lambda output: {},
            grader=lambda output, resolution: {},
        )
