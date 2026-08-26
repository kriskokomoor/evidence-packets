from __future__ import annotations

import hashlib
import json
import subprocess
import time
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .canonical import CanonicalEvidenceSet, CorrelationDerivation, FactualRecord, SourceArtifact
from .controller import ExperimentController, ScenarioImplementation
from .diagnosis import (
    DiagnosticInput,
    IsolatedDiagnosticRunner,
    NEUTRAL_TASK,
    OPENAI_SYSTEM_PROMPT,
    OpenAIResponsesBackend,
    _diagnostic_schema,
    assert_context_isolation,
    render_provider_input,
)
from .equivalence import DerivationRecord, EquivalenceResult
from .grading import AdjudicationRubric, GroundTruthGrader, QualificationAdjudicationQueue
from .references import ReferenceResolver

MODEL = "gpt-5.4-nano-2026-03-17"
SUBJECT_VERSION = "openai-responses-gpt-5.4-nano-2026-03-17-rq1-qualification-v1"
QUALIFICATION_ROOT = Path("research/rq1/qualification")
OUTPUT = QUALIFICATION_ROOT / "provider-gpt-5.4-nano-2026-03-17" / "2026-08-26"
WATERMARK = "PROVIDER QUALIFICATION — EXCLUDED FROM RC1 STUDY"
INPUT_USD_PER_MILLION = 0.20
OUTPUT_USD_PER_MILLION = 1.25
MAX_TRANSIENT_RETRIES = 1


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _inventory(path: Path) -> CanonicalEvidenceSet:
    value = json.loads(path.read_text())
    return CanonicalEvidenceSet(
        value["schema_version"], value["experiment_run_id"], value["collected_at"],
        value["collector_version"],
        tuple(SourceArtifact(**item) for item in value["source_artifacts"]),
        tuple(FactualRecord(**item) for item in value["factual_inventory"]),
        tuple(CorrelationDerivation(item["relationship_id"], tuple(item["fact_ids"]), item["rule"], item["value"])
              for item in value["correlation_derivations"]),
        tuple(value["capture_notices"]),
    )


def _equivalence(path: Path) -> EquivalenceResult:
    value = json.loads(path.read_text())
    value["derivations"] = tuple(
        DerivationRecord(item["presentation"], item["public_locator"], item["artifact_id"],
                         tuple(item["fact_ids"]), item["classification"])
        for item in value["derivations"]
    )
    value["failures"] = tuple(value["failures"])
    return EquivalenceResult(**value)


def _backend() -> OpenAIResponsesBackend:
    return OpenAIResponsesBackend(
        timeout_seconds=180,
        model_snapshot=MODEL,
        subject_version=SUBJECT_VERSION,
    )


def _invoke(run_id: str, presentation: Any) -> tuple[Any, int]:
    last_error: Exception | None = None
    for retry_count in range(MAX_TRANSIENT_RETRIES + 1):
        try:
            record = IsolatedDiagnosticRunner(_backend()).run(
                DiagnosticInput(run_id, NEUTRAL_TASK, presentation)
            )
            return record, retry_count
        except RuntimeError as error:
            last_error = error
            if retry_count == MAX_TRANSIENT_RETRIES or not any(
                marker in str(error).casefold()
                for marker in ("http 408", "http 429", "http 500", "http 502", "http 503", "http 504")
            ):
                raise
            time.sleep(1)
    raise RuntimeError("unreachable qualification retry state") from last_error


def _source(name: str) -> Path:
    return QUALIFICATION_ROOT / name


def _load_case(source: Path, classification: str, seed: int) -> dict[str, Any]:
    inventory = _inventory(source / "factual-inventory.json")
    equivalence = _equivalence(source / "equivalence-report.json")
    conventional = json.loads((source / "conventional-presentation.json").read_text())
    packet = json.loads((source / "packet-presentation.json").read_text())
    controller = ExperimentController()
    plan = controller.schedule((ScenarioImplementation(source.parent.name, classification),), 1, seed)[0]
    registry, capability = controller.registry_for_grader
    ontology = json.loads(Path("research/rq1/freeze_candidate/ONTOLOGY.json").read_text())
    queue = QualificationAdjudicationQueue()
    grader = GroundTruthGrader(
        registry, capability,
        AdjudicationRubric(ontology["version"], {key: tuple(terms) for key, terms in ontology["classes"].items()}),
        queue,
    )
    return {
        "source": source,
        "run_id": plan.experiment_run_id,
        "inventory": inventory,
        "equivalence": replace(equivalence, run_id=plan.experiment_run_id),
        "conventional": conventional,
        "packet": packet,
        "grader": grader,
        "queue": queue,
        "resolver": ReferenceResolver(inventory),
    }


def qualify() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"refusing to overwrite qualification record: {OUTPUT}")
    nominal = _load_case(_source("impl-001/run-2"), "nominal-execution", 540001)
    largest_bytes = _load_case(_source("impl-012/run-2"), "data-quality-null", 540012)
    largest_tokens = _load_case(_source("impl-006/run-2"), "data-quality-unique", 540006)
    requests = [
        ("impl-001/run-2", "conventional", nominal, nominal["conventional"]),
        ("impl-001/run-2", "packet", nominal, nominal["packet"]),
        ("impl-012/run-2", "packet", largest_bytes, largest_bytes["packet"]),
        ("impl-006/run-2", "packet", largest_tokens, largest_tokens["packet"]),
    ]
    records: list[dict[str, Any]] = []
    raw_records: list[Any] = []
    grades: list[Any] = []
    task_hash = _sha256(NEUTRAL_TASK.encode())
    system_hash = _sha256(OPENAI_SYSTEM_PROMPT.encode())
    schema_hash = _sha256(_json_bytes(_diagnostic_schema()))
    for scenario, condition, case, presentation in requests:
        record, retry_count = _invoke(case["run_id"], presentation)
        grade = case["grader"].grade(
            case["run_id"], record, case["equivalence"], case["resolver"], True
        )
        metadata = record.provider_metadata
        raw_records.append(record)
        grades.append(grade)
        records.append({
            "qualification_scenario_id": scenario,
            "presentation_condition": condition,
            "model_identifier": metadata.get("model"),
            "requested_model_identifier": metadata.get("requested_model"),
            "provider_response_id": metadata.get("request_id"),
            "http_request_id": metadata.get("http_request_id"),
            "input_tokens": record.input_tokens,
            "output_tokens": record.output_tokens,
            "latency_seconds": record.elapsed_seconds,
            "structured_output_valid": True,
            "citation_reference_resolution_completed": True,
            "grader_completed": True,
            "grader_correct": grade.correct,
            "completion_status": "COMPLETED",
            "error": None,
            "retry_count": retry_count,
            "context_id": record.context_id,
            "conversation": metadata.get("conversation"),
            "previous_response_id": metadata.get("previous_response_id"),
            "store": metadata.get("store"),
            "tools": metadata.get("tools"),
            "hashes": {
                "system_prompt": system_hash,
                "task_prompt": task_hash,
                "evidence_payload": _sha256(_json_bytes(presentation)),
                "structured_output_schema": schema_hash,
            },
        })
    assert_context_isolation(raw_records[0], raw_records[1])
    response_ids = {item["provider_response_id"] for item in records}
    http_ids = {item["http_request_id"] for item in records}
    contexts = {item["context_id"] for item in records}
    isolation_pass = (
        len(response_ids) == len(records) and None not in response_ids
        and len(http_ids) == len(records) and None not in http_ids
        and len(contexts) == len(records)
        and all(item["conversation"] is None and item["previous_response_id"] is None
                and item["store"] is False and item["tools"] == [] for item in records)
    )
    total_input = sum(item["input_tokens"] or 0 for item in records)
    total_output = sum(item["output_tokens"] or 0 for item in records)
    qualification_cost = total_input / 1_000_000 * INPUT_USD_PER_MILLION + total_output / 1_000_000 * OUTPUT_USD_PER_MILLION
    # Frozen size report contains 24 representative genuine executions (two per class).
    size_report = json.loads((QUALIFICATION_ROOT / "representation-size.json").read_text())
    rows = size_report["rows"]
    mean_conventional = sum(row["conventional_input_tokens"] for row in rows) / len(rows)
    mean_packet = sum(row["packet_input_tokens"] for row in rows) / len(rows)
    observed_output_mean = total_output / len(records)
    full_input_estimate = 60 * (mean_conventional + mean_packet)
    full_output_estimate = 120 * observed_output_mean
    full_cost_estimate = full_input_estimate / 1_000_000 * INPUT_USD_PER_MILLION + full_output_estimate / 1_000_000 * OUTPUT_USD_PER_MILLION
    result = {
        "date": datetime.now(UTC).isoformat(),
        "watermark": WATERMARK,
        "excluded_from_study": True,
        "git_head": subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip(),
        "git_status": subprocess.run(["git", "status", "--short"], check=True, capture_output=True, text=True).stdout.splitlines(),
        "provider": "openai-responses-v1",
        "requested_model": MODEL,
        "returned_models": sorted({item["model_identifier"] for item in records}),
        "configuration": {
            "reasoning_effort": "low", "max_output_tokens": 2000,
            "timeout_seconds": 180, "store": False, "tools": [],
            "conversation": None, "previous_response_id": None,
            "temperature": "omitted", "max_transient_retries": MAX_TRANSIENT_RETRIES,
        },
        "requests": records,
        "request_count": len(records),
        "largest_frozen_inputs": [
            {
                "basis": "serialized bytes", "scenario": "impl-012/run-2", "condition": "packet",
                "bytes": len(render_provider_input(NEUTRAL_TASK, largest_bytes["packet"]).encode()),
                "accepted": records[-2]["completion_status"] == "COMPLETED",
                "provider_input_tokens": records[-2]["input_tokens"],
            },
            {
                "basis": "frozen local lexical token estimate", "scenario": "impl-006/run-2", "condition": "packet",
                "bytes": len(render_provider_input(NEUTRAL_TASK, largest_tokens["packet"]).encode()),
                "accepted": records[-1]["completion_status"] == "COMPLETED",
                "provider_input_tokens": records[-1]["input_tokens"],
            },
        ],
        "structured_output_validation": all(item["structured_output_valid"] for item in records),
        "isolation_validation": isolation_pass,
        "reference_resolution_validation": all(item["citation_reference_resolution_completed"] for item in records),
        "grader_validation": all(item["grader_completed"] for item in records),
        "competence_floor": {
            "rule": "both existing impl-001 nominal positive-control conditions grade correct",
            "passed": grades[0].correct and grades[1].correct,
        },
        "token_usage": {"input_tokens": total_input, "output_tokens": total_output},
        "pricing_usd_per_million_tokens": {"input": INPUT_USD_PER_MILLION, "output": OUTPUT_USD_PER_MILLION},
        "qualification_cost_usd": qualification_cost,
        "full_study_estimate": {
            "method": "60 times mean frozen conventional-plus-packet local token estimate; output uses qualification observed mean",
            "input_tokens": full_input_estimate, "output_tokens": full_output_estimate,
            "cost_usd": full_cost_estimate,
        },
        "failures": [],
        "total_retries": sum(item["retry_count"] for item in records),
        "verdict": (
            "NANO_QUALIFIED_READY_FOR_MATCHED_PILOT"
            if isolation_pass and grades[0].correct and grades[1].correct
            else "NANO_FAILED_DIAGNOSTIC_COMPETENCE"
        ),
    }
    OUTPUT.mkdir(parents=True)
    for index, (record, grade) in enumerate(zip(raw_records, grades), start=1):
        (OUTPUT / f"request-{index}-diagnostic-record.json").write_text(json.dumps(asdict(record), indent=2, sort_keys=True) + "\n")
        (OUTPUT / f"request-{index}-grader-result.json").write_text(json.dumps(asdict(grade), indent=2, sort_keys=True) + "\n")
    (OUTPUT / "QUALIFICATION_RECORD.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, sort_keys=True))
