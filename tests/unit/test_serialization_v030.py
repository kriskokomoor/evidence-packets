from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

from evidence_packets.assembly.integrity import compute_packet_integrity
from evidence_packets.domain import (
    EVIDENCE_PACKET_SCHEMA_VERSION,
    EvidenceItem,
    EvidencePacketV030,
    EvidenceProvenance,
    EvidenceStorage,
    PacketCompleteness,
    SourceIdentifier,
    SubjectEvent,
)
from evidence_packets.domain.packet import (
    AdapterProvenance,
    PacketIntegrity,
    PacketProvenance,
)
from evidence_packets.serialization import serialize_packet_v030
from evidence_packets.serialization.packet_v030 import canonical_hash_document

NON_UTC = timezone(timedelta(hours=-5))


def _minimal_packet(
    *, packet_id: str = "p1", created_at: datetime | None = None
) -> EvidencePacketV030:
    subject = SubjectEvent(
        event_id="run-1",
        event_type="pipeline.execution",
        producer="dbt",
        started_at=datetime(2026, 8, 3, 10, 0, tzinfo=NON_UTC),
        ended_at=datetime(2026, 8, 3, 10, 5, tzinfo=NON_UTC),
        status="success",
        source_identifiers=(SourceIdentifier("dbt.project_name", "analytics"),),
    )
    evidence = (
        EvidenceItem(
            evidence_id="ev-1",
            evidence_type="dbt.manifest",
            source_type="dbt",
            captured_at=datetime(2026, 8, 3, 10, 0, tzinfo=UTC),
            observed_at=None,
            collection_run_id="run-1",
            content_type="application/json",
            payload={"a": 1},
            storage=EvidenceStorage(mode="embedded"),
            provenance=EvidenceProvenance(
                collector_name="evidence-packets",
                collector_version="0.2.0",
                collection_method="post-invocation-artifact-parse",
            ),
        ),
    )
    completeness = PacketCompleteness(
        expected_count=1,
        available_count=1,
        missing_required_count=0,
        missing_optional_count=0,
        overall_status="complete",
    )
    provenance = PacketProvenance(
        collector_name="evidence-packets",
        collector_version="0.2.0",
        assembler_name="evidence-packets.assembly",
        assembler_version="0.3.0",
        adapters=(AdapterProvenance(source_type="dbt", adapter_version="0.3.0"),),
    )
    integrity = PacketIntegrity(
        canonicalization_method="sorted-json-v3", packet_content_hash=""
    )
    return EvidencePacketV030(
        packet_id=packet_id,
        schema_version=EVIDENCE_PACKET_SCHEMA_VERSION,
        collector_version="0.2.0",
        created_at=created_at or datetime(2026, 8, 3, 10, 5, tzinfo=UTC),
        subject=subject,
        evidence=evidence,
        expected_evidence=(),
        completeness=completeness,
        provenance=provenance,
        integrity=integrity,
    )


def test_serialize_normalizes_non_utc_timestamps_to_utc() -> None:
    packet = _minimal_packet()
    document = serialize_packet_v030(packet)
    assert document["subject"]["started_at"] == "2026-08-03T15:00:00+00:00"
    assert document["subject"]["ended_at"] == "2026-08-03T15:05:00+00:00"


def test_serialize_preserves_null_and_empty_distinctions() -> None:
    packet = _minimal_packet()
    document = serialize_packet_v030(packet)
    # A None field must round-trip as JSON null, not disappear.
    assert document["subject"]["ended_at"] is not None
    assert document["evidence"][0]["integrity"] is None
    assert document["expected_evidence"] == []


def test_canonical_hash_document_excludes_identity_and_self_referential_integrity() -> (
    None
):
    packet = _minimal_packet()
    document = serialize_packet_v030(packet)
    hashable = canonical_hash_document(document)
    assert "packet_id" not in hashable
    assert "created_at" not in hashable
    assert hashable["integrity"]["packet_content_hash"] == ""


def test_packet_integrity_is_reproducible_across_created_at_and_packet_id() -> None:
    packet_a = _minimal_packet(
        packet_id="packet-a", created_at=datetime(2026, 8, 3, 10, 5, tzinfo=UTC)
    )
    packet_b = _minimal_packet(
        packet_id="packet-b", created_at=datetime(2027, 1, 1, tzinfo=UTC)
    )
    integrity_a = compute_packet_integrity(serialize_packet_v030(packet_a))
    integrity_b = compute_packet_integrity(serialize_packet_v030(packet_b))
    assert integrity_a.packet_content_hash == integrity_b.packet_content_hash
    assert integrity_a.packet_content_hash.startswith("sha256:")


def test_packet_integrity_changes_when_material_content_changes() -> None:
    packet_a = _minimal_packet()
    packet_b = _minimal_packet()
    mutated_evidence = (
        EvidenceItem(
            evidence_id="ev-1",
            evidence_type="dbt.manifest",
            source_type="dbt",
            captured_at=packet_b.evidence[0].captured_at,
            observed_at=None,
            collection_run_id="run-1",
            content_type="application/json",
            payload={"a": 2},
            storage=EvidenceStorage(mode="embedded"),
            provenance=packet_b.evidence[0].provenance,
        ),
    )
    from dataclasses import replace

    packet_b = replace(packet_b, evidence=mutated_evidence)
    integrity_a = compute_packet_integrity(serialize_packet_v030(packet_a))
    integrity_b = compute_packet_integrity(serialize_packet_v030(packet_b))
    assert integrity_a.packet_content_hash != integrity_b.packet_content_hash
