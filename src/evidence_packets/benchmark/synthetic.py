from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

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
from .models import EvidenceExpectation, ScenarioDefinition

FIXED_TIME = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _payload(fields: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for path, value in fields.items():
        target = result
        parts = path.split(".")
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = value
    return result


def synthetic_packet(scenario: ScenarioDefinition) -> EvidencePacketV030:
    items = tuple(_item(x, index) for index, x in enumerate(scenario.expected_evidence))
    correlations = tuple(
        CorrelationKey(x.correlation_key, "synthetic-correlation", "exact", 1.0)
        for x in scenario.expected_evidence
        if x.correlation_key
    )
    selectors = {
        k: v for x in scenario.expected_evidence for k, v in x.subject_selector.items()
    }
    subject = SubjectEvent(
        event_id=f"benchmark:{scenario.scenario_id}",
        event_type=selectors.get("event_type", "pipeline.execution"),
        producer="benchmark.synthetic",
        started_at=FIXED_TIME,
        ended_at=FIXED_TIME + timedelta(seconds=10),
        status=selectors.get("status", scenario.ground_truth.get("status", "failed")),
        correlation_keys=correlations,
        attributes={
            k.removeprefix("attributes."): v
            for k, v in selectors.items()
            if k.startswith("attributes.")
        },
    )
    return EvidencePacketV030(
        packet_id=f"synthetic:{scenario.scenario_id}",
        schema_version="0.3.0",
        collector_version="benchmark-0.1.0",
        created_at=FIXED_TIME,
        subject=subject,
        evidence=items,
        expected_evidence=(),
        completeness=PacketCompleteness(
            0, 0, 0, 0, "unknown", ("Scenario expectations remain external",)
        ),
        provenance=PacketProvenance(
            "benchmark.synthetic",
            "0.1.0",
            "benchmark.synthetic",
            "0.1.0",
            (AdapterProvenance("synthetic", "0.1.0"),),
        ),
        integrity=PacketIntegrity("sorted-json-v3", "synthetic-packet-hash"),
    )


def _item(expected: EvidenceExpectation, index: int) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=f"synthetic:{expected.expectation_id}",
        evidence_type=expected.evidence_type or "benchmark.observation",
        source_type=expected.source_type or "synthetic",
        captured_at=FIXED_TIME + timedelta(seconds=index),
        observed_at=FIXED_TIME + timedelta(seconds=index),
        collection_run_id="synthetic-run",
        content_type="application/json",
        payload=_payload(expected.field_expectations),
        storage=EvidenceStorage("embedded", "application/json"),
        provenance=EvidenceProvenance(
            "benchmark.synthetic", "0.1.0", "scenario-fixture", "synthetic-run"
        ),
        integrity=EvidenceIntegrity("sorted-json-v1", f"hash-{index}")
        if expected.require_integrity
        else None,
    )


def mutate_packet(packet: EvidencePacketV030, mutation: str) -> EvidencePacketV030:
    """Disposable Level B mutations; the input packet is never changed in place."""
    if mutation == "remove_required":
        return replace(packet, evidence=packet.evidence[1:])
    if mutation == "remove_provenance":
        first = replace(
            packet.evidence[0],
            provenance=replace(packet.evidence[0].provenance, collector_name=""),
        )
        return replace(packet, evidence=(first, *packet.evidence[1:]))
    if mutation == "break_correlation":
        return replace(packet, subject=replace(packet.subject, correlation_keys=()))
    if mutation == "remove_integrity":
        index = next(
            (i for i, item in enumerate(packet.evidence) if item.integrity is not None),
            0,
        )
        items = list(packet.evidence)
        items[index] = replace(items[index], integrity=None)
        return replace(packet, evidence=tuple(items))
    raise ValueError(f"Unknown mutation: {mutation}")
