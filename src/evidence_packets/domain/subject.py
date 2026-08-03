from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from .identifiers import CorrelationKey, DomainValidationError, SourceIdentifier
from .json_value import JsonValue


@dataclass(frozen=True)
class SubjectEvent:
    """The source-neutral event about which evidence is being assembled.

    ``event_type`` must never be a source-specific value such as
    ``dbt_execution``; use ``source_identifiers`` and ``attributes`` for
    source-specific detail instead.
    """

    event_id: str
    event_type: str
    producer: str
    started_at: datetime | None
    ended_at: datetime | None
    status: str | None
    source_identifiers: tuple[SourceIdentifier, ...] = ()
    correlation_keys: tuple[CorrelationKey, ...] = ()
    attributes: Mapping[str, JsonValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.event_id:
            raise DomainValidationError("SubjectEvent.event_id must not be empty.")
        if not self.event_type:
            raise DomainValidationError("SubjectEvent.event_type must not be empty.")
        if "." not in self.event_type:
            raise DomainValidationError(
                f"SubjectEvent.event_type {self.event_type!r} must be a "
                "source-neutral dotted type such as 'pipeline.execution', not a "
                "source-specific identifier such as 'dbt_execution'."
            )
        if not self.producer:
            raise DomainValidationError("SubjectEvent.producer must not be empty.")
