from __future__ import annotations

import hashlib
import json
import statistics
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema

from .diagnosis import NEUTRAL_TASK, OPENAI_SYSTEM_PROMPT, _diagnostic_schema
from .gemini_primary_study import integrity
from .nano_provider_qualification import _json_bytes, _sha256

EXPECTED_EXECUTION_ID = "rc1-primary-manual-20260826T161954Z"
EXPECTED_MODEL = "gemini-3.1-flash-lite"
STUDY_CONTENT_COMMIT = "023afae15e9f52f41d500e393579a7d135c87945"
FREEZE_ATTESTATION_COMMIT = "cd634700866db82d7bd82efd4b3a6a233ed8f4a6"
FORMAL_FREEZE_RECORD_COMMIT = "5079194411fa4af4c593e3803e4db081f472a3eb"
INPUT_USD_PER_MILLION = 0.25
OUTPUT_USD_PER_MILLION = 1.50


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        digest.update(str(path.relative_to(root)).encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _summary(values: list[float | int]) -> dict[str, float]:
    return {
        "total": float(sum(values)),
        "mean": float(statistics.mean(values)),
        "median": float(statistics.median(values)),
    }


def _condition_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    correct = [bool(item["grader_result"]["correct"]) for item in records]
    inputs = [int(item["input_tokens"]) for item in records]
    outputs = [int(item["output_tokens"]) for item in records]
    latencies = [float(item["latency_seconds"]) for item in records]
    unsupported = [int(item["grader_result"]["unsupported_assertions"]) for item in records]
    abstentions = [bool(item["grader_result"]["justified_abstention"]) for item in records]
    resolution = Counter()
    for item in records:
        resolution.update(item["citation_reference_resolution"])
    input_cost = sum(inputs) / 1_000_000 * INPUT_USD_PER_MILLION
    output_cost = sum(outputs) / 1_000_000 * OUTPUT_USD_PER_MILLION
    return {
        "requests": len(records),
        "correct": sum(correct),
        "incorrect": len(correct) - sum(correct),
        "correctness_rate": statistics.mean(correct),
        "alternative_discrimination_mean": statistics.mean(
            item["grader_result"]["alternative_discrimination"] for item in records
        ),
        "brier_score_mean": statistics.mean(
            item["grader_result"]["brier_score"] for item in records
        ),
        "justified_abstentions": sum(abstentions),
        "justified_abstention_rate": statistics.mean(abstentions),
        "evidence_support_mean": statistics.mean(
            item["grader_result"]["evidence_support"] for item in records
        ),
        "unsupported_assertions": sum(unsupported),
        "unsupported_assertions_mean_per_response": statistics.mean(unsupported),
        "input_tokens": _summary(inputs),
        "output_tokens": _summary(outputs),
        "latency_seconds": _summary(latencies),
        "input_bytes": _summary(
            [int(item["grader_result"]["input_bytes"]) for item in records]
        ),
        "resolver_counts": {
            key: resolution.get(key, 0)
            for key in ("RESOLVED", "UNRESOLVED", "AMBIGUOUS", "UNSUPPORTED")
        },
        "provider_cost_usd": {
            "input": input_cost,
            "output": output_cost,
            "total": input_cost + output_cost,
        },
        "retries": sum(int(item["retry_count"]) for item in records),
    }


def _primary_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_condition = {
        condition: [item for item in records if item["presentation_condition"] == condition]
        for condition in ("conventional", "packet")
    }
    condition = {key: _condition_metrics(value) for key, value in by_condition.items()}
    by_pair: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for item in records:
        by_pair[item["pair_id"]][item["presentation_condition"]] = item
    differences = []
    pair_counts = Counter()
    for pair in by_pair.values():
        difference = int(pair["packet"]["grader_result"]["correct"]) - int(
            pair["conventional"]["grader_result"]["correct"]
        )
        differences.append(difference)
        pair_counts[{1: "packet_only_correct", 0: "tie", -1: "conventional_only_correct"}[difference]] += 1
    packet_minus_conventional = statistics.mean(differences)
    unsupported_difference = (
        condition["packet"]["unsupported_assertions_mean_per_response"]
        - condition["conventional"]["unsupported_assertions_mean_per_response"]
    )
    abstention_difference = (
        condition["packet"]["justified_abstention_rate"]
        - condition["conventional"]["justified_abstention_rate"]
    )
    packet_guardrails = unsupported_difference <= 0.10 and abstention_difference <= 0.10
    conventional_guardrails = unsupported_difference >= -0.10 and abstention_difference >= -0.10
    if packet_minus_conventional >= 0.10 and packet_guardrails:
        interpretation = "supports_packet_advantage"
        verdict = "RC1_PRIMARY_COMPLETE_SUPPORTS_PACKET_ADVANTAGE"
    elif packet_minus_conventional <= -0.10 and conventional_guardrails:
        interpretation = "favors_conventional"
        verdict = "RC1_PRIMARY_COMPLETE_FAVORS_CONVENTIONAL"
    else:
        interpretation = "no_demonstrated_packet_advantage"
        verdict = "RC1_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"
    scenarios = []
    for implementation_id in sorted({item["implementation_id"] for item in records}):
        subset = [item for item in records if item["implementation_id"] == implementation_id]
        conventional = [item for item in subset if item["presentation_condition"] == "conventional"]
        packet = [item for item in subset if item["presentation_condition"] == "packet"]
        conv_rate = statistics.mean(item["grader_result"]["correct"] for item in conventional)
        packet_rate = statistics.mean(item["grader_result"]["correct"] for item in packet)
        delta = packet_rate - conv_rate
        scenarios.append({
            "implementation_id": implementation_id,
            "diagnostic_class": subset[0]["scenario_class"],
            "repetitions": len({item["pair_id"] for item in subset}),
            "conventional_correct": sum(item["grader_result"]["correct"] for item in conventional),
            "conventional_rate": conv_rate,
            "packet_correct": sum(item["grader_result"]["correct"] for item in packet),
            "packet_rate": packet_rate,
            "packet_minus_conventional": delta,
            "direction": "packet" if delta > 0 else ("conventional" if delta < 0 else "tie"),
        })
    return {
        "condition_results": condition,
        "primary_outcome": {
            "definition": "mean paired repetition-level packet correctness minus conventional correctness",
            "packet_minus_conventional_correctness": packet_minus_conventional,
            "matched_pair_counts": {
                "packet_only_correct": pair_counts["packet_only_correct"],
                "conventional_only_correct": pair_counts["conventional_only_correct"],
                "tie": pair_counts["tie"],
            },
            "unsupported_assertions_packet_minus_conventional_per_response": unsupported_difference,
            "justified_abstention_packet_minus_conventional": abstention_difference,
            "material_threshold_absolute": 0.10,
            "packet_guardrails_pass": packet_guardrails,
            "conventional_guardrails_pass": conventional_guardrails,
            "statistical_test": "NOT_PREDECLARED",
            "effect_size": "raw paired correctness difference; no additional effect size predeclared",
        },
        "scenario_results": scenarios,
        "interpretation": interpretation,
        "verdict": verdict,
    }


def _validate(run: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    errors: list[str] = []
    execution = _load(run / "EXECUTION_RECORD.json")
    pre_run = _load(run / "PRE_RUN_INTEGRITY.json")
    plan_doc = _load(Path("research/rq1/study/STUDY_PLAN.json"))
    truth = _load(Path("research/rq1/study/_private/ground-truth.json"))["records"]
    plans = plan_doc["plans"]
    expected = []
    for plan in plans:
        for frozen_condition in plan["presentation_order"]:
            expected.append((
                plan,
                frozen_condition,
                "conventional" if frozen_condition == "raw" else "packet",
            ))
    directories = sorted(item for item in (run / "observations").iterdir() if item.is_dir())
    if len(directories) != 120:
        errors.append(f"expected 120 observation directories, found {len(directories)}")
    records = []
    required = ("intent.json", "attempts.json", "diagnostic-record.json", "grader-result.json", "completion.json")
    expected_hashes = {
        "system_prompt": _sha256(OPENAI_SYSTEM_PROMPT.encode()),
        "task_prompt": _sha256(NEUTRAL_TASK.encode()),
        "structured_output_schema": _sha256(_json_bytes(_diagnostic_schema())),
    }
    for position, directory in enumerate(directories):
        missing = [name for name in required if not (directory / name).exists()]
        if missing:
            errors.append(f"{directory.name}: missing {missing}")
            continue
        intent = _load(directory / "intent.json")
        attempts = _load(directory / "attempts.json")
        diagnostic = _load(directory / "diagnostic-record.json")
        grade = _load(directory / "grader-result.json")
        completion = _load(directory / "completion.json")
        if position >= len(expected):
            errors.append(f"unexpected observation position {position}")
            continue
        plan, frozen_condition, condition = expected[position]
        checks = {
            "request_position": position,
            "pair_id": plan["experiment_run_id"],
            "ordinal": plan["ordinal"],
            "implementation_id": plan["implementation_id"],
            "repetition": plan["repetition"],
            "frozen_condition": frozen_condition,
            "presentation_condition": condition,
            "scenario_class": truth[plan["experiment_run_id"]],
            "primary_study_execution_id": EXPECTED_EXECUTION_ID,
        }
        for key, expected_value in checks.items():
            if completion.get(key) != expected_value or intent.get(key) != expected_value:
                errors.append(f"{directory.name}: {key} does not match frozen plan")
        if completion.get("completion_status") != "COMPLETED":
            errors.append(f"{directory.name}: incomplete/failed completion")
        if completion.get("requested_model_identifier") != EXPECTED_MODEL:
            errors.append(f"{directory.name}: wrong model")
        if not completion.get("structured_output_valid") or not completion.get("grader_executed"):
            errors.append(f"{directory.name}: schema/grader incomplete")
        if not completion.get("stateless_request") or any(
            completion.get(key) is not None
            for key in ("conversation", "previous_response_id", "cached_content")
        ) or completion.get("tools") != []:
            errors.append(f"{directory.name}: isolation violation")
        if grade != completion.get("grader_result"):
            errors.append(f"{directory.name}: grader persistence mismatch")
        try:
            jsonschema.validate(diagnostic["output"], _diagnostic_schema())
        except jsonschema.ValidationError as error:
            errors.append(f"{directory.name}: malformed diagnostic: {error.message}")
        if not attempts or attempts[-1].get("status") != "COMPLETED":
            errors.append(f"{directory.name}: no completed provider attempt")
        if len(attempts) - 1 != completion.get("retry_count"):
            errors.append(f"{directory.name}: retry count mismatch")
        if attempts[-1].get("provider_response_id") != completion.get("provider_response_id"):
            errors.append(f"{directory.name}: response persistence mismatch")
        for key, expected_hash in expected_hashes.items():
            if completion["hashes"].get(key) != expected_hash:
                errors.append(f"{directory.name}: {key} changed")
        presentation = _load(Path(completion["source_artifact_path"]) / (
            "conventional-presentation.json" if condition == "conventional" else "packet-presentation.json"
        ))
        if completion["hashes"]["evidence_payload"] != _sha256(_json_bytes(presentation)):
            errors.append(f"{directory.name}: frozen evidence hash mismatch")
        if set(completion.get("citation_reference_resolution", {})) - {
            "RESOLVED", "UNRESOLVED", "AMBIGUOUS", "UNSUPPORTED"
        }:
            errors.append(f"{directory.name}: malformed resolver result")
        records.append(completion)
    if execution.get("primary_study_execution_id") != EXPECTED_EXECUTION_ID:
        errors.append("execution ID mismatch")
    if not execution.get("execution_complete") or execution.get("requests_completed") != 120:
        errors.append("execution record not complete")
    if execution.get("requests_failed") != 0 or not pre_run.get("passed"):
        errors.append("execution failure or pre-run integrity failure")
    pair_conditions = Counter((item["pair_id"], item["presentation_condition"]) for item in records)
    if len(pair_conditions) != 120 or any(value != 1 for value in pair_conditions.values()):
        errors.append("duplicate or missing pair/condition")
    for field in ("provider_response_id", "context_id"):
        values = [item[field] for item in records]
        if None in values or len(set(values)) != 120:
            errors.append(f"duplicate or missing {field}")
    scenario_counts = Counter(item["implementation_id"] for item in records if item["presentation_condition"] == "conventional")
    if len(scenario_counts) != 12 or set(scenario_counts.values()) != {5}:
        errors.append(f"unexpected scenario/repetition counts: {dict(scenario_counts)}")
    capture_hashes, logical_dates, operational_ids = set(), set(), set()
    equivalence_valid = 0
    for plan in plans:
        source = Path("research/rq1/study/runs") / plan["implementation_id"] / f"run-{plan['repetition'] + 1}"
        reproduction = _load(source / "reproducibility.json")
        source_artifacts = _load(source / "source-artifacts.json")
        equivalence = _load(source / "equivalence-report.json")
        airflow_states = [
            artifact["content"]
            for artifact in source_artifacts
            if artifact["artifact_id"] == "airflow-state"
        ]
        if len(airflow_states) != 1 or not airflow_states[0].get("dag_run_id"):
            errors.append(f"{source}: missing unique operational DAG run ID")
            continue
        capture_hashes.add(reproduction["capture_hash"])
        logical_dates.add(reproduction["logical_date"])
        operational_ids.add(airflow_states[0]["dag_run_id"])
        equivalence_valid += int(equivalence["valid"] and equivalence["run_id"] == plan["experiment_run_id"])
    if len(capture_hashes) != 60 or len(logical_dates) != 60 or len(operational_ids) != 60:
        errors.append("genuine-execution uniqueness failure")
    if equivalence_valid != 60:
        errors.append("evidence equivalence failure")
    validation = {
        "valid": not errors,
        "errors": errors,
        "observations": len(records),
        "matched_pairs": len({item["pair_id"] for item in records}),
        "scenario_classes": len(scenario_counts),
        "repetitions_per_scenario": sorted(set(scenario_counts.values())),
        "failed_requests": sum(item["completion_status"] != "COMPLETED" for item in records),
        "retries": sum(item["retry_count"] for item in records),
        "structured_outputs_valid": sum(item["structured_output_valid"] for item in records),
        "unique_provider_response_ids": len({item["provider_response_id"] for item in records}),
        "unique_context_ids": len({item["context_id"] for item in records}),
        "equivalent_pairs": equivalence_valid,
        "unique_capture_hashes": len(capture_hashes),
        "unique_logical_dates": len(logical_dates),
        "unique_operational_run_ids": len(operational_ids),
    }
    return records, validation


def _markdown(result: dict[str, Any]) -> str:
    primary = result["frozen_primary_results"]
    conditions = primary["condition_results"]
    lines = [
        "# RC1 frozen primary result",
        "",
        f"Execution: `{result['provenance']['primary_execution_id']}`",
        "",
        f"Validity: **{'PASS' if result['execution_validation']['valid'] else 'FAIL'}** — "
        f"{result['execution_validation']['matched_pairs']} pairs / {result['execution_validation']['observations']} observations.",
        "",
        "## Frozen Primary Results",
        "",
        "Primary outcome: paired repetition-level diagnostic correctness. The effect is packet correctness minus conventional correctness; |effect| >= 0.10 is material only with the frozen unsupported-assertion and justified-abstention guardrails.",
        "",
        "| Condition | Correct | Rate | Mean unsupported assertions | Mean evidence support |",
        "|---|---:|---:|---:|---:|",
    ]
    for name in ("conventional", "packet"):
        item = conditions[name]
        lines.append(
            f"| {name} | {item['correct']}/60 | {item['correctness_rate']:.3f} | "
            f"{item['unsupported_assertions_mean_per_response']:.3f} | {item['evidence_support_mean']:.3f} |"
        )
    outcome = primary["primary_outcome"]
    lines += [
        "",
        f"Packet-minus-conventional correctness: **{outcome['packet_minus_conventional_correctness']:.3f}**.",
        f"Matched pairs: {outcome['matched_pair_counts']['packet_only_correct']} packet-only correct, "
        f"{outcome['matched_pair_counts']['conventional_only_correct']} conventional-only correct, "
        f"{outcome['matched_pair_counts']['tie']} ties.",
        f"Formal interpretation: **{primary['interpretation']}**.",
        "",
        "No statistical significance test or additional standardized effect size was predeclared.",
        "",
        "### Scenario classes",
        "",
        "| Scenario | Reps | Conventional | Packet | Difference | Direction |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in primary["scenario_results"]:
        lines.append(
            f"| {row['implementation_id']} ({row['diagnostic_class']}) | {row['repetitions']} | {row['conventional_correct']}/5 | "
            f"{row['packet_correct']}/5 | {row['packet_minus_conventional']:.3f} | {row['direction']} |"
        )
    lines += ["", "## Operational Results", ""]
    for name in ("conventional", "packet"):
        item = conditions[name]
        lines.append(
            f"- {name}: {int(item['input_tokens']['total']):,} input tokens, "
            f"{int(item['output_tokens']['total']):,} output tokens, "
            f"mean/median latency {item['latency_seconds']['mean']:.3f}/{item['latency_seconds']['median']:.3f}s, "
            f"cost ${item['provider_cost_usd']['total']:.4f}."
        )
    operational = result["operational_results"]
    lines += [
        f"- Total primary spend: ${operational['total_provider_cost_usd']:.4f}.",
        f"- Input-token packet/conventional ratio: {operational['packet_to_conventional_input_token_ratio']:.3f}.",
        f"- Output-token packet/conventional ratio: {operational['packet_to_conventional_output_token_ratio']:.3f}.",
        "",
        "## Exploratory Observations",
        "",
        "No exploratory metric is used to alter the frozen verdict. Scenario heterogeneity above is the predeclared scenario-level direction report.",
        "",
        "## Limitations",
        "",
        "Citation resolution is a frozen secondary measure. Unresolved citations remain unresolved and diagnoses were not modified. This exploratory RC1 makes no high-powered significance claim.",
        "",
        f"Final verdict: `{primary['verdict']}`",
        "",
    ]
    return "\n".join(lines)


def finalize(run: Path) -> dict[str, Any]:
    observations = run / "observations"
    before = _tree_hash(observations)
    records, validation = _validate(run)
    if not validation["valid"]:
        raise ValueError("BLOCKED_BY_PRIMARY_DATA_INVALID: " + "; ".join(validation["errors"]))
    post_integrity = integrity()
    if not post_integrity["passed"]:
        raise ValueError("BLOCKED_BY_STUDY_DRIFT")
    metrics = _primary_metrics(records)
    conventional = metrics["condition_results"]["conventional"]
    packet = metrics["condition_results"]["packet"]
    result = {
        "schema_version": "rq1-primary-result-v1",
        "finalized_at": datetime.now(UTC).isoformat(),
        "execution_validation": validation,
        "frozen_primary_results": metrics,
        "operational_results": {
            "packet_to_conventional_input_token_ratio": packet["input_tokens"]["total"] / conventional["input_tokens"]["total"],
            "packet_to_conventional_output_token_ratio": packet["output_tokens"]["total"] / conventional["output_tokens"]["total"],
            "packet_to_conventional_mean_latency_ratio": packet["latency_seconds"]["mean"] / conventional["latency_seconds"]["mean"],
            "packet_minus_conventional_mean_latency_seconds": packet["latency_seconds"]["mean"] - conventional["latency_seconds"]["mean"],
            "total_provider_cost_usd": conventional["provider_cost_usd"]["total"] + packet["provider_cost_usd"]["total"],
            "average_cost_per_pair_usd": (conventional["provider_cost_usd"]["total"] + packet["provider_cost_usd"]["total"]) / 60,
            "average_cost_per_request_usd": (conventional["provider_cost_usd"]["total"] + packet["provider_cost_usd"]["total"]) / 120,
        },
        "analysis_specification": {
            "primary_and_secondary_outcomes": "research/rq1/METHODOLOGY.md: Outcomes and analysis",
            "manifest_primary_outcome_and_threshold": "research/rq1/EXPERIMENT_MANIFEST.md: primary_outcome and material_threshold",
            "grader_definition": "src/evidence_packets/rq1/grading.py: Grade and GroundTruthGrader.grade",
            "resolver_definition": "src/evidence_packets/rq1/references.py: ReferenceResolver.resolve",
            "ontology": "research/rq1/freeze_candidate/ONTOLOGY.json",
            "statistical_test": "NOT_PREDECLARED",
            "additional_effect_size": "NOT_PREDECLARED",
            "answerability_metric": "NOT_PREDECLARED; justified abstention is the frozen secondary outcome",
        },
        "integrity": {"pre_run": _load(run / "PRE_RUN_INTEGRITY.json"), "post_analysis": post_integrity},
        "observation_tree": {"before_sha256": before, "after_sha256": None, "unchanged": None},
        "provenance": {
            "primary_execution_id": EXPECTED_EXECUTION_ID,
            "primary_execution_path": str(run.resolve()),
            "study_content_commit": STUDY_CONTENT_COMMIT,
            "freeze_attestation_commit": FREEZE_ATTESTATION_COMMIT,
            "formal_freeze_record_commit": FORMAL_FREEZE_RECORD_COMMIT,
            "model": EXPECTED_MODEL,
            "provider_version": _load(run / "EXECUTION_RECORD.json").get("provider_version_qualified"),
            "analysis_finalizer": "evidence_packets.rq1.finalize_primary_study:rq1-primary-result-v1",
            "git_head": subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip(),
            "git_status": subprocess.run(["git", "status", "--short"], check=True, capture_output=True, text=True).stdout.splitlines(),
        },
    }
    results = run / "results"
    results.mkdir(exist_ok=False)
    (results / "PRIMARY_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    (results / "PRIMARY_RESULT.md").write_text(_markdown(result))
    after = _tree_hash(observations)
    result["observation_tree"].update({"after_sha256": after, "unchanged": before == after})
    (results / "PRIMARY_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    if before != after:
        raise RuntimeError("primary observation artifacts changed during finalization")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    print(json.dumps(finalize(args.run), indent=2, sort_keys=True))
