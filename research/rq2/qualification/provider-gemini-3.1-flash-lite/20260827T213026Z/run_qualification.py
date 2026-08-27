"""One-time, T0-only RQ2 competence qualification; never constructs a Tn arm."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema

from evidence_packets.rq1.diagnosis import (
    NEUTRAL_TASK,
    OPENAI_SYSTEM_PROMPT,
    DiagnosticInput,
    GeminiGenerateContentBackend,
    IsolatedDiagnosticRunner,
    _diagnostic_schema,
    render_provider_input,
)
from evidence_packets.rq1.gemini_primary_study import _load_pair
from evidence_packets.rq1.gemini_provider_qualification import _model_info, _references
from evidence_packets.util import canonical_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[5]
RUN = Path(__file__).resolve().parent
MODEL = "gemini-3.1-flash-lite"
PROVIDER = "google-gemini-generate-content-v1beta"
API_SURFACE = "generativelanguage.googleapis.com/v1beta:generateContent"
SUBJECT_VERSION = (
    "gemini-generate-content-gemini-3.1-flash-lite-rq2-t0-qualification-v1"
)
MANIFEST = ROOT / "research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json"
PLAN = ROOT / "research/rq1/study/STUDY_PLAN.json"
TRUTH = ROOT / "research/rq1/study/_private/ground-truth.json"
MAX_TRANSIENT_RETRIES = 1
PACE_SECONDS = 2
INPUT_USD_PER_MILLION = 0.25
OUTPUT_USD_PER_MILLION = 1.50
TRANSIENT_MARKERS = (
    "http 408",
    "http 429",
    "http 500",
    "http 502",
    "http 503",
    "http 504",
)


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FrozenRQ2GeminiBackend(GeminiGenerateContentBackend):
    """Gemini backend with the exact Stage-A-pinned generation fields."""

    @staticmethod
    def request_payload(
        task: str, content: Any, *, include_generation: bool
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": OPENAI_SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": render_provider_input(task, content)}],
                }
            ],
        }
        if include_generation:
            payload["generationConfig"] = {
                "candidateCount": 1,
                "temperature": 1.0,
                "topP": 0.95,
                "topK": 64,
                "maxOutputTokens": 2000,
                "responseMimeType": "application/json",
                "responseJsonSchema": _diagnostic_schema(),
            }
        return payload


def _backend() -> FrozenRQ2GeminiBackend:
    return FrozenRQ2GeminiBackend(
        timeout_seconds=180,
        model=MODEL,
        subject_version=SUBJECT_VERSION,
    )


def _invoke(run_id: str, presentation: dict[str, Any]) -> tuple[Any, int]:
    last_error: Exception | None = None
    for retry_count in range(MAX_TRANSIENT_RETRIES + 1):
        try:
            return IsolatedDiagnosticRunner(_backend()).run(
                DiagnosticInput(run_id, NEUTRAL_TASK, presentation)
            ), retry_count
        except RuntimeError as error:
            last_error = error
            transient = any(
                marker in str(error).casefold() for marker in TRANSIENT_MARKERS
            )
            if retry_count == MAX_TRANSIENT_RETRIES or not transient:
                raise
            time.sleep(1)
    raise RuntimeError("unreachable retry state") from last_error


def _candidate_contract() -> dict[str, Any]:
    runner_hash = "sha256:" + _sha256(Path(__file__))
    contract = {
        "schema_version": "rq2-instrument-candidate-v0.1.0",
        "status": "CANDIDATE_FOR_T0_QUALIFICATION_NOT_STAGE_B_FROZEN",
        "provider": PROVIDER,
        "requested_model_identifier": MODEL,
        "returned_model_version": None,
        "returned_model_binding_rule": "record per response; qualification requires one uniform exposed version",
        "provider_api_surface": API_SURFACE,
        "renderer_identity": "evidence_packets.rq1.presentations.build_packet:rq1-view-v0.4.0",
        "grader_identity": "evidence_packets.rq1.grading.GroundTruthGrader",
        "diagnostic_adapter_identity": SUBJECT_VERSION,
        "hashes": {
            "system_prompt": sha256_bytes(OPENAI_SYSTEM_PROMPT.encode()),
            "task_prompt": sha256_bytes(NEUTRAL_TASK.encode()),
            "structured_output_schema": sha256_bytes(
                canonical_json(_diagnostic_schema())
            ),
            "renderer": "sha256:86a35d3fe4a2ca3eb000aeb5d0b111504dee3aa337b09faadaadb346cf76dd44",
            "grader": "sha256:0be2a41fdc5a407ee0e28b661c06ea5296324e34aa964bde1c4cde97e3ec5e5c",
            "diagnostic_adapter_config": runner_hash,
        },
        "provider_configuration": {
            "candidate_count": 1,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 64,
            "max_output_tokens": 2000,
            "response_mime_type": "application/json",
            "timeout_seconds": 180,
            "arm_neutral_pacing_seconds": 2,
            "max_transient_retries": 1,
            "retry_delay_seconds": 1,
            "retryable": [
                "transport failure",
                "HTTP 408",
                "HTTP 429",
                "HTTP 500",
                "HTTP 502",
                "HTTP 503",
                "HTTP 504",
            ],
            "stateless_one_shot": True,
            "conversation": None,
            "previous_response_id": None,
            "cached_content": None,
            "stop_sequences": None,
            "safety_overrides": None,
            "tools": [],
        },
        "usage_accounting": [
            "promptTokenCount",
            "candidatesTokenCount",
            "totalTokenCount",
        ],
        "pricing": {
            "identity_role": "operational metadata; not scientific verdict-gating identity",
            "source": "https://ai.google.dev/gemini-api/docs/pricing",
            "accessed_at_utc": datetime.now(UTC).isoformat(),
            "input_usd_per_million_tokens": INPUT_USD_PER_MILLION,
            "output_usd_per_million_tokens": OUTPUT_USD_PER_MILLION,
        },
    }
    value = dict(contract)
    contract["candidate_contract_sha256"] = sha256_bytes(canonical_json(value))
    return contract


def execute() -> dict[str, Any]:
    if (RUN / "QUALIFICATION_RECORD.json").exists():
        raise FileExistsError(
            "one-time qualification record already exists; refusing rerun"
        )
    manifest = json.loads(MANIFEST.read_text())
    plans = json.loads(PLAN.read_text())["plans"]
    truth = json.loads(TRUTH.read_text())["records"]
    plan_by_capture = {item["experiment_run_id"]: item for item in plans}
    contract = _candidate_contract()
    _write(RUN / "instrument-candidate.json", contract)

    backend = _backend()
    try:
        model_info = _model_info(backend)
    except (RuntimeError, ValueError, KeyError, json.JSONDecodeError) as error:
        result = {
            "status": "PROVIDER_UNAVAILABLE",
            "error_type": type(error).__name__,
            "error": str(error),
            "qualification_requests_attempted": 0,
            "qualification_requests_completed": 0,
            "zero_reconstruction_arm_requests": True,
        }
        _write(RUN / "QUALIFICATION_RECORD.json", result)
        return result
    if int(model_info["outputTokenLimit"]) < 2000:
        result = {
            "status": "PROVIDER_UNAVAILABLE",
            "error": "provider model output token limit is below frozen 2000-token requirement",
            "model_info": model_info,
            "qualification_requests_attempted": 0,
            "qualification_requests_completed": 0,
            "zero_reconstruction_arm_requests": True,
        }
        _write(RUN / "QUALIFICATION_RECORD.json", result)
        return result

    requests: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    started_at = datetime.now(UTC).isoformat()
    for event in manifest["events"]:
        ordinal = int(event["ordinal"])
        t0 = event["t0"]
        capture_id = t0["capture_id"]
        plan = plan_by_capture[capture_id]
        case = _load_pair(plan, truth)
        if str(case["source"]) != t0["capture_path"]:
            raise ValueError("T0 capture path does not match frozen event manifest")
        presentation = case["packet"]
        input_hash = sha256_bytes(canonical_json(presentation))
        request_root = RUN / "requests" / f"{ordinal + 1:03d}"
        intent = {
            "qualification_ordinal": ordinal,
            "source_t0_identity": capture_id,
            "implementation_class": t0["implementation_id"],
            "input_sha256": input_hash,
            "presentation_schema": presentation["schema_version"],
            "treatment_blind": True,
            "undegraded_t0_only": True,
            "reconstruction_constructed": False,
            "provider": PROVIDER,
            "requested_model": MODEL,
            "instrument_candidate_sha256": contract["candidate_contract_sha256"],
            "intent_persisted_at": datetime.now(UTC).isoformat(),
        }
        _write(request_root / "intent.json", intent)
        _write(request_root / "model-input.json", presentation)
        try:
            record, retry_count = _invoke(capture_id, presentation)
            output_json = asdict(record.output)
            jsonschema.validate(output_json, _diagnostic_schema())
            grade = case["grader"].grade(
                capture_id, record, case["equivalence"], case["resolver"], True
            )
            resolution = _references(record, case["resolver"])
            metadata = record.provider_metadata
            item = {
                **intent,
                "provider_returned_model_version": metadata.get("model")
                or model_info.get("name"),
                "provider_response_id": metadata.get("request_id"),
                "http_request_id": metadata.get("http_request_id"),
                "context_id": record.context_id,
                "stateless_request": True,
                "conversation": metadata.get("conversation"),
                "previous_response_id": metadata.get("previous_response_id"),
                "cached_content": metadata.get("cached_content"),
                "tools": metadata.get("tools"),
                "latency_seconds": record.elapsed_seconds,
                "input_tokens": record.input_tokens,
                "output_tokens": record.output_tokens,
                "retry_count": retry_count,
                "provider_status": "COMPLETED",
                "structured_output_valid": True,
                "diagnostic_record_path": str(
                    (request_root / "diagnostic-record.json").relative_to(ROOT)
                ),
                "resolver_executed": True,
                "resolver_result": resolution,
                "grader_executed": True,
                "grader_result": asdict(grade),
                "correct": bool(grade.correct),
                "completed_at": datetime.now(UTC).isoformat(),
            }
            _write(request_root / "diagnostic-record.json", asdict(record))
            _write(request_root / "resolver-result.json", resolution)
            _write(request_root / "grader-result.json", asdict(grade))
            _write(request_root / "completion.json", item)
            requests.append(item)
        except (
            RuntimeError,
            ValueError,
            KeyError,
            json.JSONDecodeError,
            jsonschema.ValidationError,
        ) as error:
            failure = {
                **intent,
                "provider_status": "FAILED",
                "error_type": type(error).__name__,
                "error": str(error),
                "completed_at": datetime.now(UTC).isoformat(),
            }
            _write(request_root / "failure.json", failure)
            failures.append(failure)
            break
        if ordinal + 1 < len(manifest["events"]):
            time.sleep(PACE_SECONDS)

    completed = len(requests)
    correct = sum(item["correct"] for item in requests)
    class_totals = Counter(
        event["t0"]["implementation_id"] for event in manifest["events"]
    )
    class_correct: dict[str, int] = defaultdict(int)
    for item in requests:
        class_correct[item["implementation_class"]] += int(item["correct"])
    per_class = {
        key: {"correct": class_correct[key], "total": class_totals[key]}
        for key in sorted(class_totals)
    }
    correct_classes = sum(value["correct"] > 0 for value in per_class.values())
    context_ids = [item["context_id"] for item in requests]
    response_ids = [
        item["provider_response_id"]
        for item in requests
        if item["provider_response_id"]
    ]
    isolation_valid = (
        completed == 25
        and len(set(context_ids)) == 25
        and (not response_ids or len(set(response_ids)) == len(response_ids))
        and all(
            item["stateless_request"]
            and item["conversation"] is None
            and item["previous_response_id"] is None
            and item["cached_content"] is None
            and item["tools"] == []
            for item in requests
        )
    )
    validity = {
        "context_accepted": completed,
        "schema_valid": sum(item["structured_output_valid"] for item in requests),
        "isolation_valid": 25 if isolation_valid else 0,
        "resolver_executed": sum(item["resolver_executed"] for item in requests),
        "grader_executed": sum(item["grader_executed"] for item in requests),
    }
    gate_pass = (
        completed == 25
        and not failures
        and correct >= 10
        and correct_classes >= 4
        and all(value == 25 for value in validity.values())
    )
    total_input = sum(item["input_tokens"] or 0 for item in requests)
    total_output = sum(item["output_tokens"] or 0 for item in requests)
    latencies = [item["latency_seconds"] for item in requests]
    versions = sorted({item["provider_returned_model_version"] for item in requests})
    result = {
        "schema_version": "rq2-t0-competence-qualification-v0.1.0",
        "status": "PASS"
        if gate_pass
        else ("INCOMPLETE_INVALID" if completed < 25 else "FAIL"),
        "watermark": "RQ2 T0 COMPETENCE QUALIFICATION — EXCLUDED FROM PRIMARY ANALYSIS",
        "excluded_from_primary_analysis": True,
        "treatment_blind": True,
        "undegraded_t0_only": True,
        "no_event_filtering_authorized": True,
        "one_time_competence_gate": True,
        "zero_reconstruction_arm_requests": True,
        "started_at": started_at,
        "completed_at": datetime.now(UTC).isoformat(),
        "git_head": subprocess.run(
            ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip(),
        "provider": PROVIDER,
        "requested_model": MODEL,
        "provider_returned_model_versions": versions,
        "provider_api_surface": API_SURFACE,
        "model_info": model_info,
        "instrument_candidate_sha256": contract["candidate_contract_sha256"],
        "qualification_requests_planned": 25,
        "qualification_requests_attempted": completed + len(failures),
        "qualification_requests_completed": completed,
        "failures": failures,
        "total_retries": sum(item["retry_count"] for item in requests),
        "correct": correct,
        "incorrect": completed - correct,
        "correct_classes": correct_classes,
        "represented_classes": 10,
        "per_class": per_class,
        "validity": validity,
        "gate": {
            "minimum_correct": 10,
            "minimum_correct_classes": 4,
            "all_25_valid_required": True,
            "correct_threshold_pass": correct >= 10,
            "class_threshold_pass": correct_classes >= 4,
            "all_validity_requirements_pass": all(
                value == 25 for value in validity.values()
            ),
            "passed": gate_pass,
        },
        "token_usage": {"input_tokens": total_input, "output_tokens": total_output},
        "latency_seconds": {
            "total": sum(latencies),
            "mean": sum(latencies) / len(latencies) if latencies else None,
            "minimum": min(latencies) if latencies else None,
            "maximum": max(latencies) if latencies else None,
        },
        "pricing": contract["pricing"],
        "estimated_provider_cost_usd": (
            total_input / 1_000_000 * INPUT_USD_PER_MILLION
            + total_output / 1_000_000 * OUTPUT_USD_PER_MILLION
        ),
        "requests": requests,
    }
    _write(RUN / "QUALIFICATION_RECORD.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(execute(), indent=2, sort_keys=True))
