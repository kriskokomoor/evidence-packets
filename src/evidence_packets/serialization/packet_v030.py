from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain import (
    CorrelationKey,
    EvidenceIntegrity,
    EvidenceItem,
    EvidencePacketV030,
    EvidenceProvenance,
    EvidenceStorage,
    ExpectedEvidence,
    PacketCompleteness,
    PacketProvenance,
    SourceIdentifier,
    SubjectEvent,
)
from ..domain.packet import AdapterProvenance, PacketIntegrity

CANONICALIZATION_METHOD = "sorted-json-v3"

# Fields excluded from the canonical hashing document because they are
# assembly-time metadata rather than material evidence content: packet_id and
# created_at can legitimately differ between reproductions of the same
# underlying evidence, and integrity is self-referential.
_HASH_EXCLUDED_TOP_LEVEL_FIELDS = ("packet_id", "created_at")


def serialize_datetime(value: datetime | None) -> str | None:
    """Normalize a timestamp to an ISO-8601 string in UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.isoformat()
    return value.astimezone(UTC).isoformat()


_iso = serialize_datetime


def _serialize_source_identifier(identifier: SourceIdentifier) -> dict[str, Any]:
    return {"namespace": identifier.namespace, "value": identifier.value}


def _serialize_correlation_key(key: CorrelationKey) -> dict[str, Any]:
    return {
        "namespace": key.namespace,
        "value": key.value,
        "method": key.method,
        "confidence": key.confidence,
    }


def _serialize_subject(subject: SubjectEvent) -> dict[str, Any]:
    return {
        "event_id": subject.event_id,
        "event_type": subject.event_type,
        "producer": subject.producer,
        "started_at": _iso(subject.started_at),
        "ended_at": _iso(subject.ended_at),
        "status": subject.status,
        "source_identifiers": [
            _serialize_source_identifier(identifier)
            for identifier in subject.source_identifiers
        ],
        "correlation_keys": [
            _serialize_correlation_key(key) for key in subject.correlation_keys
        ],
        "attributes": dict(subject.attributes),
    }


def _serialize_storage(storage: EvidenceStorage) -> dict[str, Any]:
    return {
        "mode": storage.mode,
        "media_type": storage.media_type,
        "byte_size": storage.byte_size,
        "content_hash": storage.content_hash,
        "reference_uri": storage.reference_uri,
        "retention_notes": storage.retention_notes,
    }


def _serialize_evidence_provenance(provenance: EvidenceProvenance) -> dict[str, Any]:
    return {
        "collector_name": provenance.collector_name,
        "collector_version": provenance.collector_version,
        "collection_method": provenance.collection_method,
        "collection_run_id": provenance.collection_run_id,
        "redaction_policy_version": provenance.redaction_policy_version,
        "redacted": provenance.redacted,
    }


def _serialize_evidence_integrity(
    integrity: EvidenceIntegrity | None,
) -> dict[str, Any] | None:
    if integrity is None:
        return None
    return {
        "canonicalization_method": integrity.canonicalization_method,
        "content_hash": integrity.content_hash,
    }


def _serialize_evidence_item(item: EvidenceItem) -> dict[str, Any]:
    return {
        "evidence_id": item.evidence_id,
        "evidence_type": item.evidence_type,
        "source_type": item.source_type,
        "captured_at": _iso(item.captured_at),
        "observed_at": _iso(item.observed_at),
        "collection_run_id": item.collection_run_id,
        "content_type": item.content_type,
        "payload": item.payload,
        "storage": _serialize_storage(item.storage),
        "provenance": _serialize_evidence_provenance(item.provenance),
        "integrity": _serialize_evidence_integrity(item.integrity),
    }


def _serialize_expected_evidence(expected: ExpectedEvidence) -> dict[str, Any]:
    return {
        "expected_evidence_id": expected.expected_evidence_id,
        "evidence_type": expected.evidence_type,
        "source_type": expected.source_type,
        "required": expected.required,
        "availability": expected.availability,
        "reason_code": expected.reason_code,
        "evidence_refs": list(expected.evidence_refs),
        "collection_run_id": expected.collection_run_id,
        "details": dict(expected.details),
    }


def _serialize_completeness(completeness: PacketCompleteness) -> dict[str, Any]:
    return {
        "expected_count": completeness.expected_count,
        "available_count": completeness.available_count,
        "missing_required_count": completeness.missing_required_count,
        "missing_optional_count": completeness.missing_optional_count,
        "overall_status": completeness.overall_status,
        "notes": list(completeness.notes),
    }


def _serialize_adapter_provenance(adapter: AdapterProvenance) -> dict[str, Any]:
    return {
        "source_type": adapter.source_type,
        "adapter_version": adapter.adapter_version,
    }


def _serialize_packet_provenance(provenance: PacketProvenance) -> dict[str, Any]:
    return {
        "collector_name": provenance.collector_name,
        "collector_version": provenance.collector_version,
        "assembler_name": provenance.assembler_name,
        "assembler_version": provenance.assembler_version,
        "adapters": [
            _serialize_adapter_provenance(adapter) for adapter in provenance.adapters
        ],
        "redaction_policy_version": provenance.redaction_policy_version,
    }


def _serialize_packet_integrity(integrity: PacketIntegrity) -> dict[str, Any]:
    return {
        "canonicalization_method": integrity.canonicalization_method,
        "packet_content_hash": integrity.packet_content_hash,
    }


def serialize_packet_v030(packet: EvidencePacketV030) -> dict[str, Any]:
    """Deterministically serialize an Evidence Packet to a JSON-safe document.

    Field order here documents the canonical shape; JSON object key order is
    not itself semantic and callers that need byte-stable output should
    ``json.dumps(..., sort_keys=True)`` as the existing CLI commands do.
    """
    return {
        "packet_id": packet.packet_id,
        "schema_version": packet.schema_version,
        "collector_version": packet.collector_version,
        "created_at": _iso(packet.created_at),
        "subject": _serialize_subject(packet.subject),
        "evidence": [_serialize_evidence_item(item) for item in packet.evidence],
        "expected_evidence": [
            _serialize_expected_evidence(expected)
            for expected in packet.expected_evidence
        ],
        "completeness": _serialize_completeness(packet.completeness),
        "provenance": _serialize_packet_provenance(packet.provenance),
        "integrity": _serialize_packet_integrity(packet.integrity),
    }


def canonical_hash_document(document: dict[str, Any]) -> dict[str, Any]:
    """Return the subset of a serialized packet document used for hashing.

    Excludes assembly-time identity (``packet_id``, ``created_at``) and the
    self-referential ``integrity`` block, consistent with how the existing
    version 0.2.0 ``packet_hash`` treats ``identity.packet_id`` and
    ``identity.packet_created_at``.
    """
    hashed = {
        key: value
        for key, value in document.items()
        if key not in _HASH_EXCLUDED_TOP_LEVEL_FIELDS
    }
    hashed["integrity"] = {**document.get("integrity", {}), "packet_content_hash": ""}
    return hashed
