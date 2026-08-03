from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .identifiers import DomainValidationError

_OUTCOMES = {"pass", "fail", "inconclusive"}
_SEVERITIES = {"info", "warning", "error", "critical"}


@dataclass(frozen=True)
class DiagnosticEvaluation:
    """One run of a deterministic ruleset against a packet's evidence.

    Evaluations are a separate lifecycle keyed to ``packet_id`` and
    ``evidence`` identifiers; they are never persisted inside
    :class:`~evidence_packets.domain.packet.EvidencePacketV030` itself, since
    findings are derived judgments, not immutable source evidence, and a
    packet must remain re-evaluable as rulesets evolve without rewriting it.
    """

    evaluation_id: str
    packet_id: str
    ruleset_id: str
    ruleset_version: str
    evaluated_at: datetime
    finding_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for label, value in (
            ("evaluation_id", self.evaluation_id),
            ("packet_id", self.packet_id),
            ("ruleset_id", self.ruleset_id),
            ("ruleset_version", self.ruleset_version),
        ):
            if not value:
                raise DomainValidationError(
                    f"DiagnosticEvaluation.{label} must not be empty."
                )


@dataclass(frozen=True)
class DeterministicFinding:
    """One deterministic, evidence-linked output of a diagnostic evaluation.

    Findings are judgments derived from evidence, not evidence themselves;
    they must always cite the evidence they were derived from via
    ``evidence_refs`` rather than restating evidence content.
    """

    finding_id: str
    evaluation_id: str
    packet_id: str
    rule_id: str
    rule_version: str
    outcome: str
    severity: str
    summary: str
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for label, value in (
            ("finding_id", self.finding_id),
            ("evaluation_id", self.evaluation_id),
            ("packet_id", self.packet_id),
            ("rule_id", self.rule_id),
            ("rule_version", self.rule_version),
            ("summary", self.summary),
        ):
            if not value:
                raise DomainValidationError(
                    f"DeterministicFinding.{label} must not be empty."
                )
        if self.outcome not in _OUTCOMES:
            raise DomainValidationError(
                f"DeterministicFinding.outcome {self.outcome!r} must be one of "
                f"{sorted(_OUTCOMES)}."
            )
        if self.severity not in _SEVERITIES:
            raise DomainValidationError(
                f"DeterministicFinding.severity {self.severity!r} must be one "
                f"of {sorted(_SEVERITIES)}."
            )
        if not self.evidence_refs:
            raise DomainValidationError(
                f"DeterministicFinding {self.finding_id!r} must cite at least "
                "one evidence_refs entry; findings must not be freestanding."
            )
