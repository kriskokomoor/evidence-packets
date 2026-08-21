from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from .canonical import (
    CanonicalEvidenceSet,
    CorrelationDerivation,
    FactualRecord,
    SourceArtifact,
)
from .controller import ExperimentController, ScenarioImplementation
from .diagnosis import (
    NEUTRAL_TASK,
    DiagnosticInput,
    IsolatedDiagnosticRunner,
    OpenAIResponsesBackend,
    assert_context_isolation,
)
from .equivalence import DerivationRecord, EquivalenceResult
from .grading import (
    AdjudicationRubric,
    GroundTruthGrader,
    QualificationAdjudicationQueue,
)
from .references import ReferenceResolver

WATERMARK = "PRE-FREEZE QUALIFICATION — NOT RQ1 DATA"
SOURCE = Path("research/rq1/qualification/impl-001/run-2")
OUTPUT = Path("research/rq1/qualification/provider-v04/impl-001-run-2")


def _inventory(value: dict[str, Any]) -> CanonicalEvidenceSet:
    return CanonicalEvidenceSet(
        value["schema_version"],
        value["experiment_run_id"],
        value["collected_at"],
        value["collector_version"],
        tuple(SourceArtifact(**item) for item in value["source_artifacts"]),
        tuple(FactualRecord(**item) for item in value["factual_inventory"]),
        tuple(
            CorrelationDerivation(
                item["relationship_id"], tuple(item["fact_ids"]), item["rule"], item["value"]
            )
            for item in value["correlation_derivations"]
        ),
        tuple(value["capture_notices"]),
    )


def _equivalence(value: dict[str, Any]) -> EquivalenceResult:
    value = dict(value)
    value["derivations"] = tuple(
        DerivationRecord(
            item["presentation"], item["public_locator"], item["artifact_id"],
            tuple(item["fact_ids"]), item["classification"]
        )
        for item in value["derivations"]
    )
    value["failures"] = tuple(value["failures"])
    return EquivalenceResult(**value)


def qualify() -> dict[str, Any]:
    inventory = _inventory(json.loads((SOURCE / "factual-inventory.json").read_text()))
    equivalence = _equivalence(json.loads((SOURCE / "equivalence-report.json").read_text()))
    conventional = json.loads((SOURCE / "conventional-presentation.json").read_text())
    packet = json.loads((SOURCE / "packet-presentation.json").read_text())
    ontology = json.loads(Path("research/rq1/freeze_candidate/ONTOLOGY.json").read_text())

    controller = ExperimentController()
    plan = controller.schedule(
        (ScenarioImplementation("impl-001", "nominal-execution"),), 1, 318_021
    )[0]
    registry, capability = controller.registry_for_grader
    queue = QualificationAdjudicationQueue()
    grader = GroundTruthGrader(
        registry,
        capability,
        AdjudicationRubric(ontology["version"], {
            key: tuple(terms) for key, terms in ontology["classes"].items()
        }),
        queue,
    )
    resolver = ReferenceResolver(inventory)

    # Two deliberately separate backend and runner objects: exactly one request each.
    conventional_record = IsolatedDiagnosticRunner(OpenAIResponsesBackend()).run(
        DiagnosticInput(plan.experiment_run_id, NEUTRAL_TASK, conventional)
    )
    packet_record = IsolatedDiagnosticRunner(OpenAIResponsesBackend()).run(
        DiagnosticInput(plan.experiment_run_id, NEUTRAL_TASK, packet)
    )
    assert_context_isolation(conventional_record, packet_record)
    ids = {
        conventional_record.provider_metadata.get("request_id"),
        packet_record.provider_metadata.get("request_id"),
    }
    if None in ids or len(ids) != 2:
        raise RuntimeError("provider did not return two distinct response IDs")
    for record in (conventional_record, packet_record):
        metadata = record.provider_metadata
        if metadata.get("conversation") is not None:
            raise RuntimeError("provider attached a conversation")
        if metadata.get("previous_response_id") is not None:
            raise RuntimeError("provider reused a previous response")
        if metadata.get("store") is not False or metadata.get("tools") != []:
            raise RuntimeError("provider isolation configuration mismatch")

    qualification_equivalence = replace(equivalence, run_id=plan.experiment_run_id)
    conventional_grade = grader.grade(
        plan.experiment_run_id, conventional_record, qualification_equivalence,
        resolver, True,
    )
    packet_grade = grader.grade(
        plan.experiment_run_id, packet_record, qualification_equivalence,
        resolver, True,
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    documents = {
        "diagnostic-input-conventional.json": {
            "watermark": WATERMARK, "excluded_from_study": True,
            "source": str(SOURCE), "input": conventional,
        },
        "diagnostic-input-packet.json": {
            "watermark": WATERMARK, "excluded_from_study": True,
            "source": str(SOURCE), "input": packet,
        },
        "diagnostic-output-conventional.json": conventional_record,
        "diagnostic-output-packet.json": packet_record,
        "grader-output.json": {
            "watermark": WATERMARK, "excluded_from_study": True,
            "conventional": conventional_grade, "packet": packet_grade,
            "ambiguity_queue": queue.pending,
        },
    }
    for name, value in documents.items():
        (OUTPUT / name).write_text(
            json.dumps(value, default=lambda item: asdict(item), indent=2, sort_keys=True)
            + "\n"
        )
    result = {
        "status": "PASS",
        "watermark": WATERMARK,
        "excluded_from_study": True,
        "requests_sent": 2,
        "same_qualification_execution": True,
        "source": str(SOURCE),
        "contexts_distinct": conventional_record.context_id != packet_record.context_id,
        "response_ids_distinct": True,
        "provider_requests": [
            {
                **conventional_record.provider_metadata,
                "input_tokens": conventional_record.input_tokens,
                "output_tokens": conventional_record.output_tokens,
            },
            {
                **packet_record.provider_metadata,
                "input_tokens": packet_record.input_tokens,
                "output_tokens": packet_record.output_tokens,
            },
        ],
        "structured_outputs_parsed": True,
        "reference_resolver_completed": True,
        "grader_completed": True,
        "comparative_quality_computed": False,
        "prompt_tuned": False,
    }
    (OUTPUT / "PROVIDER_ISOLATION.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, sort_keys=True))
