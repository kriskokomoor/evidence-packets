from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from evidence_packets.domain import (
    DeterministicFinding,
    DiagnosticEvaluation,
    DomainValidationError,
)
from evidence_packets.serialization import (
    serialize_deterministic_finding,
    serialize_diagnostic_evaluation,
)
from evidence_packets.validation import validate_json_document

REPO_ROOT = Path(__file__).parents[2]
EVALUATION_SCHEMA = (
    REPO_ROOT / "src/evidence_packets/schemas/diagnostic-evaluation-v0.1.0.schema.json"
)
FINDING_SCHEMA = (
    REPO_ROOT / "src/evidence_packets/schemas/deterministic-finding-v0.1.0.schema.json"
)


def test_deterministic_finding_requires_at_least_one_evidence_ref() -> None:
    with pytest.raises(DomainValidationError):
        DeterministicFinding(
            finding_id="f1",
            evaluation_id="e1",
            packet_id="p1",
            rule_id="r1",
            rule_version="1",
            outcome="fail",
            severity="warning",
            summary="something",
            evidence_refs=(),
        )


def test_deterministic_finding_rejects_unknown_outcome_or_severity() -> None:
    with pytest.raises(DomainValidationError):
        DeterministicFinding(
            finding_id="f1",
            evaluation_id="e1",
            packet_id="p1",
            rule_id="r1",
            rule_version="1",
            outcome="maybe",  # type: ignore[arg-type]
            severity="warning",
            summary="something",
            evidence_refs=("ev-1",),
        )
    with pytest.raises(DomainValidationError):
        DeterministicFinding(
            finding_id="f1",
            evaluation_id="e1",
            packet_id="p1",
            rule_id="r1",
            rule_version="1",
            outcome="fail",
            severity="catastrophic",  # type: ignore[arg-type]
            summary="something",
            evidence_refs=("ev-1",),
        )


def test_diagnostic_evaluation_and_finding_serialize_and_validate() -> None:
    evaluation = DiagnosticEvaluation(
        evaluation_id="eval-1",
        packet_id="packet-1",
        ruleset_id="ruleset-1",
        ruleset_version="0.1.0",
        evaluated_at=datetime(2026, 8, 3, tzinfo=UTC),
        finding_refs=("finding-1",),
    )
    finding = DeterministicFinding(
        finding_id="finding-1",
        evaluation_id="eval-1",
        packet_id="packet-1",
        rule_id="rule-1",
        rule_version="1",
        outcome="fail",
        severity="warning",
        summary="Required artifact was missing.",
        evidence_refs=("expected:dbt.manifest",),
    )
    evaluation_document = serialize_diagnostic_evaluation(evaluation)
    finding_document = serialize_deterministic_finding(finding)

    validate_json_document(
        evaluation_document, EVALUATION_SCHEMA, label="Diagnostic Evaluation"
    )
    validate_json_document(
        finding_document, FINDING_SCHEMA, label="Deterministic Finding"
    )
    assert evaluation_document["finding_refs"] == ["finding-1"]
    assert finding_document["evidence_refs"] == ["expected:dbt.manifest"]
