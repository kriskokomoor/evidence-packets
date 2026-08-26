from __future__ import annotations

import hashlib
import json
import subprocess
import time
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema

from .controller import ExperimentController
from .diagnosis import (
    DiagnosticInput,
    IsolatedDiagnosticRunner,
    NEUTRAL_TASK,
    OPENAI_SYSTEM_PROMPT,
    _diagnostic_schema,
)
from .gemini_provider_qualification import (
    INPUT_USD_PER_MILLION,
    MAX_TRANSIENT_RETRIES,
    MODEL,
    OUTPUT_USD_PER_MILLION,
    _backend,
    _references,
)
from .grading import AdjudicationRubric, GroundTruthGrader, QualificationAdjudicationQueue
from .ground_truth import GroundTruth
from .nano_provider_qualification import _equivalence, _inventory, _json_bytes, _sha256
from .references import ReferenceResolver

EXECUTION_ID = "rc1-primary-20260826T160848Z"
ROOT = Path("research/rq1/primary/provider-gemini-3.1-flash-lite") / EXECUTION_ID
OBSERVATIONS = ROOT / "observations"
PLAN = Path("research/rq1/study/STUDY_PLAN.json")
TRUTH = Path("research/rq1/study/_private/ground-truth.json")
RUNS = Path("research/rq1/study/runs")
ATTESTATION = Path("research/rq1/freeze_candidate/FREEZE_CANDIDATE.json")
STUDY_COMMIT = "023afae15e9f52f41d500e393579a7d135c87945"
PACE_SECONDS = 2


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def integrity() -> dict[str, Any]:
    attestation = json.loads(ATTESTATION.read_text())
    failures = []
    for component in attestation["components"]:
        source = component["source_reference"]
        if source.startswith("git-object:"):
            continue
        actual = "sha256:" + hashlib.sha256(Path(source).read_bytes()).hexdigest()
        if actual != component["content_hash"]:
            failures.append(component["component_name"])
    frozen_sql = subprocess.run(
        ["git", "show", f"{STUDY_COMMIT}:research/rq1/reference/models/unit_01.sql"],
        check=True,
        capture_output=True,
    ).stdout
    plan = json.loads(PLAN.read_text())
    missing = []
    for item in plan["plans"]:
        source = RUNS / item["implementation_id"] / f"run-{item['repetition'] + 1}"
        for name in (
            "factual-inventory.json",
            "equivalence-report.json",
            "conventional-presentation.json",
            "packet-presentation.json",
        ):
            if not (source / name).exists():
                missing.append(str(source / name))
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "attested_components_matching": 25 - len(failures),
        "attested_components_required": 25,
        "component_failures": failures,
        "unit_01_sql_matches_frozen_commit": (
            Path("research/rq1/reference/models/unit_01.sql").read_bytes() == frozen_sql
        ),
        "scenario_classes": len({item["implementation_id"] for item in plan["plans"]}),
        "planned_pairs": plan["planned_pairs"],
        "planned_requests": plan["planned_diagnostic_trials"],
        "unique_pair_ids": len({item["experiment_run_id"] for item in plan["plans"]}),
        "missing_frozen_capture_artifacts": missing,
        "study_plan_sha256": "sha256:" + hashlib.sha256(PLAN.read_bytes()).hexdigest(),
        "semantic_drift": bool(failures or missing),
    }
    result["passed"] = (
        not result["semantic_drift"]
        and result["unit_01_sql_matches_frozen_commit"]
        and result["scenario_classes"] == 12
        and result["planned_pairs"] == 60
        and result["planned_requests"] == 120
        and result["unique_pair_ids"] == 60
        and result["study_plan_sha256"]
        == "sha256:c0fb71e358841c52e84601498869465f49b7bd730ae79aaa7a226d4fc88d14ce"
    )
    return result


def _load_pair(plan: dict[str, Any], truth: dict[str, str]) -> dict[str, Any]:
    source = RUNS / plan["implementation_id"] / f"run-{plan['repetition'] + 1}"
    run_id = plan["experiment_run_id"]
    inventory = _inventory(source / "factual-inventory.json")
    equivalence = _equivalence(source / "equivalence-report.json")
    if inventory.experiment_run_id != run_id or equivalence.run_id != run_id:
        raise ValueError(f"frozen pair binding mismatch: {run_id}")
    controller = ExperimentController()
    registry, capability = controller.registry_for_grader
    registry.record(capability, run_id, GroundTruth(truth[run_id]))
    ontology = json.loads(Path("research/rq1/freeze_candidate/ONTOLOGY.json").read_text())
    grader = GroundTruthGrader(
        registry,
        capability,
        AdjudicationRubric(
            ontology["version"],
            {key: tuple(values) for key, values in ontology["classes"].items()},
        ),
        QualificationAdjudicationQueue(),
    )
    return {
        "source": source,
        "run_id": run_id,
        "scenario_class": truth[run_id],
        "equivalence": replace(equivalence, run_id=run_id),
        "resolver": ReferenceResolver(inventory),
        "grader": grader,
        "raw": json.loads((source / "conventional-presentation.json").read_text()),
        "packet": json.loads((source / "packet-presentation.json").read_text()),
    }


def _transient(message: str) -> bool:
    return any(
        marker in message.casefold()
        for marker in ("http 408", "http 429", "http 500", "http 502", "http 503", "http 504")
    )


def _summary(config: dict[str, Any]) -> dict[str, Any]:
    completions = []
    for path in sorted(OBSERVATIONS.glob("*/completion.json")):
        completions.append(json.loads(path.read_text()))
    successful = [item for item in completions if item["completion_status"] == "COMPLETED"]
    total_input = sum(item.get("input_tokens") or 0 for item in successful)
    total_output = sum(item.get("output_tokens") or 0 for item in successful)
    return {
        **config,
        "updated_at": datetime.now(UTC).isoformat(),
        "requests_accounted": len(completions),
        "requests_completed": len(successful),
        "requests_failed": len(completions) - len(successful),
        "pairs_with_two_completed_conditions": sum(
            1
            for pair_id in {item["pair_id"] for item in successful}
            if sum(item["pair_id"] == pair_id for item in successful) == 2
        ),
        "token_usage": {"input_tokens": total_input, "output_tokens": total_output},
        "estimated_provider_spend_usd": (
            total_input / 1_000_000 * INPUT_USD_PER_MILLION
            + total_output / 1_000_000 * OUTPUT_USD_PER_MILLION
        ),
        "total_retries": sum(item.get("retry_count", 0) for item in completions),
    }


def execute() -> None:
    if ROOT.exists():
        raise FileExistsError(f"refusing automatic resume of primary execution: {ROOT}")
    preflight = integrity()
    ROOT.mkdir(parents=True)
    _write(ROOT / "PRE_RUN_INTEGRITY.json", preflight)
    if not preflight["passed"]:
        raise RuntimeError("BLOCKED_BY_STUDY_DRIFT")
    plan_doc = json.loads(PLAN.read_text())
    private_truth = json.loads(TRUTH.read_text())["records"]
    config = {
        "primary_study_execution_id": EXECUTION_ID,
        "watermark": "RC1 PRIMARY STUDY — EXCLUDES QUALIFICATION, PILOT, AND LOCAL-MODEL OBSERVATIONS",
        "model": MODEL,
        "provider_version_qualified": "3.1-flash-lite-05-2026",
        "provider_configuration": {
            "max_output_tokens": 2000,
            "temperature": "omitted",
            "tools": [],
            "chat_or_session": None,
            "cached_content": None,
            "max_transient_retries": MAX_TRANSIENT_RETRIES,
            "fixed_inter_request_pacing_seconds": PACE_SECONDS,
        },
        "pricing_usd_per_million_tokens": {
            "input": INPUT_USD_PER_MILLION,
            "output": OUTPUT_USD_PER_MILLION,
        },
        "git_head": subprocess.run(
            ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip(),
        "git_status_at_start": subprocess.run(
            ["git", "status", "--short"], check=True, capture_output=True, text=True
        ).stdout.splitlines(),
        "planned_pairs": 60,
        "planned_requests": 120,
        "pre_run_integrity": "PASS",
    }
    _write(ROOT / "EXECUTION_RECORD.json", _summary(config))
    system_hash = _sha256(OPENAI_SYSTEM_PROMPT.encode())
    task_hash = _sha256(NEUTRAL_TASK.encode())
    schema_hash = _sha256(_json_bytes(_diagnostic_schema()))
    request_position = 0
    for plan in plan_doc["plans"]:
        pair = _load_pair(plan, private_truth)
        for frozen_condition in plan["presentation_order"]:
            condition = "conventional" if frozen_condition == "raw" else "packet"
            presentation = pair[frozen_condition]
            observation_id = f"{request_position:03d}-ordinal-{plan['ordinal']:02d}-{condition}"
            directory = OBSERVATIONS / observation_id
            intent = {
                "primary_study_execution_id": EXECUTION_ID,
                "observation_id": observation_id,
                "request_position": request_position,
                "pair_id": plan["experiment_run_id"],
                "ordinal": plan["ordinal"],
                "implementation_id": plan["implementation_id"],
                "scenario_class": pair["scenario_class"],
                "repetition": plan["repetition"],
                "frozen_condition": frozen_condition,
                "presentation_condition": condition,
                "source_artifact_path": str(pair["source"]),
                "created_at": datetime.now(UTC).isoformat(),
                "hashes": {
                    "system_prompt": system_hash,
                    "task_prompt": task_hash,
                    "evidence_payload": _sha256(_json_bytes(presentation)),
                    "structured_output_schema": schema_hash,
                },
            }
            _write(directory / "intent.json", intent)
            attempts = []
            record = None
            retry_count = 0
            for attempt_number in range(MAX_TRANSIENT_RETRIES + 1):
                runner = IsolatedDiagnosticRunner(_backend())
                attempt = {
                    "attempt_number": attempt_number + 1,
                    "context_id": runner.context_id,
                    "started_at": datetime.now(UTC).isoformat(),
                    "same_frozen_request_hash": intent["hashes"]["evidence_payload"],
                }
                attempts.append(attempt)
                _write(directory / "attempts.json", attempts)
                try:
                    record = runner.run(DiagnosticInput(pair["run_id"], NEUTRAL_TASK, presentation))
                    attempt.update({
                        "status": "COMPLETED",
                        "provider_response_id": record.provider_metadata.get("request_id"),
                        "completed_at": datetime.now(UTC).isoformat(),
                    })
                    retry_count = attempt_number
                    _write(directory / "attempts.json", attempts)
                    break
                except RuntimeError as error:
                    attempt.update({
                        "status": "FAILED",
                        "error": str(error),
                        "completed_at": datetime.now(UTC).isoformat(),
                    })
                    _write(directory / "attempts.json", attempts)
                    if attempt_number == MAX_TRANSIENT_RETRIES or not _transient(str(error)):
                        completion = {
                            **intent,
                            "completion_status": "FAILED",
                            "retry_count": attempt_number,
                            "error": str(error),
                        }
                        _write(directory / "completion.json", completion)
                        _write(ROOT / "EXECUTION_RECORD.json", _summary(config))
                        raise
                    time.sleep(1)
            assert record is not None
            output_json = json.loads(json.dumps(asdict(record.output)))
            jsonschema.validate(output_json, _diagnostic_schema())
            grade = pair["grader"].grade(
                pair["run_id"], record, pair["equivalence"], pair["resolver"], True
            )
            metadata = record.provider_metadata
            completion = {
                **intent,
                "completion_status": "COMPLETED",
                "completed_at": datetime.now(UTC).isoformat(),
                "requested_model_identifier": MODEL,
                "exact_model_identifier": metadata.get("model"),
                "provider_response_id": metadata.get("request_id"),
                "http_request_id": metadata.get("http_request_id"),
                "context_id": record.context_id,
                "input_tokens": record.input_tokens,
                "output_tokens": record.output_tokens,
                "latency_seconds": record.elapsed_seconds,
                "retry_count": retry_count,
                "structured_output_valid": True,
                "citation_reference_resolution": _references(record, pair["resolver"]),
                "grader_executed": True,
                "grader_result": asdict(grade),
                "stateless_request": True,
                "conversation": metadata.get("conversation"),
                "previous_response_id": metadata.get("previous_response_id"),
                "cached_content": metadata.get("cached_content"),
                "tools": metadata.get("tools"),
            }
            _write(directory / "diagnostic-record.json", asdict(record))
            _write(directory / "grader-result.json", asdict(grade))
            _write(directory / "completion.json", completion)
            _write(ROOT / "EXECUTION_RECORD.json", _summary(config))
            request_position += 1
            print(
                f"PRIMARY_PROGRESS completed={request_position}/120 ordinal={plan['ordinal']} condition={condition}",
                flush=True,
            )
            if request_position < 120:
                time.sleep(PACE_SECONDS)
    final = _summary(config)
    final["execution_complete"] = final["requests_completed"] == 120
    final["completed_at"] = datetime.now(UTC).isoformat()
    _write(ROOT / "EXECUTION_RECORD.json", final)


if __name__ == "__main__":
    execute()
