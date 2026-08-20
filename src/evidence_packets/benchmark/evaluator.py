from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain import EvidenceItem, EvidencePacketV030
from .models import (
    EVALUATION_VERSION,
    Answerability,
    CompletenessEvaluation,
    EvidenceExpectation,
    ExpectationFailure,
    ScenarioDefinition,
)


def _lookup(value: Any, dotted_path: str) -> Any:
    for part in dotted_path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return None
    return value


def _candidates(
    expectation: EvidenceExpectation, packet: EvidencePacketV030
) -> list[EvidenceItem]:
    return [
        item
        for item in packet.evidence
        if (
            expectation.source_type is None
            or item.source_type == expectation.source_type
        )
        and (
            expectation.evidence_type is None
            or item.evidence_type == expectation.evidence_type
        )
    ]


def _subject_matches(
    expectation: EvidenceExpectation, packet: EvidencePacketV030
) -> bool:
    subject = {
        "event_id": packet.subject.event_id,
        "event_type": packet.subject.event_type,
        "status": packet.subject.status,
        "producer": packet.subject.producer,
        "attributes": dict(packet.subject.attributes),
    }
    return all(
        _lookup(subject, key) == value
        for key, value in expectation.subject_selector.items()
    )


def _temporal_matches(
    expectation: EvidenceExpectation, item: EvidenceItem, packet: EvidencePacketV030
) -> bool:
    temporal = expectation.temporal_expectation
    if temporal is None:
        return True
    observed = item.observed_at or item.captured_at
    if temporal.relation == "within_subject":
        start, end = packet.subject.started_at, packet.subject.ended_at
        return (
            start is not None and observed >= start and (end is None or observed <= end)
        )
    refs = [
        x
        for x in packet.evidence
        if x.evidence_type == temporal.reference_evidence_type
    ]
    if not refs:
        return False
    seconds = min(
        abs((observed - (x.observed_at or x.captured_at)).total_seconds()) for x in refs
    )
    return (
        temporal.relation == "within"
        and temporal.max_seconds is not None
        and seconds <= temporal.max_seconds
    )


def evaluate(
    scenario: ScenarioDefinition,
    packet: EvidencePacketV030,
    *,
    evaluated_at: datetime | None = None,
) -> CompletenessEvaluation:
    matched_ids: set[str] = set()
    missing_required: list[ExpectationFailure] = []
    missing_optional: list[ExpectationFailure] = []
    provenance: list[ExpectationFailure] = []
    integrity: list[ExpectationFailure] = []
    correlation: list[ExpectationFailure] = []
    observed_required = observed_optional = 0
    critical_missing = False

    for expected in scenario.expected_evidence:
        candidates = [
            x
            for x in _candidates(expected, packet)
            if _subject_matches(expected, packet)
            and all(
                _lookup(x.payload, key) == value
                for key, value in expected.field_expectations.items()
            )
            and _temporal_matches(expected, x, packet)
        ]
        failure = ExpectationFailure(
            expected.expectation_id, expected.description, "no matching observation"
        )
        if not candidates:
            (missing_required if expected.required else missing_optional).append(
                failure
            )
            critical_missing |= (
                expected.required and expected.critical_for_answerability
            )
            continue
        item = candidates[0]
        matched_ids.add(item.evidence_id)
        if expected.required:
            observed_required += 1
        else:
            observed_optional += 1
        if expected.require_provenance and (
            not item.provenance.collector_name or not item.provenance.collection_method
        ):
            provenance.append(
                ExpectationFailure(
                    expected.expectation_id, expected.description, "missing provenance"
                )
            )
            critical_missing |= expected.critical_for_answerability
        if expected.require_integrity and (
            item.integrity is None or not item.integrity.content_hash
        ):
            integrity.append(
                ExpectationFailure(
                    expected.expectation_id,
                    expected.description,
                    "missing integrity metadata",
                )
            )
            critical_missing |= expected.critical_for_answerability
        if expected.correlation_key and not any(
            k.namespace == expected.correlation_key
            for k in packet.subject.correlation_keys
        ):
            correlation.append(
                ExpectationFailure(
                    expected.expectation_id,
                    expected.description,
                    f"missing correlation key {expected.correlation_key}",
                )
            )
            critical_missing |= expected.critical_for_answerability

    required = sum(x.required for x in scenario.expected_evidence)
    optional = len(scenario.expected_evidence) - required
    score = observed_required / required if required else 1.0
    failures = (
        len(missing_required) + len(provenance) + len(integrity) + len(correlation)
    )
    if critical_missing:
        answerability = Answerability.NOT_ANSWERABLE
    elif failures:
        answerability = Answerability.PARTIALLY_ANSWERABLE
    elif required == 0:
        answerability = Answerability.INDETERMINATE
    else:
        answerability = Answerability.ANSWERABLE
    return CompletenessEvaluation(
        scenario.scenario_id,
        scenario.scenario_version,
        packet.packet_id,
        EVALUATION_VERSION,
        required,
        observed_required,
        optional,
        observed_optional,
        tuple(missing_required),
        tuple(missing_optional),
        tuple(
            x.evidence_id for x in packet.evidence if x.evidence_id not in matched_ids
        ),
        tuple(provenance),
        tuple(integrity),
        tuple(correlation),
        round(score, 6),
        answerability,
        evaluated_at or datetime.now(UTC),
    )
