from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from .identifiers import DomainValidationError
from .json_value import JsonValue

EvidenceStorageMode = Literal["embedded", "referenced", "hybrid"]
_STORAGE_MODES = {"embedded", "referenced", "hybrid"}

EvidenceAvailability = Literal[
    "available",
    "not_produced",
    "not_collected",
    "collection_failed",
    "not_retained",
    "redacted",
    "inaccessible",
    "unknown",
]
_AVAILABILITIES = {
    "available",
    "not_produced",
    "not_collected",
    "collection_failed",
    "not_retained",
    "redacted",
    "inaccessible",
    "unknown",
}


@dataclass(frozen=True)
class EvidenceStorage:
    """How an evidence item's content is retained.

    ``embedded`` means ``EvidenceItem.payload`` carries the content directly.
    ``referenced`` means the content lives outside the packet document
    (identified by ``reference_uri``) and only integrity/size metadata is
    carried inline. ``hybrid`` means both an embedded summary and an external
    reference are present.
    """

    mode: EvidenceStorageMode
    media_type: str | None = None
    byte_size: int | None = None
    content_hash: str | None = None
    reference_uri: str | None = None
    retention_notes: str | None = None

    def __post_init__(self) -> None:
        if self.mode not in _STORAGE_MODES:
            raise DomainValidationError(
                f"EvidenceStorage.mode {self.mode!r} must be one of {sorted(_STORAGE_MODES)}."
            )
        if self.mode == "referenced" and not self.reference_uri:
            raise DomainValidationError(
                "EvidenceStorage.reference_uri is required when mode is 'referenced'."
            )


@dataclass(frozen=True)
class EvidenceProvenance:
    """Where an evidence item came from and how it was collected."""

    collector_name: str
    collector_version: str
    collection_method: str
    collection_run_id: str | None = None
    redaction_policy_version: str | None = None
    redacted: bool = False


@dataclass(frozen=True)
class EvidenceIntegrity:
    canonicalization_method: str
    content_hash: str | None


@dataclass(frozen=True)
class EvidenceItem:
    """A captured artifact, structured observation, or extracted fact set.

    ``evidence_type`` must be namespaced (e.g. ``dbt.manifest``,
    ``git.working_tree_state``) so source-specific vocabulary never leaks
    into a shared, unnamespaced core.
    """

    evidence_id: str
    evidence_type: str
    source_type: str
    captured_at: datetime
    observed_at: datetime | None
    collection_run_id: str | None
    content_type: str | None
    payload: JsonValue | None
    storage: EvidenceStorage
    provenance: EvidenceProvenance
    integrity: EvidenceIntegrity | None = None

    def __post_init__(self) -> None:
        if not self.evidence_id:
            raise DomainValidationError("EvidenceItem.evidence_id must not be empty.")
        if "." not in self.evidence_type:
            raise DomainValidationError(
                f"EvidenceItem.evidence_type {self.evidence_type!r} must be "
                "namespaced, e.g. 'dbt.manifest'."
            )
        if not self.source_type:
            raise DomainValidationError("EvidenceItem.source_type must not be empty.")
        if self.storage.mode == "embedded" and self.payload is None:
            raise DomainValidationError(
                f"EvidenceItem {self.evidence_id!r} declares embedded storage "
                "but has no payload."
            )


@dataclass(frozen=True)
class ExpectedEvidence:
    """An explicit declaration of evidence this adapter expected, whether or
    not it turned out to be available.

    This is how missing evidence is represented: never as a silently absent
    key or a bare ``null``. ``availability`` distinguishes materially
    different gaps (never produced, not collected, collection failed, not
    retained, redacted, inaccessible, or genuinely unknown).
    """

    expected_evidence_id: str
    evidence_type: str
    source_type: str
    required: bool
    availability: EvidenceAvailability
    reason_code: str | None
    evidence_refs: tuple[str, ...] = ()
    collection_run_id: str | None = None
    details: Mapping[str, JsonValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.expected_evidence_id:
            raise DomainValidationError(
                "ExpectedEvidence.expected_evidence_id must not be empty."
            )
        if "." not in self.evidence_type:
            raise DomainValidationError(
                f"ExpectedEvidence.evidence_type {self.evidence_type!r} must be "
                "namespaced, e.g. 'dbt.catalog'."
            )
        if self.availability not in _AVAILABILITIES:
            raise DomainValidationError(
                f"ExpectedEvidence.availability {self.availability!r} must be "
                f"one of {sorted(_AVAILABILITIES)}."
            )
        if self.availability == "available" and not self.evidence_refs:
            raise DomainValidationError(
                f"ExpectedEvidence {self.expected_evidence_id!r} is marked "
                "'available' but has no evidence_refs."
            )
