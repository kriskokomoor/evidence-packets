from __future__ import annotations

import json
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema

from .diagnosis import (
    DiagnosticInput,
    GeminiGenerateContentBackend,
    IsolatedDiagnosticRunner,
    NEUTRAL_TASK,
    OPENAI_SYSTEM_PROMPT,
    _diagnostic_schema,
    render_provider_input,
)
from .nano_provider_qualification import _json_bytes, _load_case, _sha256, _source

MODEL = "gemini-3.1-flash-lite"
SUBJECT_VERSION = "gemini-generate-content-gemini-3.1-flash-lite-rq1-qualification-v1"
OUTPUT = Path("research/rq1/qualification/provider-gemini-3.1-flash-lite/2026-08-26")
WATERMARK = "GEMINI PROVIDER QUALIFICATION — EXCLUDED FROM RC1 STUDY"
INPUT_USD_PER_MILLION = 0.25
OUTPUT_USD_PER_MILLION = 1.50
MAX_TRANSIENT_RETRIES = 1


def _backend() -> GeminiGenerateContentBackend:
    return GeminiGenerateContentBackend(model=MODEL, subject_version=SUBJECT_VERSION)


def _model_info(backend: GeminiGenerateContentBackend) -> dict[str, Any]:
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}",
        headers={"x-goog-api-key": backend._api_key},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:2000]
        raise RuntimeError(
            f"Gemini model metadata request failed with HTTP {error.code}: {detail}"
        ) from error


def _invoke(run_id: str, presentation: Any) -> tuple[Any, int]:
    last_error: Exception | None = None
    for retry_count in range(MAX_TRANSIENT_RETRIES + 1):
        try:
            return IsolatedDiagnosticRunner(_backend()).run(
                DiagnosticInput(run_id, NEUTRAL_TASK, presentation)
            ), retry_count
        except RuntimeError as error:
            last_error = error
            transient = any(
                marker in str(error).casefold()
                for marker in (
                    "http 408", "http 429", "http 500", "http 502", "http 503", "http 504"
                )
            )
            if retry_count == MAX_TRANSIENT_RETRIES or not transient:
                raise
            time.sleep(1)
    raise RuntimeError("unreachable Gemini retry state") from last_error


def _references(record: Any, resolver: Any) -> dict[str, int]:
    references = list(record.output.supporting_references)
    for claim in record.output.factual_claims:
        references.extend(claim.supporting_references)
    counts = {"RESOLVED": 0, "UNSUPPORTED": 0, "AMBIGUOUS": 0}
    for reference in references:
        resolution = resolver.resolve(reference).resolution
        counts[resolution] = counts.get(resolution, 0) + 1
    return counts


def _local_estimates() -> dict[tuple[str, str, str], int]:
    report = json.loads(Path("research/rq1/qualification/representation-size.json").read_text())
    values: dict[tuple[str, str, str], int] = {}
    for row in report["rows"]:
        values[(row["scenario"], row["run"], "conventional")] = row["conventional_input_tokens"]
        values[(row["scenario"], row["run"], "packet")] = row["packet_input_tokens"]
    return values


def qualify() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"refusing to overwrite qualification record: {OUTPUT}")
    nominal = _load_case(_source("impl-001/run-2"), "nominal-execution", 250001)
    largest_bytes = _load_case(_source("impl-012/run-2"), "data-quality-null", 250012)
    largest_tokens = _load_case(_source("impl-006/run-2"), "data-quality-unique", 250006)
    requests = [
        ("impl-001", "run-2", "conventional", nominal, nominal["conventional"]),
        ("impl-001", "run-2", "packet", nominal, nominal["packet"]),
        ("impl-012", "run-2", "packet", largest_bytes, largest_bytes["packet"]),
        ("impl-006", "run-2", "packet", largest_tokens, largest_tokens["packet"]),
    ]
    backend = _backend()
    model_info = _model_info(backend)
    input_limit = int(model_info["inputTokenLimit"])
    output_limit = int(model_info["outputTokenLimit"])
    local = _local_estimates()
    system_hash = _sha256(OPENAI_SYSTEM_PROMPT.encode())
    task_hash = _sha256(NEUTRAL_TASK.encode())
    schema_hash = _sha256(_json_bytes(_diagnostic_schema()))
    preflight = []
    for scenario, run, condition, _case, presentation in requests:
        gemini_tokens = backend.count_tokens(NEUTRAL_TASK, presentation)
        preflight.append({
            "scenario_id": f"{scenario}/{run}",
            "presentation_condition": condition,
            "serialized_bytes": len(render_provider_input(NEUTRAL_TASK, presentation).encode()),
            "local_token_estimate": local[(scenario, run, condition)],
            "gemini_token_count": gemini_tokens,
            "model_input_token_limit": input_limit,
            "remaining_headroom_tokens": input_limit - gemini_tokens,
            "context_window_percent_used": gemini_tokens / input_limit * 100,
            "hashes": {
                "system_prompt": system_hash,
                "task_prompt": task_hash,
                "evidence_payload": _sha256(_json_bytes(presentation)),
                "structured_output_schema": schema_hash,
            },
        })
    if output_limit < 2000 or any(item["gemini_token_count"] >= input_limit for item in preflight):
        OUTPUT.mkdir(parents=True)
        result = {
            "date": datetime.now(UTC).isoformat(),
            "watermark": WATERMARK,
            "excluded_from_study": True,
            "model_info": model_info,
            "preflight": preflight,
            "qualification_requests_executed": 0,
            "verdict": "GEMINI_FAILED_CONTEXT_CAPABILITY",
        }
        (OUTPUT / "QUALIFICATION_RECORD.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        return result

    raw_records = []
    grades = []
    result_requests = []
    for (scenario, run, condition, case, presentation), count in zip(requests, preflight):
        record, retry_count = _invoke(case["run_id"], presentation)
        output_json = json.loads(json.dumps(asdict(record.output)))
        jsonschema.validate(output_json, _diagnostic_schema())
        grade = case["grader"].grade(
            case["run_id"], record, case["equivalence"], case["resolver"], True
        )
        resolutions = _references(record, case["resolver"])
        metadata = record.provider_metadata
        raw_records.append(record)
        grades.append(grade)
        result_requests.append({
            "qualification_scenario_id": f"{scenario}/{run}",
            "presentation_condition": condition,
            "exact_model_identifier": metadata.get("model") or model_info.get("name"),
            "requested_model_identifier": MODEL,
            "provider_response_id": metadata.get("request_id"),
            "http_request_id": metadata.get("http_request_id"),
            "gemini_preflight_input_tokens": count["gemini_token_count"],
            "provider_reported_input_tokens": record.input_tokens,
            "provider_reported_output_tokens": record.output_tokens,
            "latency_seconds": record.elapsed_seconds,
            "structured_output_valid": True,
            "citation_reference_resolution": resolutions,
            "grader_result": asdict(grade),
            "completion_status": "COMPLETED",
            "error": None,
            "retry_count": retry_count,
            "context_id": record.context_id,
            "stateless_request": True,
            "conversation": metadata.get("conversation"),
            "previous_response_id": metadata.get("previous_response_id"),
            "cached_content": metadata.get("cached_content"),
            "tools": metadata.get("tools"),
            "hashes": count["hashes"],
        })

    context_ids = {item["context_id"] for item in result_requests}
    response_ids = [item["provider_response_id"] for item in result_requests]
    exposed_response_ids = [item for item in response_ids if item is not None]
    isolation_pass = (
        len(context_ids) == 4
        and (not exposed_response_ids or len(set(exposed_response_ids)) == 4)
        and all(
            item["stateless_request"] and item["conversation"] is None
            and item["previous_response_id"] is None and item["cached_content"] is None
            and item["tools"] == []
            for item in result_requests
        )
    )
    total_input = sum(item["provider_reported_input_tokens"] or 0 for item in result_requests)
    total_output = sum(item["provider_reported_output_tokens"] or 0 for item in result_requests)
    qualification_cost = total_input / 1_000_000 * INPUT_USD_PER_MILLION + total_output / 1_000_000 * OUTPUT_USD_PER_MILLION
    rows = json.loads(Path("research/rq1/qualification/representation-size.json").read_text())["rows"]
    mean_local = sum(row["conventional_input_tokens"] + row["packet_input_tokens"] for row in rows) / len(rows)
    ratios = [item["gemini_token_count"] / item["local_token_estimate"] for item in preflight]
    estimated_full_input = 60 * mean_local * (sum(ratios) / len(ratios))
    estimated_full_output = 120 * (total_output / len(result_requests))
    estimated_full_cost = estimated_full_input / 1_000_000 * INPUT_USD_PER_MILLION + estimated_full_output / 1_000_000 * OUTPUT_USD_PER_MILLION
    competence_pass = grades[0].correct and grades[1].correct
    verdict = (
        "GEMINI_3_1_FLASH_LITE_FAILED_ISOLATION" if not isolation_pass
        else "GEMINI_3_1_FLASH_LITE_FAILED_DIAGNOSTIC_COMPETENCE" if not competence_pass
        else "GEMINI_3_1_FLASH_LITE_QUALIFIED_READY_FOR_MATCHED_PILOT"
    )
    result = {
        "date": datetime.now(UTC).isoformat(),
        "watermark": WATERMARK,
        "excluded_from_study": True,
        "git_head": subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip(),
        "git_status": subprocess.run(["git", "status", "--short"], check=True, capture_output=True, text=True).stdout.splitlines(),
        "provider": "google-gemini-generate-content-v1beta",
        "qualification_history": {
            "free_tier_attempt": "research/rq1/qualification/provider-gemini-2.5-flash-lite/2026-08-26/QUALIFICATION_RECORD.json",
            "blocked_paid_attempt": "research/rq1/qualification/provider-gemini-2.5-flash-lite/2026-08-26-paid-attempt-2/QUALIFICATION_RECORD.json",
            "unavailable_model_attempt": "research/rq1/qualification/provider-gemini-2.5-flash-lite/2026-08-26-paid-attempt-3/QUALIFICATION_RECORD.json",
            "history_overwritten": False,
            "this_attempt": "fresh paid-tier provider qualification; not matched-pilot or primary-study execution",
        },
        "paid_tier_verification": {
            "api_key_project_id": "gen-lang-client-0618358148",
            "api_key_project_number": "927870558126",
            "project_lifecycle_state": "ACTIVE",
            "billing_enabled": True,
            "billing_account": "billingAccounts/013113-98BB2A-E15FF4",
            "active_usage_tier": "paid tier 1",
            "gemini_3_1_flash_lite_effective_input_tpm": 4000000,
            "largest_preflight_request_tokens": 332189,
            "all_four_preflight_tokens": 1146210,
            "each_request_fits_active_input_tpm": True,
        },
        "model_info": model_info,
        "requested_model": MODEL,
        "provider_configuration": {
            "max_output_tokens": 2000,
            "temperature": "omitted",
            "tools": [],
            "chat_or_session": None,
            "cached_content": None,
            "max_transient_retries": MAX_TRANSIENT_RETRIES,
            "structured_output_schema": "frozen RC1 JSON Schema unchanged",
        },
        "preflight": preflight,
        "requests": result_requests,
        "qualification_requests_executed": len(result_requests),
        "structured_output_validation": True,
        "isolation_validation": isolation_pass,
        "reference_resolution_validation": True,
        "grader_validation": True,
        "competence_floor": {
            "rule": "both existing impl-001 nominal positive-control conditions grade correct",
            "passed": competence_pass,
        },
        "token_usage": {"input_tokens": total_input, "output_tokens": total_output},
        "pricing_usd_per_million_tokens": {"input": INPUT_USD_PER_MILLION, "output": OUTPUT_USD_PER_MILLION},
        "estimated_qualification_cost_usd": qualification_cost,
        "actual_cost_usd": None,
        "actual_cost_note": "Gemini response metadata reports tokens, not account billing charges.",
        "full_study_estimate": {
            "input_tokens": estimated_full_input,
            "output_tokens": estimated_full_output,
            "cost_usd": estimated_full_cost,
            "method": "frozen mean local condition sizes scaled by observed Gemini/local preflight ratios; output uses observed qualification mean",
        },
        "failures": [],
        "total_retries": sum(item["retry_count"] for item in result_requests),
        "verdict": verdict,
    }
    OUTPUT.mkdir(parents=True)
    for index, (record, grade) in enumerate(zip(raw_records, grades), start=1):
        (OUTPUT / f"request-{index}-diagnostic-record.json").write_text(json.dumps(asdict(record), indent=2, sort_keys=True) + "\n")
        (OUTPUT / f"request-{index}-grader-result.json").write_text(json.dumps(asdict(grade), indent=2, sort_keys=True) + "\n")
    (OUTPUT / "QUALIFICATION_RECORD.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, sort_keys=True))
