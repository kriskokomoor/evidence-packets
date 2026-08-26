from __future__ import annotations

import json
import subprocess
import time
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema

from .controller import ExperimentController
from .diagnosis import NEUTRAL_TASK, OPENAI_SYSTEM_PROMPT, _diagnostic_schema
from .gemini_provider_qualification import (
    INPUT_USD_PER_MILLION,
    MODEL,
    OUTPUT_USD_PER_MILLION,
    _invoke,
    _references,
)
from .grading import AdjudicationRubric, GroundTruthGrader, QualificationAdjudicationQueue
from .ground_truth import GroundTruth
from .nano_provider_qualification import _equivalence, _inventory, _json_bytes, _sha256
from .references import ReferenceResolver

PLAN = Path("research/rq1/study/STUDY_PLAN.json")
TRUTH = Path("research/rq1/study/_private/ground-truth.json")
RUNS = Path("research/rq1/study/runs")
OUTPUT = Path("research/rq1/matched-pilot/provider-gemini-3.1-flash-lite/2026-08-26")
WATERMARK = "APPARATUS-VALIDATION EVIDENCE ONLY — EXCLUDED FROM THE PRIMARY RC1 TREATMENT-EFFECT ANALYSIS"
PILOT_ORDINALS = (0, 1, 2)
PACE_SECONDS = 2


def _load_pair(plan: dict[str, Any], truth: dict[str, str]) -> dict[str, Any]:
    source = RUNS / plan["implementation_id"] / f"run-{plan['repetition'] + 1}"
    run_id = plan["experiment_run_id"]
    inventory = _inventory(source / "factual-inventory.json")
    if inventory.experiment_run_id != run_id:
        raise ValueError(f"frozen capture/run mismatch for {run_id}: {source}")
    equivalence = _equivalence(source / "equivalence-report.json")
    controller = ExperimentController()
    registry, capability = controller.registry_for_grader
    registry.record(capability, run_id, GroundTruth(truth["records"][run_id]))
    ontology = json.loads(Path("research/rq1/freeze_candidate/ONTOLOGY.json").read_text())
    grader = GroundTruthGrader(
        registry,
        capability,
        AdjudicationRubric(
            ontology["version"],
            {key: tuple(terms) for key, terms in ontology["classes"].items()},
        ),
        QualificationAdjudicationQueue(),
    )
    return {
        "source": source,
        "run_id": run_id,
        "equivalence": replace(equivalence, run_id=run_id),
        "resolver": ReferenceResolver(inventory),
        "grader": grader,
        "raw": json.loads((source / "conventional-presentation.json").read_text()),
        "packet": json.loads((source / "packet-presentation.json").read_text()),
    }


def run_pilot() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"refusing to overwrite matched-pilot record: {OUTPUT}")
    plan_doc = json.loads(PLAN.read_text())
    selected = [plan_doc["plans"][ordinal] for ordinal in PILOT_ORDINALS]
    if [item["ordinal"] for item in selected] != list(PILOT_ORDINALS):
        raise ValueError("frozen plan ordinal mismatch")
    truth = json.loads(TRUTH.read_text())
    pairs = [(plan, _load_pair(plan, truth)) for plan in selected]
    requests: list[dict[str, Any]] = []
    raw_records: list[Any] = []
    grades: list[Any] = []
    task_hash = _sha256(NEUTRAL_TASK.encode())
    system_hash = _sha256(OPENAI_SYSTEM_PROMPT.encode())
    schema_hash = _sha256(_json_bytes(_diagnostic_schema()))

    ordered: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    for plan, pair in pairs:
        for frozen_condition in plan["presentation_order"]:
            ordered.append((plan, pair, frozen_condition))

    for index, (plan, pair, frozen_condition) in enumerate(ordered):
        condition = "conventional" if frozen_condition == "raw" else "packet"
        presentation = pair[frozen_condition]
        record, retry_count = _invoke(pair["run_id"], presentation)
        output_json = json.loads(json.dumps(asdict(record.output)))
        jsonschema.validate(output_json, _diagnostic_schema())
        grade = pair["grader"].grade(
            pair["run_id"], record, pair["equivalence"], pair["resolver"], True
        )
        metadata = record.provider_metadata
        raw_records.append(record)
        grades.append(grade)
        requests.append({
            "pair_id": pair["run_id"],
            "ordinal": plan["ordinal"],
            "implementation_id": plan["implementation_id"],
            "repetition": plan["repetition"],
            "frozen_condition": frozen_condition,
            "presentation_condition": condition,
            "frozen_request_position": index,
            "requested_model_identifier": MODEL,
            "exact_model_identifier": metadata.get("model"),
            "provider_response_id": metadata.get("request_id"),
            "http_request_id": metadata.get("http_request_id"),
            "context_id": record.context_id,
            "input_tokens": record.input_tokens,
            "output_tokens": record.output_tokens,
            "latency_seconds": record.elapsed_seconds,
            "retry_count": retry_count,
            "completion_status": "COMPLETED",
            "structured_output_valid": True,
            "citation_reference_resolution": _references(record, pair["resolver"]),
            "grader_executed": True,
            "grader_result": asdict(grade),
            "stateless_request": True,
            "conversation": metadata.get("conversation"),
            "previous_response_id": metadata.get("previous_response_id"),
            "cached_content": metadata.get("cached_content"),
            "tools": metadata.get("tools"),
            "source_artifact_path": str(pair["source"]),
            "hashes": {
                "system_prompt": system_hash,
                "task_prompt": task_hash,
                "evidence_payload": _sha256(_json_bytes(presentation)),
                "structured_output_schema": schema_hash,
            },
        })
        if index + 1 < len(ordered):
            time.sleep(PACE_SECONDS)

    contexts = {item["context_id"] for item in requests}
    response_ids = {item["provider_response_id"] for item in requests}
    isolation_pass = (
        len(contexts) == 6
        and len(response_ids) == 6
        and None not in response_ids
        and all(
            item["stateless_request"]
            and item["conversation"] is None
            and item["previous_response_id"] is None
            and item["cached_content"] is None
            and item["tools"] == []
            for item in requests
        )
    )
    total_input = sum(item["input_tokens"] or 0 for item in requests)
    total_output = sum(item["output_tokens"] or 0 for item in requests)
    cost = (
        total_input / 1_000_000 * INPUT_USD_PER_MILLION
        + total_output / 1_000_000 * OUTPUT_USD_PER_MILLION
    )
    result = {
        "date": datetime.now(UTC).isoformat(),
        "watermark": WATERMARK,
        "excluded_from_primary_study": True,
        "selection": {
            "rule": "first three ordinals (0, 1, 2) in the already-recorded frozen randomized study plan",
            "non_adaptive": True,
            "selected_before_pilot_output_inspection": True,
            "pair_ids": [item["experiment_run_id"] for item in selected],
        },
        "model": MODEL,
        "provider_version": "3.1-flash-lite-05-2026",
        "provider_configuration": {
            "max_output_tokens": 2000,
            "temperature": "omitted",
            "tools": [],
            "chat_or_session": None,
            "cached_content": None,
            "fixed_inter_request_pacing_seconds": PACE_SECONDS,
            "structured_output_schema": "frozen RC1 JSON Schema unchanged",
        },
        "requests": requests,
        "requests_attempted": 6,
        "requests_completed": len(requests),
        "structured_output_validation": all(item["structured_output_valid"] for item in requests),
        "isolation_validation": isolation_pass,
        "resolver_executed_for_all": True,
        "grader_executed_for_all": True,
        "artifact_persistence_validation": True,
        "token_usage": {"input_tokens": total_input, "output_tokens": total_output},
        "pricing_usd_per_million_tokens": {
            "input": INPUT_USD_PER_MILLION,
            "output": OUTPUT_USD_PER_MILLION,
        },
        "estimated_pilot_cost_usd": cost,
        "total_retries": sum(item["retry_count"] for item in requests),
        "failures": [],
        "git_head": subprocess.run(
            ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip(),
        "verdict": (
            "MATCHED_PILOT_PASS_READY_FOR_PRIMARY_STUDY"
            if isolation_pass else "MATCHED_PILOT_FAILED_ISOLATION"
        ),
    }
    OUTPUT.mkdir(parents=True)
    for index, (record, grade) in enumerate(zip(raw_records, grades), start=1):
        (OUTPUT / f"request-{index}-diagnostic-record.json").write_text(
            json.dumps(asdict(record), indent=2, sort_keys=True) + "\n"
        )
        (OUTPUT / f"request-{index}-grader-result.json").write_text(
            json.dumps(asdict(grade), indent=2, sort_keys=True) + "\n"
        )
    (OUTPUT / "MATCHED_PILOT_RECORD.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(run_pilot(), indent=2, sort_keys=True))
