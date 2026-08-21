from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .diagnosis import DiagnosticRecord
from .equivalence import EquivalenceResult
from .ground_truth import GroundTruthRegistry
from .references import ReferenceResolver


@dataclass(frozen=True)
class AdjudicationRubric:
    version: str
    terms_by_class: dict[str, tuple[str, ...]]

    def adjudicate(self, text: str) -> str | None:
        matched = self.matches(text)
        return matched[0] if len(matched) == 1 else None

    def matches(self, text: str) -> tuple[str, ...]:
        return tuple(
            label
            for label, terms in self.terms_by_class.items()
            if any(term.casefold() in text.casefold() for term in terms)
        )


class BlindedAdjudicator(Protocol):
    version: str

    def adjudicate(
        self, diagnosis_text: str, allowed_classes: tuple[str, ...]
    ) -> str | None: ...


@dataclass
class QualificationAdjudicationQueue:
    """Frozen human procedure: queues text without run/treatment/presentation identity."""

    version: str = "rq1-blinded-human-adjudication-v1"

    def __post_init__(self) -> None:
        self.pending: list[dict[str, object]] = []

    def adjudicate(self, diagnosis_text: str, allowed_classes: tuple[str, ...]) -> None:
        self.pending.append(
            {
                "diagnosis_text": diagnosis_text,
                "allowed_classes": allowed_classes,
                "blinded_fields": ("run_id", "treatment", "presentation"),
            }
        )


@dataclass(frozen=True)
class Grade:
    adjudicated_class: str | None
    correct: bool
    alternative_discrimination: float
    brier_score: float
    justified_abstention: bool
    evidence_support: float
    unsupported_assertions: int
    elapsed_seconds: float
    input_bytes: int
    input_tokens: int | None
    output_tokens: int | None


class GroundTruthGrader:
    VERSION = "rq1-grader-v0.2.0"

    def __init__(
        self,
        registry: GroundTruthRegistry,
        capability: object,
        rubric: AdjudicationRubric,
        ambiguity_adjudicator: BlindedAdjudicator | None = None,
    ):
        self._registry, self._capability, self._rubric = registry, capability, rubric
        self._ambiguity_adjudicator = ambiguity_adjudicator

    def grade(
        self,
        run_id: str,
        record: DiagnosticRecord,
        equivalence: EquivalenceResult,
        reference_resolver: ReferenceResolver,
        evidence_sufficient: bool,
    ) -> Grade:
        if not equivalence.valid or equivalence.run_id != run_id:
            raise ValueError("invalidated trial must not be graded")
        truth = self._registry.read(self._capability, run_id)  # type: ignore[arg-type]
        output = record.output
        matched = self._rubric.matches(output.diagnosis_text)
        adjudicated = (
            None if output.abstain else (matched[0] if len(matched) == 1 else None)
        )
        if not output.abstain and len(matched) != 1 and self._ambiguity_adjudicator:
            adjudicated = self._ambiguity_adjudicator.adjudicate(
                output.diagnosis_text, tuple(sorted(self._rubric.terms_by_class))
            )
        correct = adjudicated == truth.classification
        considered = {
            self._rubric.adjudicate(x) for x in output.alternatives_considered
        }
        alternatives = set(truth.acceptable_alternatives)
        discrimination = (
            len(considered & alternatives) / len(alternatives) if alternatives else 1.0
        )
        supported = sum(
            reference_resolver.resolve(reference).resolution == "RESOLVED"
            for reference in output.supporting_references
        )
        support_score = (
            supported / len(output.supporting_references)
            if output.supporting_references
            else 0.0
        )
        unsupported = sum(
            not claim.supporting_references
            or not any(
                reference_resolver.resolve(reference).resolution == "RESOLVED"
                for reference in claim.supporting_references
            )
            for claim in output.factual_claims
        )
        return Grade(
            adjudicated,
            correct,
            discrimination,
            (output.confidence - float(correct)) ** 2,
            output.abstain and not evidence_sufficient,
            support_score,
            unsupported,
            record.elapsed_seconds,
            record.input_bytes,
            record.input_tokens,
            record.output_tokens,
        )
