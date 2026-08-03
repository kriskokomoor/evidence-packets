from __future__ import annotations

from typing import Any

from ..domain import DeterministicFinding, DiagnosticEvaluation
from .packet_v030 import serialize_datetime as _iso

DIAGNOSTIC_EVALUATION_SCHEMA_VERSION = "0.1.0"
DETERMINISTIC_FINDING_SCHEMA_VERSION = "0.1.0"


def serialize_diagnostic_evaluation(evaluation: DiagnosticEvaluation) -> dict[str, Any]:
    return {
        "evaluation_id": evaluation.evaluation_id,
        "packet_id": evaluation.packet_id,
        "ruleset_id": evaluation.ruleset_id,
        "ruleset_version": evaluation.ruleset_version,
        "evaluated_at": _iso(evaluation.evaluated_at),
        "finding_refs": list(evaluation.finding_refs),
    }


def serialize_deterministic_finding(finding: DeterministicFinding) -> dict[str, Any]:
    return {
        "finding_id": finding.finding_id,
        "evaluation_id": finding.evaluation_id,
        "packet_id": finding.packet_id,
        "rule_id": finding.rule_id,
        "rule_version": finding.rule_version,
        "outcome": finding.outcome,
        "severity": finding.severity,
        "summary": finding.summary,
        "evidence_refs": list(finding.evidence_refs),
    }
