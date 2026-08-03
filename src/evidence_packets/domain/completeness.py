from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .identifiers import DomainValidationError

PacketCompletenessStatus = Literal["complete", "partial", "incomplete", "unknown"]
_STATUSES = {"complete", "partial", "incomplete", "unknown"}


@dataclass(frozen=True)
class PacketCompleteness:
    """Aggregate completeness of the packet's declared expected evidence."""

    expected_count: int
    available_count: int
    missing_required_count: int
    missing_optional_count: int
    overall_status: PacketCompletenessStatus
    notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.overall_status not in _STATUSES:
            raise DomainValidationError(
                f"PacketCompleteness.overall_status {self.overall_status!r} "
                f"must be one of {sorted(_STATUSES)}."
            )
        for field_name, value in (
            ("expected_count", self.expected_count),
            ("available_count", self.available_count),
            ("missing_required_count", self.missing_required_count),
            ("missing_optional_count", self.missing_optional_count),
        ):
            if value < 0:
                raise DomainValidationError(
                    f"PacketCompleteness.{field_name} must not be negative."
                )
