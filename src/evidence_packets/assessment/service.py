from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, is_dataclass
from datetime import UTC, datetime
from statistics import median
from typing import Any

from .constants import (
    ASSESSMENT_SCHEMA_VERSION,
    FIELD_CLASSIFICATION_VERSION,
    FIELD_DEFINITIONS,
    FUTURE_SOURCE_REQUIREMENTS,
)
from .models import (
    ArtifactCaptureAssessment,
    CapabilityAssessment,
    CollectionOutcomeAssessment,
    CompletenessAssessment,
    CompletenessMetric,
    CorpusAssessment,
    CorpusSnapshot,
    CountMetric,
    FieldObservation,
    InventoryAssessment,
    NodeExecutionCountStats,
    PacketShapeAssessment,
    SectionFrequency,
    SourceRequirement,
    TimestampRange,
)


def assess_corpus(snapshot: CorpusSnapshot) -> CorpusAssessment:
    inventory = _inventory_assessment(snapshot)
    packet_shape = _packet_shape_assessment(snapshot)
    collection_outcomes = _collection_outcomes_assessment(snapshot)
    completeness = _completeness_assessment(snapshot)
    capabilities = _capability_assessments(snapshot, completeness, collection_outcomes)
    known_gaps = _known_gaps(snapshot, completeness)
    future_requirements = tuple(
        SourceRequirement(
            requirement_id=requirement_id,
            category=category,
            summary=summary,
            future_phase="0.3.0+",
        )
        for requirement_id, category, summary in FUTURE_SOURCE_REQUIREMENTS
    )
    return CorpusAssessment(
        assessment_schema_version=ASSESSMENT_SCHEMA_VERSION,
        generated_at=datetime.now(UTC),
        assessed_packet_versions=inventory.assessed_packet_versions,
        inventory=inventory,
        packet_shape=packet_shape,
        collection_outcomes=collection_outcomes,
        completeness=completeness,
        capabilities=capabilities,
        known_gaps=known_gaps,
        future_source_requirements=future_requirements,
        sample_packets=snapshot.sample_packets,
    )


def serialize_corpus_assessment(assessment: CorpusAssessment) -> dict[str, Any]:
    return _to_jsonable(assessment)


def _inventory_assessment(snapshot: CorpusSnapshot) -> InventoryAssessment:
    packets = snapshot.packets
    collection_runs = snapshot.collection_runs
    packet_started = [packet.started_at for packet in packets]
    collection_started = [run.collection_started_at for run in collection_runs]
    packet_versions = tuple(
        sorted({packet.packet_schema_version for packet in packets})
    )
    packet_types = tuple(sorted({packet.packet_type for packet in packets}))
    source_types = tuple(sorted({source.source_type for source in snapshot.sources}))
    node_execution_count = sum(
        len(packet.packet.get("node_executions") or []) for packet in packets
    )
    return InventoryAssessment(
        packet_count=len(packets),
        collection_run_count=len(collection_runs),
        artifact_count=len(snapshot.artifacts),
        node_execution_count=node_execution_count,
        evidence_source_count=len(snapshot.sources),
        packet_started_at_range=TimestampRange(
            earliest=min(packet_started) if packet_started else None,
            latest=max(packet_started) if packet_started else None,
        ),
        collection_started_at_range=TimestampRange(
            earliest=min(collection_started) if collection_started else None,
            latest=max(collection_started) if collection_started else None,
        ),
        assessed_packet_versions=packet_versions,
        packet_types=packet_types,
        source_types=source_types,
    )


def _packet_shape_assessment(snapshot: CorpusSnapshot) -> PacketShapeAssessment:
    packets = snapshot.packets
    top_level_counts: Counter[str] = Counter()
    node_counts: list[int] = []
    field_observations: list[FieldObservation] = []

    for packet in packets:
        document = packet.packet
        top_level_counts.update(document.keys())
        node_counts.append(len(document.get("node_executions") or []))

    for field in FIELD_DEFINITIONS:
        present_count = 0
        non_null_count = 0
        null_count = 0
        for packet in packets:
            present, value = _resolve_path(packet.packet, field.path)
            if present:
                present_count += 1
                if value is None:
                    null_count += 1
                else:
                    non_null_count += 1
        field_observations.append(
            FieldObservation(
                path=".".join(field.path),
                classification=field.classification,
                description=field.description,
                present_count=present_count,
                non_null_count=non_null_count,
                null_count=null_count,
                missing_count=len(packets) - present_count,
            )
        )

    top_level_sections = tuple(
        SectionFrequency(section=key, packet_count=top_level_counts[key])
        for key in sorted(top_level_counts)
    )
    packet_types = tuple(
        CountMetric(value=value, count=count)
        for value, count in sorted(
            Counter(packet.packet_type for packet in packets).items()
        )
    )
    source_types = tuple(
        CountMetric(value=value, count=count)
        for value, count in sorted(
            Counter(source.source_type for source in snapshot.sources).items()
        )
    )
    always_null_fields = tuple(
        observation.path
        for observation in field_observations
        if observation.present_count == len(packets) and observation.non_null_count == 0
    )
    intermittently_absent_fields = tuple(
        observation.path
        for observation in field_observations
        if (
            0 < observation.missing_count < len(packets)
            or 0 < observation.null_count < len(packets)
        )
    )
    dbt_specific_fields = tuple(
        observation.path
        for observation in field_observations
        if observation.classification == "dbt_specific"
    )
    source_neutral_fields = tuple(
        observation.path
        for observation in field_observations
        if observation.classification == "source_neutral"
    )
    return PacketShapeAssessment(
        top_level_sections=top_level_sections,
        packet_types=packet_types,
        source_types=source_types,
        node_execution_count=NodeExecutionCountStats(
            minimum=min(node_counts) if node_counts else 0,
            maximum=max(node_counts) if node_counts else 0,
            median=float(median(node_counts)) if node_counts else 0.0,
            average=(sum(node_counts) / len(node_counts)) if node_counts else 0.0,
        ),
        field_classification_version=FIELD_CLASSIFICATION_VERSION,
        field_observations=tuple(field_observations),
        always_null_fields=always_null_fields,
        intermittently_absent_fields=intermittently_absent_fields,
        dbt_specific_fields=dbt_specific_fields,
        source_neutral_fields=source_neutral_fields,
    )


def _collection_outcomes_assessment(
    snapshot: CorpusSnapshot,
) -> CollectionOutcomeAssessment:
    status_counts = Counter(run.status for run in snapshot.collection_runs)
    error_code_counts = Counter(
        run.error_code for run in snapshot.collection_runs if run.error_code
    )
    artifact_counters: dict[str, Counter[str]] = {}
    for artifact in snapshot.artifacts:
        artifact_counters.setdefault(artifact.logical_name, Counter())[
            artifact.capture_status
        ] += 1
    outcomes = tuple(
        ArtifactCaptureAssessment(
            logical_name=logical_name,
            captured_count=statuses.get("captured", 0),
            missing_count=statuses.get("missing", 0),
            invalid_count=statuses.get("invalid", 0),
            redacted_count=statuses.get("redacted", 0),
            total_count=sum(statuses.values()),
        )
        for logical_name, statuses in sorted(artifact_counters.items())
    )
    return CollectionOutcomeAssessment(
        status_counts=tuple(
            CountMetric(value=value, count=count)
            for value, count in sorted(status_counts.items())
        ),
        error_code_counts=tuple(
            CountMetric(value=value, count=count)
            for value, count in sorted(error_code_counts.items())
        ),
        replay_linked_run_count=sum(
            1
            for run in snapshot.collection_runs
            if run.replay_of_collection_run_id is not None
        ),
        true_content_conflict_count=sum(
            1
            for run in snapshot.collection_runs
            if run.existing_content_hash
            and run.incoming_content_hash
            and run.existing_content_hash != run.incoming_content_hash
        ),
        incomplete_or_running_run_count=sum(
            1 for run in snapshot.collection_runs if run.status == "running"
        ),
        artifact_capture_outcomes=outcomes,
    )


def _completeness_assessment(snapshot: CorpusSnapshot) -> CompletenessAssessment:
    packets = snapshot.packets
    runs = snapshot.collection_runs
    artifacts = snapshot.artifacts
    nodes = list(_iter_node_executions(snapshot))
    node_outcome_counts = Counter(node.get("status", "unknown") for node in nodes)

    def packet_metric(
        metric_id: str,
        available_count: int,
        *,
        total_count: int | None = None,
        summary: str,
    ) -> CompletenessMetric:
        return CompletenessMetric(
            metric_id=metric_id,
            available_count=available_count,
            total_count=len(packets) if total_count is None else total_count,
            summary=summary,
        )

    artifact_by_name = Counter(
        artifact.logical_name
        for artifact in artifacts
        if artifact.capture_status == "captured"
    )
    required_run_completeness = sum(
        1
        for run in runs
        if _run_has_captured_artifacts(
            snapshot, run.collection_run_id, {"manifest.json", "run_results.json"}
        )
    )
    optional_run_completeness = sum(
        1
        for run in runs
        if _run_has_captured_artifacts(
            snapshot, run.collection_run_id, {"catalog.json", "sources.json"}
        )
    )
    metrics = (
        packet_metric(
            "manifest_availability",
            sum(
                1
                for packet in packets
                if _resolve_path(packet.packet, ("artifacts", "manifest", "hash"))[1]
                is not None
            ),
            summary="Packets with a manifest hash descriptor.",
        ),
        packet_metric(
            "run_results_availability",
            sum(
                1
                for packet in packets
                if _resolve_path(packet.packet, ("artifacts", "run_results", "hash"))[1]
                is not None
            ),
            summary="Packets with a run-results hash descriptor.",
        ),
        CompletenessMetric(
            metric_id="catalog_availability",
            available_count=artifact_by_name.get("catalog.json", 0),
            total_count=len(runs),
            summary="Collection runs with captured catalog artifacts.",
        ),
        CompletenessMetric(
            metric_id="sources_availability",
            available_count=artifact_by_name.get("sources.json", 0),
            total_count=len(runs),
            summary="Collection runs with captured sources artifacts.",
        ),
        packet_metric(
            "repository_identity_availability",
            sum(
                1
                for packet in packets
                if _resolve_path(packet.packet, ("code_context", "repository"))[1]
                is not None
            ),
            summary="Packets with non-null repository identity.",
        ),
        packet_metric(
            "source_reconstructability",
            sum(
                1
                for packet in packets
                if _resolve_path(
                    packet.packet, ("code_context", "source_reconstructable")
                )[1]
                is True
            ),
            summary="Packets whose source state is marked reconstructable.",
        ),
        CompletenessMetric(
            metric_id="required_artifact_completeness",
            available_count=required_run_completeness,
            total_count=len(runs),
            summary="Collection runs with both required artifacts captured.",
        ),
        CompletenessMetric(
            metric_id="optional_artifact_completeness",
            available_count=optional_run_completeness,
            total_count=len(runs),
            summary="Collection runs with both optional artifacts captured.",
        ),
        CompletenessMetric(
            metric_id="failed_node_outcomes_present",
            available_count=sum(
                node_outcome_counts.get(status, 0)
                for status in ("error", "fail", "failed", "runtime error")
            ),
            total_count=len(nodes),
            summary="Observed failed node outcomes in the corpus.",
        ),
        CompletenessMetric(
            metric_id="warning_node_outcomes_present",
            available_count=sum(
                node_outcome_counts.get(status, 0) for status in ("warn", "warning")
            ),
            total_count=len(nodes),
            summary="Observed warning node outcomes in the corpus.",
        ),
        CompletenessMetric(
            metric_id="skipped_node_outcomes_present",
            available_count=sum(
                node_outcome_counts.get(status, 0) for status in ("skip", "skipped")
            ),
            total_count=len(nodes),
            summary="Observed skipped node outcomes in the corpus.",
        ),
        CompletenessMetric(
            metric_id="successful_node_outcomes_present",
            available_count=sum(
                node_outcome_counts.get(status, 0) for status in ("success", "pass")
            ),
            total_count=len(nodes),
            summary="Observed successful node outcomes in the corpus.",
        ),
    )
    return CompletenessAssessment(
        metrics=metrics,
        node_outcome_counts=tuple(
            CountMetric(value=value, count=count)
            for value, count in sorted(node_outcome_counts.items())
        ),
    )


def _capability_assessments(
    snapshot: CorpusSnapshot,
    completeness: CompletenessAssessment,
    outcomes: CollectionOutcomeAssessment,
) -> tuple[CapabilityAssessment, ...]:
    status_counts = {metric.value: metric.count for metric in outcomes.status_counts}
    error_counts = {metric.value: metric.count for metric in outcomes.error_code_counts}
    metrics = {metric.metric_id: metric for metric in completeness.metrics}
    packets = snapshot.packets
    nodes = list(_iter_node_executions(snapshot))
    return (
        CapabilityAssessment(
            capability_id="collection-success-or-failure",
            status="supported",
            summary="Collection lifecycle status is durably recorded for every collection run.",
            supporting_metrics={"status_counts": status_counts},
            evidence_gaps=(),
        ),
        CapabilityAssessment(
            capability_id="partial-collection-reason",
            status="supported"
            if status_counts.get("partial", 0)
            == error_counts.get("OPTIONAL_ARTIFACT_UNAVAILABLE", 0)
            else "partially_supported",
            summary="Partial collections are distinguished through collection-run status and reason code.",
            supporting_metrics={
                "partial_runs": status_counts.get("partial", 0),
                "optional_artifact_unavailable_runs": error_counts.get(
                    "OPTIONAL_ARTIFACT_UNAVAILABLE", 0
                ),
            },
            evidence_gaps=()
            if status_counts.get("partial", 0)
            == error_counts.get("OPTIONAL_ARTIFACT_UNAVAILABLE", 0)
            else ("Some partial runs lack the expected reason code.",),
        ),
        CapabilityAssessment(
            capability_id="failed-collection-reason",
            status="supported" if status_counts.get("failed", 0) > 0 else "unsupported",
            summary="Failed collections are distinguished through collection-run status and reason code.",
            supporting_metrics={
                "failed_runs": status_counts.get("failed", 0),
                "required_artifact_missing_runs": error_counts.get(
                    "REQUIRED_ARTIFACT_MISSING", 0
                ),
            },
            evidence_gaps=()
            if status_counts.get("failed", 0) > 0
            else ("No failed collection runs are represented.",),
        ),
        CapabilityAssessment(
            capability_id="replay-versus-content-conflict",
            status="supported",
            summary="Replay-linked runs are distinct from true invocation-content conflicts.",
            supporting_metrics={
                "replay_linked_runs": outcomes.replay_linked_run_count,
                "content_conflict_runs": outcomes.true_content_conflict_count,
            },
            evidence_gaps=(),
        ),
        CapabilityAssessment(
            capability_id="dbt-invocation-identity",
            status="supported"
            if all(packet.invocation_id and packet.project_name for packet in packets)
            else "partially_supported",
            summary="dbt invocation identity is retained through project name and invocation ID.",
            supporting_metrics={"packets": len(packets)},
            evidence_gaps=(),
        ),
        CapabilityAssessment(
            capability_id="failed-dbt-node-identity",
            status="partially_supported" if nodes else "unsupported",
            summary="Node identities and statuses are stored, but the current corpus has no failed node examples.",
            supporting_metrics={
                "failed_node_outcomes_present": metrics[
                    "failed_node_outcomes_present"
                ].available_count,
                "node_execution_count": len(nodes),
            },
            evidence_gaps=(
                "No failed dbt node outcomes are present in the assessed corpus.",
            ),
        ),
        CapabilityAssessment(
            capability_id="warning-or-skipped-node-identity",
            status="partially_supported" if nodes else "unsupported",
            summary="Node identities are stored, but the current corpus has no warning or skipped node examples.",
            supporting_metrics={
                "warning_node_outcomes_present": metrics[
                    "warning_node_outcomes_present"
                ].available_count,
                "skipped_node_outcomes_present": metrics[
                    "skipped_node_outcomes_present"
                ].available_count,
            },
            evidence_gaps=(
                "No warning node outcomes are present in the assessed corpus.",
                "No skipped node outcomes are present in the assessed corpus.",
            ),
        ),
        CapabilityAssessment(
            capability_id="repository-identity",
            status="unsupported",
            summary="Repository identity is not currently determinable from stored packet evidence.",
            supporting_metrics={
                "repository_identity_available_packets": metrics[
                    "repository_identity_availability"
                ].available_count,
                "packet_count": len(packets),
            },
            evidence_gaps=(
                "code_context.repository is null across the assessed corpus.",
            ),
        ),
        CapabilityAssessment(
            capability_id="source-state-reconstructability",
            status="unsupported",
            summary="Stored evidence does not currently mark any source state as reconstructable.",
            supporting_metrics={
                "reconstructable_packets": metrics[
                    "source_reconstructability"
                ].available_count,
                "packet_count": len(packets),
            },
            evidence_gaps=("No packet is marked source_reconstructable=true.",),
        ),
        CapabilityAssessment(
            capability_id="database-native-runtime-cause",
            status="unsupported",
            summary="The current corpus has no PostgreSQL-native runtime evidence for database-side cause analysis.",
            supporting_metrics={},
            evidence_gaps=(
                "No backend session, SQL, wait, or server-error evidence is collected.",
            ),
        ),
        CapabilityAssessment(
            capability_id="lock-or-wait-involvement",
            status="unsupported",
            summary="The current corpus cannot determine lock or wait involvement.",
            supporting_metrics={},
            evidence_gaps=("No lock, blocker, or wait-event evidence is collected.",),
        ),
        CapabilityAssessment(
            capability_id="database-object-before-after-state",
            status="unsupported",
            summary="The current corpus cannot determine before/after PostgreSQL object state.",
            supporting_metrics={},
            evidence_gaps=(
                "No relation catalog snapshot, size, or row-count evidence is collected.",
            ),
        ),
    )


def _known_gaps(
    snapshot: CorpusSnapshot, completeness: CompletenessAssessment
) -> tuple[str, ...]:
    metrics = {metric.metric_id: metric for metric in completeness.metrics}
    gaps: list[str] = []
    if metrics["repository_identity_availability"].available_count == 0:
        gaps.append("Repository identity is absent from all assessed packets.")
    if metrics["source_reconstructability"].available_count == 0:
        gaps.append("No assessed packet is source-reconstructable.")
    if (
        metrics["catalog_availability"].available_count
        < metrics["catalog_availability"].total_count
    ):
        gaps.append("catalog.json is not retained for all collection runs.")
    if (
        metrics["sources_availability"].available_count
        < metrics["sources_availability"].total_count
    ):
        gaps.append("sources.json is not retained for all collection runs.")
    if metrics["failed_node_outcomes_present"].available_count == 0:
        gaps.append(
            "No failed dbt node outcomes are represented in the current corpus."
        )
    if len({source.source_type for source in snapshot.sources}) == 1:
        gaps.append("Only one source type is represented in the assessed corpus.")
    return tuple(gaps)


def _resolve_path(document: dict[str, Any], path: tuple[str, ...]) -> tuple[bool, Any]:
    current: Any = document
    for part in path:
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def _run_has_captured_artifacts(
    snapshot: CorpusSnapshot,
    collection_run_id: str,
    logical_names: set[str],
) -> bool:
    seen = {
        artifact.logical_name
        for artifact in snapshot.artifacts
        if artifact.collection_run_id == collection_run_id
        and artifact.capture_status == "captured"
    }
    return logical_names.issubset(seen)


def _iter_node_executions(snapshot: CorpusSnapshot) -> Iterable[dict[str, Any]]:
    for packet in snapshot.packets:
        yield from packet.packet.get("node_executions") or []


def _to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: _to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, tuple):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, list):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _to_jsonable(item) for key, item in value.items()}
    return value
