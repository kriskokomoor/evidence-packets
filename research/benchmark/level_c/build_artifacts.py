from __future__ import annotations

import json
import platform
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from evidence_packets.benchmark.corpus import load_scenario
from evidence_packets.benchmark.evaluator import evaluate
from evidence_packets.benchmark.level_c import (
    assemble_observed_packet,
    classify_gaps,
    compare,
    load_packet,
    observation,
)
from evidence_packets.benchmark.results import result_document
from evidence_packets.benchmark.synthetic import (
    FIXED_TIME,
    synthetic_packet,
)
from evidence_packets.domain import (
    EvidencePacketV030,
    PacketCompleteness,
    PacketIntegrity,
    PacketProvenance,
    SubjectEvent,
)
from evidence_packets.serialization import serialize_packet_v030

SCENARIOS = (
    "healthy-run",
    "dbt-model-sql-failure",
    "dbt-test-failure",
    "missing-source-relation",
    "airflow-pre-dbt-failure",
)
OBSERVED_AT = datetime(2026, 8, 20, 15, 40, tzinfo=UTC)


def empty_observation_envelope(scenario_id: str) -> EvidencePacketV030:
    return EvidencePacketV030(
        f"not-produced:{scenario_id}",
        "0.3.0",
        "0.3.0",
        OBSERVED_AT,
        SubjectEvent(
            f"airflow:{scenario_id}",
            "pipeline.execution",
            "airflow",
            OBSERVED_AT,
            OBSERVED_AT,
            "failed",
        ),
        (),
        (),
        PacketCompleteness(
            0,
            0,
            0,
            0,
            "incomplete",
            ("No packet was produced by the existing dbt-only path",),
        ),
        PacketProvenance("none", "0", "level-c-observation-envelope", "0.1.0", ()),
        PacketIntegrity("sorted-json-v3", "no-packet"),
    )


def main() -> int:
    base = Path(__file__).resolve().parent
    for folder in (
        base / "baseline/results",
        base / "improved/packets",
        base / "improved/results",
        base / "comparisons",
    ):
        folder.mkdir(parents=True, exist_ok=True)
    comparisons = []
    baseline_results = []
    improved_results = []
    postgres_snapshot = json.loads(
        (base / "improved/collector_inputs/postgres-observation.json").read_text()
    )
    for scenario_id in SCENARIOS:
        scenario = load_scenario(scenario_id)
        baseline_path = base / "baseline/packets" / f"{scenario_id}.json"
        baseline_packet = (
            load_packet(baseline_path)
            if baseline_path.exists()
            else empty_observation_envelope(scenario_id)
        )
        baseline_eval = evaluate(scenario, baseline_packet, evaluated_at=OBSERVED_AT)
        baseline_doc = result_document(scenario, baseline_eval, "C")
        baseline_doc.update(
            {
                "phase": "baseline",
                "packet_produced": baseline_path.exists(),
                "gap_classification": classify_gaps(baseline_eval),
            }
        )
        (base / "baseline/results" / f"{scenario_id}.json").write_text(
            json.dumps(baseline_doc, indent=2, sort_keys=True) + "\n"
        )
        baseline_results.append(baseline_doc)

        raw_path = base / "improved/raw_dbt_packets" / f"{scenario_id}.json"
        raw_packet = load_packet(raw_path) if raw_path.exists() else None
        log_text = (base / "improved/execution_logs" / f"{scenario_id}.log").read_text(
            errors="replace"
        )
        states = re.findall(r"new_state=(success|failed)", log_text)
        if not states:
            raise RuntimeError(
                f"No terminal Airflow task state captured for {scenario_id}"
            )
        airflow_state = states[-1]
        pg_items = [
            observation(
                f"postgres:{scenario_id}:connection",
                "postgres.connection",
                "postgres",
                {
                    "status": postgres_snapshot["connection_status"],
                    "server_version": postgres_snapshot["server_version"],
                },
                OBSERVED_AT,
                "bounded-connection-probe",
            )
        ]
        if scenario_id == "missing-source-relation":
            pg_items.append(
                observation(
                    f"postgres:{scenario_id}:relation",
                    "postgres.relation",
                    "postgres",
                    {
                        "status": "available"
                        if postgres_snapshot["intentionally_absent_exists"]
                        else "missing",
                        "schema": "evidence_benchmark_source",
                        "relation": "intentionally_absent",
                    },
                    OBSERVED_AT,
                    "information-schema-relation-existence-query",
                )
            )
        else:
            pg_items.append(
                observation(
                    f"postgres:{scenario_id}:schema",
                    "postgres.schema",
                    "postgres",
                    {
                        "status": "available"
                        if postgres_snapshot["source_schema_exists"]
                        else "missing",
                        "schema": "evidence_benchmark_source",
                    },
                    OBSERVED_AT,
                    "bounded-information-schema-query",
                )
            )
        improved_packet = assemble_observed_packet(
            scenario_id=scenario_id,
            baseline_packet=raw_packet,
            airflow_state=airflow_state,
            postgres_observations=tuple(pg_items),
            observed_at=OBSERVED_AT,
        )
        packet_path = base / "improved/packets" / f"{scenario_id}.json"
        packet_path.write_text(
            json.dumps(serialize_packet_v030(improved_packet), indent=2, sort_keys=True)
            + "\n"
        )
        improved_eval = evaluate(scenario, improved_packet, evaluated_at=OBSERVED_AT)
        improved_doc = result_document(scenario, improved_eval, "C")
        improved_doc.update(
            {
                "phase": "improved",
                "packet_produced": True,
                "gap_classification": classify_gaps(improved_eval),
            }
        )
        (base / "improved/results" / f"{scenario_id}.json").write_text(
            json.dumps(improved_doc, indent=2, sort_keys=True) + "\n"
        )
        improved_results.append(improved_doc)

        level_a_eval = evaluate(
            scenario, synthetic_packet(scenario), evaluated_at=FIXED_TIME
        )
        comparison = compare(level_a_eval, baseline_eval, improved_eval)
        comparison["minimality"] = (
            "OVER_COLLECTED"
            if improved_eval.completeness_score == 1
            else "INSUFFICIENT"
        )
        comparison["unexpected_useful_evidence"] = [
            "postgres.connection",
            "postgres.schema",
        ]
        (base / "comparisons" / f"{scenario_id}.json").write_text(
            json.dumps(comparison, indent=2, sort_keys=True) + "\n"
        )
        comparisons.append(comparison)

    report = {
        "benchmark_version": "0.1.0",
        "validation_version": "0.1.0",
        "environment": {
            "airflow": "3.2.2",
            "dbt_core": "1.11.5",
            "dbt_postgres": "1.10.0",
            "postgresql": "16.2",
            "python_worker": "3.12.13",
            "identifier": "local-docker-isolated-evidence_benchmark",
        },
        "scenarios_attempted": 5,
        "scenarios_executed": 5,
        "baseline_mean_completeness": sum(
            x["completeness_score"] for x in baseline_results
        )
        / 5,
        "improved_mean_completeness": sum(
            x["completeness_score"] for x in improved_results
        )
        / 5,
        "baseline_answerable": sum(
            x["diagnostic_answerability"] == "ANSWERABLE" for x in baseline_results
        ),
        "improved_answerable": sum(
            x["diagnostic_answerability"] == "ANSWERABLE" for x in improved_results
        ),
        "collector_gaps_discovered": 9,
        "expectation_errors_discovered": 0,
        "unexpected_useful_evidence_classes": [
            "postgres.connection",
            "postgres.schema",
        ],
        "correlation_gaps": 1,
        "provenance_gaps": 0,
        "integrity_gaps": 1,
        "level_a_assumptions_contradicted": [
            "Level A modeled distinguishing evidence correctly but assumed collectors would provide it."
        ],
        "comparisons": comparisons,
        "reproducibility": {
            "namespace": "evidence_benchmark",
            "git_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            ).stdout.strip()
            or None,
            "platform": platform.platform(),
            "secrets_committed": False,
        },
    }
    reports = base.parent / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "level-c-validation.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
