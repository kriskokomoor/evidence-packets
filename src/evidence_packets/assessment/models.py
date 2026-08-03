from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

CapabilityStatus = Literal["supported", "partially_supported", "unsupported"]
FieldClassification = Literal["dbt_specific", "source_neutral"]


@dataclass(frozen=True)
class StoredSource:
    source_id: str
    source_type: str
    source_key: str
    display_name: str | None
    configuration_fingerprint: str
    created_at: datetime


@dataclass(frozen=True)
class StoredCollectionRun:
    collection_run_id: str
    source_id: str
    external_execution_id: str | None
    collector_name: str
    collector_version: str
    redaction_policy_version: str
    status: str
    collection_started_at: datetime
    collection_completed_at: datetime | None
    error_code: str | None
    error_message_redacted: str | None
    evidence_packet_id: str | None
    replay_of_collection_run_id: str | None
    existing_content_hash: str | None
    incoming_content_hash: str | None
    created_at: datetime


@dataclass(frozen=True)
class StoredArtifact:
    artifact_id: str
    collection_run_id: str
    logical_name: str
    source_artifact_type: str
    artifact_schema_version: str | None
    media_type: str
    content_hash: str | None
    byte_size: int | None
    content_json: dict[str, Any] | None
    capture_status: str
    event_time: datetime | None
    collected_at: datetime
    error_code: str | None
    error_message_redacted: str | None


@dataclass(frozen=True)
class StoredPacket:
    packet_id: str
    packet_schema_version: str
    packet_type: str
    invocation_id: str
    project_name: str
    invocation_status: str
    started_at: datetime
    completed_at: datetime
    elapsed_seconds: float
    packet_content_hash: str
    packet: dict[str, Any]
    collected_at: datetime


@dataclass(frozen=True)
class PacketSample:
    packet_id: str
    packet_schema_version: str
    packet_type: str
    project_name: str
    invocation_status: str
    started_at: datetime
    collected_at: datetime
    node_execution_count: int


@dataclass(frozen=True)
class CorpusSnapshot:
    sources: tuple[StoredSource, ...]
    collection_runs: tuple[StoredCollectionRun, ...]
    artifacts: tuple[StoredArtifact, ...]
    packets: tuple[StoredPacket, ...]
    sample_packets: tuple[PacketSample, ...] = ()


@dataclass(frozen=True)
class CountMetric:
    value: str
    count: int


@dataclass(frozen=True)
class TimestampRange:
    earliest: datetime | None
    latest: datetime | None


@dataclass(frozen=True)
class InventoryAssessment:
    packet_count: int
    collection_run_count: int
    artifact_count: int
    node_execution_count: int
    evidence_source_count: int
    packet_started_at_range: TimestampRange
    collection_started_at_range: TimestampRange
    assessed_packet_versions: tuple[str, ...]
    packet_types: tuple[str, ...]
    source_types: tuple[str, ...]


@dataclass(frozen=True)
class SectionFrequency:
    section: str
    packet_count: int


@dataclass(frozen=True)
class NodeExecutionCountStats:
    minimum: int
    maximum: int
    median: float
    average: float


@dataclass(frozen=True)
class FieldObservation:
    path: str
    classification: FieldClassification
    description: str
    present_count: int
    non_null_count: int
    null_count: int
    missing_count: int


@dataclass(frozen=True)
class PacketShapeAssessment:
    top_level_sections: tuple[SectionFrequency, ...]
    packet_types: tuple[CountMetric, ...]
    source_types: tuple[CountMetric, ...]
    node_execution_count: NodeExecutionCountStats
    field_classification_version: str
    field_observations: tuple[FieldObservation, ...]
    always_null_fields: tuple[str, ...]
    intermittently_absent_fields: tuple[str, ...]
    dbt_specific_fields: tuple[str, ...]
    source_neutral_fields: tuple[str, ...]


@dataclass(frozen=True)
class ArtifactCaptureAssessment:
    logical_name: str
    captured_count: int
    missing_count: int
    invalid_count: int
    redacted_count: int
    total_count: int


@dataclass(frozen=True)
class CollectionOutcomeAssessment:
    status_counts: tuple[CountMetric, ...]
    error_code_counts: tuple[CountMetric, ...]
    replay_linked_run_count: int
    true_content_conflict_count: int
    incomplete_or_running_run_count: int
    artifact_capture_outcomes: tuple[ArtifactCaptureAssessment, ...]


@dataclass(frozen=True)
class CompletenessMetric:
    metric_id: str
    available_count: int
    total_count: int
    summary: str


@dataclass(frozen=True)
class CompletenessAssessment:
    metrics: tuple[CompletenessMetric, ...]
    node_outcome_counts: tuple[CountMetric, ...]


@dataclass(frozen=True)
class CapabilityAssessment:
    capability_id: str
    status: CapabilityStatus
    summary: str
    supporting_metrics: dict[str, object]
    evidence_gaps: tuple[str, ...]


@dataclass(frozen=True)
class SourceRequirement:
    requirement_id: str
    category: str
    summary: str
    future_phase: str


@dataclass(frozen=True)
class CorpusAssessment:
    assessment_schema_version: str
    generated_at: datetime
    assessed_packet_versions: tuple[str, ...]
    inventory: InventoryAssessment
    packet_shape: PacketShapeAssessment
    collection_outcomes: CollectionOutcomeAssessment
    completeness: CompletenessAssessment
    capabilities: tuple[CapabilityAssessment, ...]
    known_gaps: tuple[str, ...]
    future_source_requirements: tuple[SourceRequirement, ...]
    sample_packets: tuple[PacketSample, ...] = ()
