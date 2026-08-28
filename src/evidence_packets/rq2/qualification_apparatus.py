from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

import jsonschema

from evidence_packets.rq1.diagnosis import (
    DiagnosticClaim,
    DiagnosticOutput,
    _diagnostic_schema,
    _reference,
)
from evidence_packets.util import canonical_json, sha256_bytes


@dataclass(frozen=True)
class ProviderSuccess:
    """Complete provider evidence returned from one successful external request."""

    response_body_text: str
    response_headers: dict[str, str]
    requested_model: str
    returned_model: str | None
    provider_response_id: str | None
    http_request_id: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_seconds: float


class LocalProcessingFailure(RuntimeError):
    """The immutable provider response exists; deterministic local replay is allowed."""


class UnpersistedProviderSuccess(RuntimeError):
    """The provider succeeded but its response was not persisted; the event is consumed."""


class DefinitelyNotExecuted(RuntimeError):
    """Positive evidence proves that provider inference did not occur; retry may be allowed."""


class AmbiguousProviderOutcome(RuntimeError):
    """Submission may have occurred, so the event is consumed and must not be retried."""


class ProviderCallState(StrEnum):
    PREPARED = "PREPARED"
    NOT_SENT = "NOT_SENT"
    SUBMISSION_ATTEMPTED = "SUBMISSION_ATTEMPTED"
    DEFINITIVELY_REJECTED_PRE_INFERENCE = "DEFINITIVELY_REJECTED_PRE_INFERENCE"
    RESPONSE_RECEIVED = "RESPONSE_RECEIVED"
    RESPONSE_PERSISTED = "RESPONSE_PERSISTED"
    OUTCOME_AMBIGUOUS = "OUTCOME_AMBIGUOUS"
    LOCAL_PROCESSING = "LOCAL_PROCESSING"
    COMPLETE = "COMPLETE"


class ExecutionClassification(StrEnum):
    DEFINITELY_NOT_EXECUTED = "DEFINITELY_NOT_EXECUTED"
    DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED = (
        "DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED"
    )
    AMBIGUOUS_EXECUTION_STATUS = "AMBIGUOUS_EXECUTION_STATUS"


def normalize_json_value(value: Any) -> Any:
    """Return the JSON data model without changing values or collection ordering."""
    return json.loads(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def normalize_diagnostic_output(output: DiagnosticOutput) -> dict[str, Any]:
    return normalize_json_value(asdict(output))


def diagnostic_output_from_gemini_response(response_body_text: str) -> DiagnosticOutput:
    body = json.loads(response_body_text)
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    value = json.loads(text)
    return DiagnosticOutput(
        value["diagnosis_text"],
        value["confidence"],
        value["abstain"],
        tuple(_reference(item) for item in value["supporting_references"]),
        tuple(value["alternatives_considered"]),
        tuple(
            DiagnosticClaim(
                item["text"],
                tuple(
                    _reference(reference) for reference in item["supporting_references"]
                ),
            )
            for item in value["factual_claims"]
        ),
    )


def _atomic_write_new(path: Path, value: Any) -> None:
    if path.exists():
        raise FileExistsError(
            f"refusing to overwrite immutable qualification artifact: {path}"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    if temporary.exists():
        raise FileExistsError(f"stale temporary qualification artifact: {temporary}")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def _attempt_identity(intent: dict[str, Any]) -> dict[str, Any]:
    required = (
        "event_id",
        "attempt_number",
        "requested_provider",
        "requested_model",
        "request_payload_sha256",
        "attempt_uuid",
    )
    missing = [key for key in required if key not in intent]
    if missing:
        raise ValueError(f"intent lacks attempt identity fields: {', '.join(missing)}")
    return {key: intent[key] for key in required}


def _record_state(
    request_root: Path,
    intent: dict[str, Any],
    state: ProviderCallState,
    classification: ExecutionClassification,
    **details: Any,
) -> Path:
    existing = sorted(request_root.glob("request-state-*.json"))
    path = request_root / f"request-state-{len(existing) + 1:03d}-{state}.json"
    _atomic_write_new(
        path,
        {
            "schema_version": "rq2-provider-attempt-state-v1",
            **_attempt_identity(intent),
            "state": state,
            "execution_classification": classification,
            "recorded_at_utc": datetime.now(UTC).isoformat(),
            "immutable": True,
            **details,
        },
    )
    return path


def _load_intent(request_root: Path) -> dict[str, Any]:
    return json.loads((request_root / "intent.json").read_text())


def classify_persisted_attempt(request_root: Path) -> ExecutionClassification:
    """Mechanically classify an attempt from its immutable durable records."""
    states = sorted(request_root.glob("request-state-*.json"))
    if not states:
        raise FileNotFoundError("attempt has no persisted request state")
    names = {json.loads(path.read_text())["state"] for path in states}
    if ProviderCallState.DEFINITIVELY_REJECTED_PRE_INFERENCE in names:
        return ExecutionClassification.DEFINITELY_NOT_EXECUTED
    if ProviderCallState.NOT_SENT in names and ProviderCallState.SUBMISSION_ATTEMPTED not in names:
        return ExecutionClassification.DEFINITELY_NOT_EXECUTED
    if names & {
        ProviderCallState.RESPONSE_RECEIVED,
        ProviderCallState.RESPONSE_PERSISTED,
        ProviderCallState.LOCAL_PROCESSING,
        ProviderCallState.COMPLETE,
    }:
        return ExecutionClassification.DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED
    if names & {
        ProviderCallState.SUBMISSION_ATTEMPTED,
        ProviderCallState.OUTCOME_AMBIGUOUS,
    }:
        return ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS
    return ExecutionClassification.DEFINITELY_NOT_EXECUTED


def reconcile_after_restart(request_root: Path) -> ExecutionClassification:
    """Persist ambiguity for an abandoned in-flight attempt; never calls a provider."""
    classification = classify_persisted_attempt(request_root)
    if classification is ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS:
        states = sorted(request_root.glob("request-state-*.json"))
        names = {json.loads(path.read_text())["state"] for path in states}
        if ProviderCallState.OUTCOME_AMBIGUOUS not in names:
            _record_state(
                request_root,
                _load_intent(request_root),
                ProviderCallState.OUTCOME_AMBIGUOUS,
                classification,
                reason="restart found submission marker without response or definitive rejection",
                event_consumed=True,
                provider_retry_permitted=False,
            )
    return classification


def _provider_evidence(success: ProviderSuccess) -> dict[str, Any]:
    body_bytes = success.response_body_text.encode()
    return {
        "schema_version": "rq2-provider-response-evidence-v1",
        "response_body_text": success.response_body_text,
        "response_body_sha256": "sha256:" + hashlib.sha256(body_bytes).hexdigest(),
        "response_headers": success.response_headers,
        "requested_model": success.requested_model,
        "returned_model": success.returned_model,
        "provider_response_id": success.provider_response_id,
        "http_request_id": success.http_request_id,
        "input_tokens": success.input_tokens,
        "output_tokens": success.output_tokens,
        "latency_seconds": success.latency_seconds,
        "immutable": True,
    }


def _next_attempt(request_root: Path) -> tuple[int, Path]:
    existing = sorted(request_root.glob("processing-attempt-*.json"))
    ordinal = len(existing) + 1
    return ordinal, request_root / f"processing-attempt-{ordinal:03d}.json"


def _process_persisted(
    request_root: Path,
    *,
    decode: Callable[[str], DiagnosticOutput],
    resolver: Callable[[DiagnosticOutput], Any],
    grader: Callable[[DiagnosticOutput, Any], Any],
    schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    intent = _load_intent(request_root)
    _record_state(
        request_root,
        intent,
        ProviderCallState.LOCAL_PROCESSING,
        ExecutionClassification.DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED,
    )
    response_path = request_root / "provider-response.json"
    response = json.loads(response_path.read_text())
    response_text = response["response_body_text"]
    expected_hash = response["response_body_sha256"]
    actual_hash = "sha256:" + hashlib.sha256(response_text.encode()).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError("persisted provider response hash mismatch")

    attempt_ordinal, attempt_path = _next_attempt(request_root)
    normalized = normalize_diagnostic_output(decode(response_text))
    normalized_hash = sha256_bytes(canonical_json(normalized))
    normalized_path = request_root / f"normalized-output-{attempt_ordinal:03d}.json"
    _atomic_write_new(
        normalized_path,
        {
            "normalized_output": normalized,
            "normalized_output_sha256": normalized_hash,
            "provider_response_sha256": expected_hash,
            "semantic_transform": "JSON data-model normalization only",
        },
    )
    try:
        jsonschema.validate(normalized, schema or _diagnostic_schema())
        resolver_result = resolver(decode(response_text))
        grader_result = grader(decode(response_text), resolver_result)
        completion = {
            "status": "COMPLETED",
            "processing_attempt": attempt_ordinal,
            "provider_response_sha256": expected_hash,
            "normalized_output_sha256": normalized_hash,
            "normalized_output_path": str(normalized_path.name),
            "resolver_result": normalize_json_value(resolver_result),
            "grader_result": normalize_json_value(grader_result),
            "local_recovery": attempt_ordinal > 1,
            "additional_provider_inference": False,
        }
        _atomic_write_new(
            attempt_path,
            {
                "status": "PASS",
                "processing_attempt": attempt_ordinal,
                "provider_response_sha256": expected_hash,
                "normalized_output_sha256": normalized_hash,
            },
        )
        _atomic_write_new(request_root / "completion.json", completion)
        _record_state(
            request_root,
            intent,
            ProviderCallState.COMPLETE,
            ExecutionClassification.DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED,
        )
        return completion
    except Exception as error:
        _atomic_write_new(
            attempt_path,
            {
                "status": "FAILED_LOCAL_PROCESSING",
                "processing_attempt": attempt_ordinal,
                "provider_response_sha256": expected_hash,
                "normalized_output_sha256": normalized_hash,
                "error_type": type(error).__name__,
                "error": str(error),
                "provider_response_remains_immutable": True,
                "local_recovery_permitted": True,
            },
        )
        raise LocalProcessingFailure(str(error)) from error


def execute_provider_once(
    request_root: Path,
    intent: dict[str, Any],
    invoke_provider: Callable[[], ProviderSuccess],
    *,
    decode: Callable[[str], DiagnosticOutput] = diagnostic_output_from_gemini_response,
    resolver: Callable[[DiagnosticOutput], Any],
    grader: Callable[[DiagnosticOutput, Any], Any],
    schema: dict[str, Any] | None = None,
    response_writer: Callable[[Path, Any], None] = _atomic_write_new,
    pre_submission_check: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Invoke once, persist complete provider evidence, then process locally."""
    persisted_intent = {
        **intent,
        "processing_state": "INTENT_PERSISTED_BEFORE_PROVIDER_CALL",
        "provider_requests_authorized": 1,
    }
    _attempt_identity(persisted_intent)
    _atomic_write_new(
        request_root / "intent.json",
        persisted_intent,
    )
    _record_state(
        request_root,
        persisted_intent,
        ProviderCallState.PREPARED,
        ExecutionClassification.DEFINITELY_NOT_EXECUTED,
    )
    try:
        if pre_submission_check is not None:
            pre_submission_check()
    except Exception as error:
        _record_state(
            request_root,
            persisted_intent,
            ProviderCallState.NOT_SENT,
            ExecutionClassification.DEFINITELY_NOT_EXECUTED,
            error_type=type(error).__name__,
            error=str(error),
            provider_retry_permitted=True,
        )
        raise DefinitelyNotExecuted(str(error)) from error
    _record_state(
        request_root,
        persisted_intent,
        ProviderCallState.SUBMISSION_ATTEMPTED,
        ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS,
        submission_marker=True,
    )
    try:
        success = invoke_provider()
    except DefinitelyNotExecuted as error:
        _record_state(
            request_root,
            persisted_intent,
            ProviderCallState.DEFINITIVELY_REJECTED_PRE_INFERENCE,
            ExecutionClassification.DEFINITELY_NOT_EXECUTED,
            positive_pre_inference_rejection_evidence=True,
            error=str(error),
            provider_retry_permitted=True,
        )
        raise
    except Exception as error:
        _record_state(
            request_root,
            persisted_intent,
            ProviderCallState.OUTCOME_AMBIGUOUS,
            ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS,
            error_type=type(error).__name__,
            error=str(error),
            event_consumed=True,
            provider_retry_permitted=False,
            qualification_status="INCOMPLETE_INVALID",
            stage_a_cycle_must_close=True,
        )
        raise AmbiguousProviderOutcome(str(error)) from error
    _record_state(
        request_root,
        persisted_intent,
        ProviderCallState.RESPONSE_RECEIVED,
        ExecutionClassification.DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED,
    )
    evidence = _provider_evidence(success)
    try:
        response_writer(request_root / "provider-response.json", evidence)
    except Exception as error:
        _atomic_write_new(
            request_root / "terminal-unpersisted-provider-success.json",
            {
                "status": "TERMINAL_UNPERSISTED_PROVIDER_SUCCESS",
                "event_consumed": True,
                "provider_rerequest_permitted": False,
                "qualification_status": "INCOMPLETE_INVALID",
                "error_type": type(error).__name__,
                "error": str(error),
            },
        )
        raise UnpersistedProviderSuccess(str(error)) from error
    _record_state(
        request_root,
        persisted_intent,
        ProviderCallState.RESPONSE_PERSISTED,
        ExecutionClassification.DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED,
        response_body_sha256=evidence["response_body_sha256"],
    )
    return _process_persisted(
        request_root,
        decode=decode,
        resolver=resolver,
        grader=grader,
        schema=schema,
    )


def recover_persisted_response(
    request_root: Path,
    *,
    decode: Callable[[str], DiagnosticOutput] = diagnostic_output_from_gemini_response,
    resolver: Callable[[DiagnosticOutput], Any],
    grader: Callable[[DiagnosticOutput, Any], Any],
    schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Replay deterministic local processing without any provider-call capability."""
    if not (request_root / "provider-response.json").is_file():
        raise FileNotFoundError(
            "no persisted provider response; event is not recoverable"
        )
    if (request_root / "completion.json").exists():
        raise FileExistsError("qualification request is already complete")
    return _process_persisted(
        request_root,
        decode=decode,
        resolver=resolver,
        grader=grader,
        schema=schema,
    )


def execute_with_bounded_retry(
    attempts_root: Path,
    intent_for_attempt: Callable[[int], dict[str, Any]],
    invoke_provider: Callable[[], ProviderSuccess],
    *,
    resolver: Callable[[DiagnosticOutput], Any],
    grader: Callable[[DiagnosticOutput, Any], Any],
    maximum_retries: int,
    decode: Callable[[str], DiagnosticOutput] = diagnostic_output_from_gemini_response,
    schema: dict[str, Any] | None = None,
    pre_submission_check: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Retry only attempts proven not executed; ambiguity and success are terminal."""
    for attempt_number in range(1, maximum_retries + 2):
        request_root = attempts_root / f"attempt-{attempt_number:03d}"
        try:
            return execute_provider_once(
                request_root,
                intent_for_attempt(attempt_number),
                invoke_provider,
                decode=decode,
                resolver=resolver,
                grader=grader,
                schema=schema,
                pre_submission_check=pre_submission_check,
            )
        except DefinitelyNotExecuted:
            if attempt_number > maximum_retries:
                raise
    raise AssertionError("bounded retry loop exhausted without a terminal outcome")


def make_attempt_intent(
    *,
    event_id: str,
    attempt_number: int,
    requested_provider: str,
    requested_model: str,
    request_payload_sha256: str,
    **extra: Any,
) -> dict[str, Any]:
    """Create the immutable identity carried by every state transition."""
    return {
        "event_id": event_id,
        "attempt_number": attempt_number,
        "requested_provider": requested_provider,
        "requested_model": requested_model,
        "request_payload_sha256": request_payload_sha256,
        "attempt_uuid": str(uuid4()),
        **extra,
    }
