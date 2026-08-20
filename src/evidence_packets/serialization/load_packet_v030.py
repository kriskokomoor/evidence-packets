from __future__ import annotations

from datetime import datetime

from ..domain import (
    AdapterProvenance,
    CorrelationKey,
    EvidenceIntegrity,
    EvidenceItem,
    EvidencePacketV030,
    EvidenceProvenance,
    EvidenceStorage,
    ExpectedEvidence,
    PacketCompleteness,
    PacketIntegrity,
    PacketProvenance,
    SourceIdentifier,
    SubjectEvent,
)


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def deserialize_packet_v030(doc: dict) -> EvidencePacketV030:
    subject = doc["subject"]
    evidence = tuple(
        EvidenceItem(
            x["evidence_id"],
            x["evidence_type"],
            x["source_type"],
            _dt(x["captured_at"]),
            _dt(x.get("observed_at")),
            x.get("collection_run_id"),
            x.get("content_type"),
            x.get("payload"),
            EvidenceStorage(**x["storage"]),
            EvidenceProvenance(**x["provenance"]),
            EvidenceIntegrity(**x["integrity"]) if x.get("integrity") else None,
        )
        for x in doc["evidence"]
    )
    expected = tuple(
        ExpectedEvidence(
            x["expected_evidence_id"],
            x["evidence_type"],
            x["source_type"],
            x["required"],
            x["availability"],
            x.get("reason_code"),
            tuple(x.get("evidence_refs", ())),
            x.get("collection_run_id"),
            x.get("details", {}),
        )
        for x in doc.get("expected_evidence", ())
    )
    return EvidencePacketV030(
        doc["packet_id"],
        doc["schema_version"],
        doc["collector_version"],
        _dt(doc["created_at"]),
        SubjectEvent(
            subject["event_id"],
            subject["event_type"],
            subject["producer"],
            _dt(subject.get("started_at")),
            _dt(subject.get("ended_at")),
            subject.get("status"),
            tuple(SourceIdentifier(**x) for x in subject.get("source_identifiers", ())),
            tuple(CorrelationKey(**x) for x in subject.get("correlation_keys", ())),
            subject.get("attributes", {}),
        ),
        evidence,
        expected,
        PacketCompleteness(
            **{
                **doc["completeness"],
                "notes": tuple(doc["completeness"].get("notes", ())),
            }
        ),
        PacketProvenance(
            doc["provenance"]["collector_name"],
            doc["provenance"]["collector_version"],
            doc["provenance"]["assembler_name"],
            doc["provenance"]["assembler_version"],
            tuple(
                AdapterProvenance(**x) for x in doc["provenance"].get("adapters", ())
            ),
            doc["provenance"].get("redaction_policy_version"),
        ),
        PacketIntegrity(**doc["integrity"]),
    )
