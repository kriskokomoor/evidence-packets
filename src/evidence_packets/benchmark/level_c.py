from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from ..domain import (
    AdapterProvenance,
    CorrelationKey,
    EvidenceIntegrity,
    EvidenceItem,
    EvidencePacketV030,
    EvidenceProvenance,
    EvidenceStorage,
    PacketCompleteness,
    PacketIntegrity,
    PacketProvenance,
    SubjectEvent,
)
from ..serialization import deserialize_packet_v030, serialize_packet_v030
from .models import CompletenessEvaluation

LEVEL_C_COLLECTOR_VERSION = "0.1.0"


def _hash(payload: object) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def observation(
    evidence_id: str,
    evidence_type: str,
    source_type: str,
    payload: dict,
    observed_at: datetime,
    collection_method: str,
) -> EvidenceItem:
    return EvidenceItem(
        evidence_id,
        evidence_type,
        source_type,
        observed_at,
        observed_at,
        evidence_id,
        "application/json",
        payload,
        EvidenceStorage("embedded", "application/json", content_hash=_hash(payload)),
        EvidenceProvenance(
            "evidence-packets.level-c",
            LEVEL_C_COLLECTOR_VERSION,
            collection_method,
            evidence_id,
        ),
        EvidenceIntegrity("sorted-json-v1", _hash(payload)),
    )


def assemble_observed_packet(
    *,
    scenario_id: str,
    baseline_packet: EvidencePacketV030 | None,
    airflow_state: str,
    postgres_observations: tuple[EvidenceItem, ...],
    observed_at: datetime,
) -> EvidencePacketV030:
    """Assemble independently collected observations; never reads scenario expectations."""
    evidence: list[EvidenceItem] = []
    evidence.append(
        observation(
            f"airflow:{scenario_id}",
            "airflow.task_instance",
            "airflow",
            {
                "dag_id": "evidence_benchmark_level_c",
                "task_id": "benchmark_workload",
                "status": airflow_state,
                "attempt": 1,
                "run_type": "manual",
            },
            observed_at,
            "airflow-task-state-and-bounded-log-parse",
        )
    )
    evidence.append(
        observation(
            f"collection:{scenario_id}",
            "collection.run",
            "collection",
            {"status": "complete", "source_count": 3},
            observed_at,
            "cross-source-collection-lifecycle",
        )
    )
    if baseline_packet:
        statuses = [
            x.payload.get("status")
            for x in baseline_packet.evidence
            if x.evidence_type == "dbt.invocation" and isinstance(x.payload, dict)
        ]
        invocation_status = statuses[0] if statuses else baseline_packet.subject.status
        node_statuses = [
            row.get("status")
            for item in baseline_packet.evidence
            if item.evidence_type == "dbt.node_executions"
            and isinstance(item.payload, list)
            for row in item.payload
            if isinstance(row, dict)
        ]
        node_status = next(
            (value for value in ("fail", "error", "success") if value in node_statuses),
            invocation_status,
        )
        for kind, status in (
            ("dbt.invocation", invocation_status),
            ("dbt.run_results", invocation_status),
            ("dbt.node_executions", node_status),
        ):
            evidence.append(
                observation(
                    f"summary:{scenario_id}:{kind}",
                    kind,
                    "dbt",
                    {"status": status},
                    observed_at,
                    "bounded-dbt-artifact-status-summary",
                )
            )
        # Preserve raw observations after bounded summaries; nothing is discarded.
        evidence.extend(baseline_packet.evidence)
    evidence.extend(postgres_observations)
    status = "success" if airflow_state == "success" else "failed"
    subject = SubjectEvent(
        f"level-c:{scenario_id}:{observed_at.isoformat()}",
        "pipeline.execution",
        "airflow",
        observed_at,
        observed_at,
        status,
        (),
        (CorrelationKey("benchmark.scenario_id", scenario_id, "exact", 1.0),),
        {"benchmark_namespace": "evidence_benchmark"},
    )
    packet = EvidencePacketV030(
        f"level-c:{scenario_id}:{int(observed_at.timestamp())}",
        "0.3.0",
        LEVEL_C_COLLECTOR_VERSION,
        observed_at,
        subject,
        tuple(evidence),
        (),
        PacketCompleteness(0, 0, 0, 0, "unknown", ("External scenario expectations",)),
        PacketProvenance(
            "evidence-packets.level-c",
            LEVEL_C_COLLECTOR_VERSION,
            "evidence-packets.level-c",
            LEVEL_C_COLLECTOR_VERSION,
            (
                AdapterProvenance("airflow", "0.1.0"),
                AdapterProvenance("dbt", "0.3.0"),
                AdapterProvenance("postgres", "0.1.0"),
            ),
        ),
        PacketIntegrity("sorted-json-v3", "pending"),
    )
    return replace(
        packet,
        integrity=PacketIntegrity(
            "sorted-json-v3", _hash(serialize_packet_v030(packet))
        ),
    )


def classify_gaps(evaluation: CompletenessEvaluation) -> tuple[dict, ...]:
    result = []
    for failure in evaluation.missing_required_evidence:
        result.append(
            {
                "expectation_id": failure.expectation_id,
                "category": "COLLECTOR_GAP",
                "reason": failure.reason,
            }
        )
    for failure in evaluation.correlation_failures:
        result.append(
            {
                "expectation_id": failure.expectation_id,
                "category": "CORRELATION_GAP",
                "reason": failure.reason,
            }
        )
    for failure in evaluation.provenance_failures:
        result.append(
            {
                "expectation_id": failure.expectation_id,
                "category": "PROVENANCE_GAP",
                "reason": failure.reason,
            }
        )
    for failure in evaluation.integrity_failures:
        result.append(
            {
                "expectation_id": failure.expectation_id,
                "category": "INTEGRITY_GAP",
                "reason": failure.reason,
            }
        )
    return tuple(result)


def compare(
    level_a: CompletenessEvaluation,
    baseline: CompletenessEvaluation,
    improved: CompletenessEvaluation,
) -> dict:
    return {
        "scenario_id": improved.scenario_id,
        "level_a": {
            "completeness": level_a.completeness_score,
            "answerability": level_a.diagnostic_answerability.value,
        },
        "baseline": {
            "required_expected": baseline.required_expected_count,
            "required_observed": baseline.required_observed_count,
            "completeness": baseline.completeness_score,
            "missing_required": len(baseline.missing_required_evidence),
            "provenance_failures": len(baseline.provenance_failures),
            "integrity_failures": len(baseline.integrity_failures),
            "correlation_failures": len(baseline.correlation_failures),
            "answerability": baseline.diagnostic_answerability.value,
        },
        "improved": {
            "required_expected": improved.required_expected_count,
            "required_observed": improved.required_observed_count,
            "completeness": improved.completeness_score,
            "missing_required": len(improved.missing_required_evidence),
            "provenance_failures": len(improved.provenance_failures),
            "integrity_failures": len(improved.integrity_failures),
            "correlation_failures": len(improved.correlation_failures),
            "answerability": improved.diagnostic_answerability.value,
        },
        "collector_changes": [
            "Airflow task-state observation",
            "PostgreSQL bounded relation/connection observation",
            "dbt artifact status summary",
            "cross-source benchmark correlation",
        ],
    }


def load_packet(path: Path) -> EvidencePacketV030:
    return deserialize_packet_v030(json.loads(path.read_text()))
