from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .canonical import SourceArtifact
from .collector import CollectionRequest, ScenarioBlindCollector, SourceCapture
from .controller import ExperimentController, ScenarioImplementation
from .diagnosis import (
    NEUTRAL_TASK,
    DiagnosticInput,
    DryRunTestDouble,
    IsolatedDiagnosticRunner,
    assert_context_isolation,
)
from .equivalence import verify_equivalence
from .grading import AdjudicationRubric, GroundTruthGrader
from .leakage import scan_artifacts
from .presentations import build_conventional, build_packet
from .references import ReferenceResolver

WATERMARK = "PRE-FREEZE DRY RUN — NOT RQ1 DATA"


class _DrySource:
    name = "airflow"

    def __init__(self, outcome: str):
        self.outcome = outcome

    def capture(self, request: CollectionRequest) -> SourceCapture:
        now = datetime.now(UTC).isoformat()
        content = {
            "dag_run_id": request.dag_run_id,
            "task_id": "transform",
            "state": self.outcome,
            "observed_at": now,
        }
        artifact = SourceArtifact(
            "artifact-001",
            "airflow",
            "application/json",
            now,
            "task-instance.json",
            content,
        )
        dbt_artifact = SourceArtifact(
            "artifact-002",
            "dbt",
            "application/json",
            now,
            "run_results.json",
            {
                "metadata": {"run_id": request.dag_run_id},
                "results": [
                    {"unique_id": "model.operations.unit_01", "status": self.outcome}
                ],
            },
        )
        return SourceCapture((artifact, dbt_artifact))


def create_dry_run(
    root: Path,
    example_id: str,
    implementation_id: str,
    private_label: str,
    outcome: str,
) -> Path:
    controller = ExperimentController()
    plan = controller.schedule(
        (ScenarioImplementation(implementation_id, private_label),), 1, 7102
    )[0]
    now = datetime.now(UTC).isoformat()
    request = CollectionRequest(
        plan.experiment_run_id,
        f"manual__{now}",
        "transform:1",
        None,
        "nightly-transform",
        now,
        now,
    )
    inventory = ScenarioBlindCollector((_DrySource(outcome),)).collect(request)
    conventional, packet = build_conventional(inventory), build_packet(inventory)
    equivalence = verify_equivalence(inventory, conventional, packet)
    input_a = DiagnosticInput(plan.experiment_run_id, NEUTRAL_TASK, conventional)
    input_b = DiagnosticInput(plan.experiment_run_id, NEUTRAL_TASK, packet)
    record_a = IsolatedDiagnosticRunner(DryRunTestDouble()).run(input_a)
    record_b = IsolatedDiagnosticRunner(DryRunTestDouble()).run(input_b)
    assert_context_isolation(record_a, record_b)
    registry, capability = controller.registry_for_grader
    grader = GroundTruthGrader(
        registry,
        capability,
        AdjudicationRubric("dry-run-rubric-v0.2.0", {private_label: (private_label,)}),
    )
    resolver = ReferenceResolver(inventory)
    grade_a = grader.grade(
        plan.experiment_run_id, record_a, equivalence, resolver, False
    )
    grade_b = grader.grade(
        plan.experiment_run_id, record_b, equivalence, resolver, False
    )
    public = {
        "factual_inventory": inventory,
        "conventional": conventional,
        "packet": packet,
        "diagnostic_input_a": input_a,
        "diagnostic_input_b": input_b,
    }
    leakage = scan_artifacts(public, {implementation_id, private_label})
    target = root / example_id
    target.mkdir(parents=True, exist_ok=True)
    documents = {
        "source-artifacts.json": inventory.source_artifacts,
        "factual-inventory.json": inventory,
        "presentation-a.json": conventional,
        "presentation-b.json": packet,
        "equivalence-derivation.json": equivalence,
        "equivalence-report.json": {
            key: value
            for key, value in asdict(equivalence).items()
            if key != "derivations"
        },
        "derivation-report.json": {
            "version": equivalence.version,
            "run_id": equivalence.run_id,
            "derivations": equivalence.derivations,
        },
        "leakage-scan.json": leakage,
        "diagnostic-input-a.json": input_a,
        "diagnostic-input-b.json": input_b,
        "diagnostic-output-a.json": record_a,
        "diagnostic-output-b.json": record_b,
        "grader-output.json": {"a": grade_a, "b": grade_b},
        "reproducibility.json": {
            "watermark": WATERMARK,
            "excluded_from_study": True,
            "protocol": "rq1-pre-freeze-v0.3.0",
            "created_at": now,
            "diagnostic_subject": DryRunTestDouble.version,
            "context_ids_distinct": record_a.context_id != record_b.context_id,
        },
    }
    for name, value in documents.items():
        (target / name).write_text(
            json.dumps(value, default=lambda x: asdict(x), indent=2, sort_keys=True)
            + "\n"
        )
    return target
