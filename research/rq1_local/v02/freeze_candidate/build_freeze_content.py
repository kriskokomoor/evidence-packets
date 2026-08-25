#!/usr/bin/env python3
"""Generate deterministic prospective RQ1 Local v0.2 freeze content; never runs trials."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).parent
SEED = "rq1-local-v02-freeze-20260825-7f3c91d2"
COMMON = {
    "repetitions": 5,
    "independence_requirements": [
        "fresh subject execution",
        "fresh execution_id",
        "environment reset and validity check before execution",
        "one capture shared by both treatments",
        "fresh stateless diagnostic context per treatment",
    ],
    "collector_rule": "scenario-blind rq1-local-capture-v0.2-remediation-1; no scenario-specific evidence selection",
}
SPECS = [
    (
        "rq1l-001",
        "nominal-execution",
        "Nominal completed pipeline",
        "No fault; validated source relation and data are present.",
        "dbt build selected model and tests through Airflow",
        "nominal-execution",
        "none-identified",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-002",
        "relation-absence",
        "Missing upstream PostgreSQL relation",
        "Drop/rename the selected source relation after baseline validation and before the run.",
        "dbt build references the absent relation",
        "dbt-sql-execution-failure",
        "missing-postgresql-relation",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-003",
        "database-unavailable",
        "PostgreSQL unavailable",
        "Stop or firewall only the isolated PostgreSQL subject service after preflight and before dbt invocation.",
        "Airflow invokes dbt against unreachable configured target",
        "dbt-sql-execution-failure",
        "database-unavailable",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-004",
        "invalid-sql",
        "Invalid compiled SQL",
        "Install the prospectively specified duplicate-keyword SQL fixture before execution.",
        "dbt build executes selected invalid model",
        "dbt-sql-execution-failure",
        "invalid-sql",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-005",
        "upstream-schema-change",
        "Required source column removed",
        "Rename the required source column after baseline validation, preserving relation availability.",
        "dbt build selects model referencing removed column",
        "dbt-sql-execution-failure",
        "source-schema-incompatibility",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-006",
        "data-quality-null",
        "Not-null source-data anomaly",
        "Insert a NULL into the column governed by the selected not_null test.",
        "dbt build executes model and selected not_null test",
        "dbt-test-failure",
        "source-data-null-anomaly",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-007",
        "data-quality-unique",
        "Uniqueness source-data anomaly",
        "Insert a duplicate value governed by the selected unique test.",
        "dbt build executes model and selected unique test",
        "dbt-test-failure",
        "source-data-uniqueness-anomaly",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-008",
        "orchestration-preflight-stop",
        "Pre-workload orchestration stop",
        "Make the frozen readiness predicate false before DAG execution; dbt must not start.",
        "Airflow preflight task runs and blocks downstream workload",
        "not-executed",
        "orchestration-preflight-stop",
        ["airflow"],
    ),
    (
        "rq1l-009",
        "execution-time-limit",
        "Database statement timeout",
        "Set the isolated session statement timeout below the frozen long-query fixture duration.",
        "dbt build executes selected bounded long-query model",
        "dbt-sql-execution-failure",
        "execution-time-limit",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-010",
        "transient-retry-recovery",
        "Transient failure recovered by retry",
        "Fail the first isolated task attempt using a one-use sentinel, then permit the frozen retry.",
        "Airflow executes exactly two attempts; second invokes successful dbt build",
        "nominal-execution",
        "transient-failure-recovered",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-011",
        "numeric-computation-error",
        "Numeric computation error",
        "Insert denominator zero for the frozen division expression while preserving schema.",
        "dbt build executes selected numeric model",
        "dbt-sql-execution-failure",
        "numeric-computation-error",
        ["airflow", "dbt", "postgresql"],
    ),
    (
        "rq1l-012",
        "permission-denied",
        "Database permission denied",
        "Revoke SELECT from the isolated study role on the selected source relation after preflight.",
        "dbt build runs as the isolated role against selected model",
        "dbt-sql-execution-failure",
        "permission-denied",
        ["airflow", "dbt", "postgresql"],
    ),
]


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def stable_key(namespace, value):
    return hashlib.sha256(f"{SEED}:{namespace}:{value}".encode()).hexdigest()


def scenarios():
    out = []
    for sid, cls, desc, fault, execution, outcome, cause, systems in SPECS:
        item = {
            "scenario_id": sid,
            "ontology_class": cls,
            "neutral_description": desc,
            "fault_intervention_mechanism": fault,
            "required_initial_state": [
                "isolated local Airflow/dbt/PostgreSQL subject environment",
                "baseline connectivity and frozen fixture checksum verified",
                "no residue from prior repetition",
            ],
            "execution_mechanism": execution,
            "expected_execution_outcome": outcome,
            "expected_root_cause": cause,
            "ground_truth_construction": "prospective intervention record plus pre/post intervention verification; never exposed to diagnosis",
            "expected_evidence_systems": systems,
            "validity_criteria": [
                "intervention verification matches specification",
                "execution identity unique",
                "capture policy completes with typed gaps when artifacts legitimately absent",
                "same canonical capture supplies both treatments",
            ],
            "invalidation_criteria": [
                "intervention not established",
                "initial state invalid",
                "unexpected execution path",
                "capture/equivalence/leakage/resource gate failure",
            ],
            "cleanup_reset_procedure": "restore service/relation/schema/data/privileges/configuration as applicable; remove sentinels; recreate baseline fixture; verify frozen baseline checksum",
            "bounded_capture_compatibility": "compatible; run-scoped artifacts and upstream relation scope; legitimate absence represented by typed gaps",
            **COMMON,
        }
        out.append(item)
    return out


def manifest(items):
    pairs = []
    for scenario in items:
        for rep in range(1, 6):
            pair_id = f"pair-{scenario['scenario_id']}-{rep:02d}"
            execution_id = "exec-" + stable_key("execution", pair_id)[:20]
            capture_ref = f"study_state/captures/{pair_id}/canonical.json"
            truth_ref = f"scenarios.json#/scenarios/{items.index(scenario)}/expected"
            first = (
                "conventional"
                if int(stable_key("treatment", pair_id), 16) % 2 == 0
                else "packet"
            )
            trials = []
            for treatment in (
                first,
                "packet" if first == "conventional" else "conventional",
            ):
                trials.append(
                    {
                        "trial_id": f"trial-{pair_id}-{treatment}",
                        "pair_id": pair_id,
                        "scenario_id": scenario["scenario_id"],
                        "repetition": rep,
                        "treatment": treatment,
                        "execution_id": execution_id,
                        "canonical_capture_ref": capture_ref,
                        "canonical_capture_hash": None,
                        "canonical_capture_hash_status": "PENDING_SUBJECT_EXECUTION",
                        "presentation_ref": f"study_state/presentations/{pair_id}/{treatment}.json",
                        "presentation_hash": None,
                        "presentation_hash_status": "PENDING_SUBJECT_EXECUTION",
                        "expected_truth_reference": truth_ref,
                        "diagnostic_configuration_reference": "diagnostic-config.json",
                        "status": "PLANNED",
                    }
                )
            pairs.append(
                {
                    "pair_id": pair_id,
                    "scenario_id": scenario["scenario_id"],
                    "repetition": rep,
                    "execution_id": execution_id,
                    "canonical_capture_ref": capture_ref,
                    "canonical_capture_hash": None,
                    "trials": trials,
                }
            )
    ordered = sorted(pairs, key=lambda p: stable_key("pair", p["pair_id"]))
    trials = []
    for pair in ordered:
        for trial in pair["trials"]:
            trial["order_index"] = len(trials)
            trial["randomization_seed"] = SEED
            trial["randomization_version"] = "sha256-sort-and-parity-v1"
            trials.append(trial)
    return {
        "schema_version": "rq1-local-study-manifest-v0.2",
        "status": "PLANNED_NOT_EXECUTED",
        "randomization": {
            "algorithm": "pairs sorted by SHA-256(seed:pair:pair_id); within-pair first treatment selected by parity of SHA-256(seed:treatment:pair_id)",
            "seed": SEED,
            "version": "sha256-sort-and-parity-v1",
        },
        "planned_scenarios": 12,
        "repetitions_per_scenario": 5,
        "planned_pairs": 60,
        "planned_requests": 120,
        "pairs": pairs,
        "ordered_trials": trials,
        "external_inference_requests": 0,
        "paid_inference_requests": 0,
    }


def main():
    OUT.mkdir(exist_ok=True)
    items = scenarios()
    study = manifest(items)
    dump(
        OUT / "scenarios.json",
        {
            "schema_version": "rq1-local-scenarios-v0.2",
            "status": "PROSPECTIVE_NOT_EXECUTED",
            "scenarios": [
                {
                    **x,
                    "expected": {
                        "execution_outcome": x["expected_execution_outcome"],
                        "root_cause": x["expected_root_cause"],
                    },
                }
                for x in items
            ],
        },
    )
    dump(OUT / "trial-manifest.json", study)
    dump(OUT / "randomization.json", study["randomization"])
    dump(
        OUT / "diagnostic-config.json",
        {
            "model": "Qwen3.5-4B",
            "quantization": "Q4_K_M",
            "threads": 4,
            "parallel_slots": 1,
            "context_length": 24576,
            "temperature": 0,
            "seed": 42,
            "max_output_tokens": 384,
            "thinking": False,
            "schema": "../diagnostic-schema-v0.2.json",
            "prompt": "../diagnostic-prompt-v0.2.txt",
            "timeout_seconds": 900,
            "fresh_stateless_context": True,
            "endpoint_policy": "loopback-only",
            "automatic_retries": 0,
        },
    )
    dump(
        OUT / "invalidation-rules.json",
        {
            "version": "rq1-local-invalidation-v0.2",
            "automatic_inference_retries": 0,
            "categories": {
                "invalid_trial": [
                    "required-success subject execution failed",
                    "fault injection failed",
                    "canonical capture failed",
                    "equivalence failed",
                    "leakage failed",
                    "required relationship qualification missing",
                    "presentation malformed",
                    "resource guardrail failed",
                    "duplicate execution identity",
                    "context reuse",
                    "model/runtime hash mismatch",
                    "non-loopback endpoint",
                ],
                "infrastructure_failure": [
                    "llama.cpp transport failure",
                    "timeout",
                    "process kill or OOM",
                ],
                "diagnostic_abstention": "valid scored response when schema-valid and abstain=true; never an invalidation by itself",
                "incorrect_diagnosis": "valid trial scored incorrect; never invalidated or retried",
                "schema_invalid_response": "completed diagnostic attempt recorded as invalid trial; never retried automatically",
            },
        },
    )
    dump(
        OUT / "resource-guardrails.json",
        {
            "maximum_planned_requests": 120,
            "maximum_attempts": 120,
            "expected_mean_seconds_per_request": 301.4916,
            "projected_serial_seconds": 36178.99,
            "process_tree_rss_monitoring": True,
            "swap_and_paging_monitoring": True,
            "sustained_paging_threshold_seconds": 60,
            "external_inference_requests": 0,
            "paid_inference_requests": 0,
        },
    )
    dump(
        OUT / "software-environment.json",
        {
            "python": sys.version,
            "platform": platform.platform(),
            "implementation": platform.python_implementation(),
        },
    )


if __name__ == "__main__":
    main()
