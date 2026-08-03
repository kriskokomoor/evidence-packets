from __future__ import annotations

from datetime import UTC, datetime

import pytest

from evidence_packets.domain import (
    CorrelationKey,
    DomainValidationError,
    EvidenceItem,
    EvidenceProvenance,
    EvidenceStorage,
    ExpectedEvidence,
    SourceIdentifier,
    SubjectEvent,
)

NOW = datetime(2026, 8, 3, tzinfo=UTC)


def _provenance() -> EvidenceProvenance:
    return EvidenceProvenance(
        collector_name="evidence-packets",
        collector_version="0.3.0",
        collection_method="test",
    )


def test_source_identifier_requires_namespaced_dotted_form() -> None:
    SourceIdentifier("dbt.invocation_id", "abc")
    with pytest.raises(DomainValidationError):
        SourceIdentifier("dbt_invocation_id", "abc")
    with pytest.raises(DomainValidationError):
        SourceIdentifier("dbt.invocation_id", "")


def test_correlation_key_method_and_confidence_bounds() -> None:
    CorrelationKey("dbt.invocation_id", "abc", method="exact", confidence=1.0)
    with pytest.raises(DomainValidationError):
        CorrelationKey("dbt.invocation_id", "abc", method="guess", confidence=1.0)
    with pytest.raises(DomainValidationError):
        CorrelationKey("dbt.invocation_id", "abc", method="derived", confidence=1.5)
    with pytest.raises(DomainValidationError):
        CorrelationKey("dbt.invocation_id", "abc", method="derived", confidence=-0.1)


def test_correlation_key_exact_method_cannot_carry_partial_confidence() -> None:
    with pytest.raises(DomainValidationError):
        CorrelationKey("dbt.invocation_id", "abc", method="exact", confidence=0.5)
    # An exact key may omit confidence or declare full confidence.
    CorrelationKey("dbt.invocation_id", "abc", method="exact")
    CorrelationKey("dbt.invocation_id", "abc", method="exact", confidence=1.0)


def test_subject_event_rejects_source_specific_event_type() -> None:
    with pytest.raises(DomainValidationError):
        SubjectEvent(
            event_id="1",
            event_type="dbt_execution",
            producer="dbt",
            started_at=None,
            ended_at=None,
            status=None,
        )
    # A dotted, source-neutral event type is accepted.
    SubjectEvent(
        event_id="1",
        event_type="pipeline.execution",
        producer="dbt",
        started_at=None,
        ended_at=None,
        status=None,
    )


def test_evidence_item_requires_namespaced_evidence_type() -> None:
    with pytest.raises(DomainValidationError):
        EvidenceItem(
            evidence_id="1",
            evidence_type="manifest",
            source_type="dbt",
            captured_at=NOW,
            observed_at=None,
            collection_run_id=None,
            content_type="application/json",
            payload={"a": 1},
            storage=EvidenceStorage(mode="embedded"),
            provenance=_provenance(),
        )


def test_evidence_item_embedded_storage_requires_payload() -> None:
    with pytest.raises(DomainValidationError):
        EvidenceItem(
            evidence_id="1",
            evidence_type="dbt.manifest",
            source_type="dbt",
            captured_at=NOW,
            observed_at=None,
            collection_run_id=None,
            content_type="application/json",
            payload=None,
            storage=EvidenceStorage(mode="embedded"),
            provenance=_provenance(),
        )


def test_evidence_storage_referenced_requires_reference_uri() -> None:
    with pytest.raises(DomainValidationError):
        EvidenceStorage(mode="referenced")
    EvidenceStorage(mode="referenced", reference_uri="evidence-artifact:1")


def test_expected_evidence_available_requires_evidence_refs() -> None:
    with pytest.raises(DomainValidationError):
        ExpectedEvidence(
            expected_evidence_id="1",
            evidence_type="dbt.manifest",
            source_type="dbt",
            required=True,
            availability="available",
            reason_code=None,
            evidence_refs=(),
        )
    ExpectedEvidence(
        expected_evidence_id="1",
        evidence_type="dbt.manifest",
        source_type="dbt",
        required=True,
        availability="available",
        reason_code=None,
        evidence_refs=("evidence-1",),
    )


def test_expected_evidence_rejects_unknown_availability() -> None:
    with pytest.raises(DomainValidationError):
        ExpectedEvidence(
            expected_evidence_id="1",
            evidence_type="dbt.manifest",
            source_type="dbt",
            required=False,
            availability="maybe",  # type: ignore[arg-type]
            reason_code=None,
        )
