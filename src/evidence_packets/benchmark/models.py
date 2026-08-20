from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

BENCHMARK_VERSION = "0.1.0"
EVALUATION_VERSION = "0.1.0"
SCENARIO_SCHEMA_VERSION = "0.1.0"


class Answerability(StrEnum):
    ANSWERABLE = "ANSWERABLE"
    PARTIALLY_ANSWERABLE = "PARTIALLY_ANSWERABLE"
    NOT_ANSWERABLE = "NOT_ANSWERABLE"
    INDETERMINATE = "INDETERMINATE"


@dataclass(frozen=True)
class TemporalExpectation:
    relation: str
    reference_evidence_type: str | None = None
    max_seconds: float | None = None


@dataclass(frozen=True)
class EvidenceExpectation:
    expectation_id: str
    required: bool
    description: str
    source_type: str | None = None
    evidence_type: str | None = None
    subject_selector: dict[str, Any] = field(default_factory=dict)
    field_expectations: dict[str, Any] = field(default_factory=dict)
    temporal_expectation: TemporalExpectation | None = None
    require_provenance: bool = True
    require_integrity: bool = False
    correlation_key: str | None = None
    critical_for_answerability: bool = False
    rationale: str = ""


@dataclass(frozen=True)
class ScenarioDefinition:
    scenario_id: str
    scenario_version: str
    title: str
    description: str
    category: str
    system_under_test: str
    preconditions: tuple[str, ...]
    action_or_fault: str
    ground_truth: dict[str, Any]
    expected_evidence: tuple[EvidenceExpectation, ...]
    diagnostic_question: str
    plausible_alternatives: tuple[str, ...]
    tags: tuple[str, ...] = ()
    expected_answerability: Answerability = Answerability.ANSWERABLE
    schema_version: str = SCENARIO_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["expected_answerability"] = self.expected_answerability.value
        return value

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ScenarioDefinition:
        data = dict(value)
        data["preconditions"] = tuple(data.get("preconditions", ()))
        data["plausible_alternatives"] = tuple(data.get("plausible_alternatives", ()))
        data["tags"] = tuple(data.get("tags", ()))
        data["expected_answerability"] = Answerability(
            data.get("expected_answerability", "ANSWERABLE")
        )
        data["expected_evidence"] = tuple(
            EvidenceExpectation(
                **{
                    **item,
                    "temporal_expectation": (
                        TemporalExpectation(**item["temporal_expectation"])
                        if item.get("temporal_expectation")
                        else None
                    ),
                }
            )
            for item in data["expected_evidence"]
        )
        return cls(**data)


@dataclass(frozen=True)
class ExpectationFailure:
    expectation_id: str
    description: str
    reason: str


@dataclass(frozen=True)
class CompletenessEvaluation:
    scenario_id: str
    scenario_version: str
    packet_id: str
    evaluation_version: str
    required_expected_count: int
    required_observed_count: int
    optional_expected_count: int
    optional_observed_count: int
    missing_required_evidence: tuple[ExpectationFailure, ...]
    missing_optional_evidence: tuple[ExpectationFailure, ...]
    unexpected_or_unclassified_evidence: tuple[str, ...]
    provenance_failures: tuple[ExpectationFailure, ...]
    integrity_failures: tuple[ExpectationFailure, ...]
    correlation_failures: tuple[ExpectationFailure, ...]
    completeness_score: float
    diagnostic_answerability: Answerability
    evaluation_timestamp: datetime
