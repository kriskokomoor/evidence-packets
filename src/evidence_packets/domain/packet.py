from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .completeness import PacketCompleteness
from .evidence import EvidenceItem, ExpectedEvidence
from .identifiers import DomainValidationError
from .subject import SubjectEvent

EVIDENCE_PACKET_SCHEMA_VERSION = "0.3.0"


@dataclass(frozen=True)
class AdapterProvenance:
    source_type: str
    adapter_version: str


@dataclass(frozen=True)
class PacketProvenance:
    """How the packet was assembled, distinct from how each evidence item was
    collected (see :class:`~evidence_packets.domain.evidence.EvidenceProvenance`)."""

    collector_name: str
    collector_version: str
    assembler_name: str
    assembler_version: str
    adapters: tuple[AdapterProvenance, ...]
    redaction_policy_version: str | None = None


@dataclass(frozen=True)
class PacketIntegrity:
    canonicalization_method: str
    packet_content_hash: str


@dataclass(frozen=True)
class EvidencePacketV030:
    """The source-neutral Evidence Packet.

    No required field here may depend on dbt or any other single source;
    source-specific detail belongs in ``subject.attributes``,
    ``subject.source_identifiers``, and namespaced ``evidence`` items.
    """

    packet_id: str
    schema_version: str
    collector_version: str
    created_at: datetime
    subject: SubjectEvent
    evidence: tuple[EvidenceItem, ...]
    expected_evidence: tuple[ExpectedEvidence, ...]
    completeness: PacketCompleteness
    provenance: PacketProvenance
    integrity: PacketIntegrity

    def __post_init__(self) -> None:
        if self.schema_version != EVIDENCE_PACKET_SCHEMA_VERSION:
            raise DomainValidationError(
                f"EvidencePacketV030.schema_version must be "
                f"{EVIDENCE_PACKET_SCHEMA_VERSION!r}, got {self.schema_version!r}."
            )
        if not self.packet_id:
            raise DomainValidationError(
                "EvidencePacketV030.packet_id must not be empty."
            )
        evidence_ids = [item.evidence_id for item in self.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise DomainValidationError(
                "EvidencePacketV030.evidence contains duplicate evidence_id values."
            )
