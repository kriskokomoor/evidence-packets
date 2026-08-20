from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from ..assembly.context import AssemblyContext
from ..domain import (
    CorrelationKey,
    EvidenceIntegrity,
    EvidenceItem,
    EvidenceProvenance,
    EvidenceStorage,
    ExpectedEvidence,
    SourceIdentifier,
    SubjectEvent,
)
from ..util import deterministic_uuid


@dataclass(frozen=True)
class StructuredArtifactAdapter:
    """Minimal adapter for bounded Airflow/PostgreSQL JSON observations.

    Collectors decide what to capture; this adapter only translates checked, namespaced
    substrate artifacts. It never scans a database or indiscriminately captures logs.
    """

    source_type: str
    adapter_version: str = "0.1.0"
    required_types: ClassVar[tuple[str, ...]] = ()

    def supports(self, context: AssemblyContext) -> bool:
        return context.source.source_type == self.source_type

    def build_subject(self, context: AssemblyContext) -> SubjectEvent:
        run = context.collection_run
        return SubjectEvent(
            event_id=run.external_execution_id or run.collection_run_id,
            event_type="pipeline.execution",
            producer=self.source_type,
            started_at=run.collection_started_at,
            ended_at=run.collection_completed_at,
            status=run.status,
            source_identifiers=(
                SourceIdentifier(
                    f"{self.source_type}.source_key", context.source.source_key
                ),
            ),
            correlation_keys=(),
            attributes={"collection_status": run.status},
        )

    def build_evidence(self, context: AssemblyContext) -> tuple[EvidenceItem, ...]:
        result = []
        for artifact in context.artifacts:
            if artifact.capture_status != "captured" or artifact.content_json is None:
                continue
            evidence_type = artifact.source_artifact_type
            if not evidence_type.startswith(f"{self.source_type}."):
                evidence_type = f"{self.source_type}.{evidence_type}"
            result.append(
                EvidenceItem(
                    deterministic_uuid(
                        "evidence-packets:structured", artifact.artifact_id
                    ),
                    evidence_type,
                    self.source_type,
                    artifact.collected_at,
                    artifact.event_time,
                    context.collection_run.collection_run_id,
                    artifact.media_type,
                    artifact.content_json,
                    EvidenceStorage(
                        "embedded",
                        artifact.media_type,
                        artifact.byte_size,
                        artifact.content_hash,
                    ),
                    EvidenceProvenance(
                        context.collection_run.collector_name,
                        context.collection_run.collector_version,
                        "bounded-structured-artifact",
                        context.collection_run.collection_run_id,
                        context.collection_run.redaction_policy_version,
                        bool(artifact.error_message_redacted),
                    ),
                    EvidenceIntegrity("collector-content-hash", artifact.content_hash)
                    if artifact.content_hash
                    else None,
                )
            )
        return tuple(result)

    def build_expected_evidence(
        self, context: AssemblyContext
    ) -> tuple[ExpectedEvidence, ...]:
        by_type = {x.evidence_type: x for x in self.build_evidence(context)}
        return tuple(
            ExpectedEvidence(
                deterministic_uuid(
                    "evidence-packets:structured:expected",
                    context.collection_run.collection_run_id,
                    kind,
                ),
                kind,
                self.source_type,
                True,
                "available" if kind in by_type else "collection_failed",
                None if kind in by_type else "REQUIRED_OBSERVATION_MISSING",
                (by_type[kind].evidence_id,) if kind in by_type else (),
                context.collection_run.collection_run_id,
                {"bounded_capture": True},
            )
            for kind in self.required_types
        )

    def build_correlation_keys(
        self, context: AssemblyContext
    ) -> tuple[CorrelationKey, ...]:
        external = context.collection_run.external_execution_id
        return (
            (
                CorrelationKey(
                    f"{self.source_type}.execution_id", external, "exact", 1.0
                ),
            )
            if external
            else ()
        )


@dataclass(frozen=True)
class AirflowSourceAdapter(StructuredArtifactAdapter):
    source_type: str = "airflow"
    required_types: ClassVar[tuple[str, ...]] = ("airflow.task_instance",)


@dataclass(frozen=True)
class PostgreSQLSourceAdapter(StructuredArtifactAdapter):
    source_type: str = "postgres"
    required_types: ClassVar[tuple[str, ...]] = (
        "postgres.connection",
        "postgres.schema",
    )
