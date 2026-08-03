"""An explicit matrix classifying every meaningful version 0.2.0 semantic
category and a checker that fails loudly when a category silently
disappears during translation to version 0.3.0, instead of relying only on
JSON Schema validation (which cannot notice that a *value* was lost, only
that the *shape* is valid).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from ...adapters.dbt.mapping import legacy_packet_evidence_type
from ...assembly.context import AssemblyContext
from ...domain import EvidenceItem, EvidencePacketV030, ExpectedEvidence

CoverageClassification = Literal[
    "preserved_directly",
    "preserved_in_source_specific_evidence",
    "preserved_in_legacy_payload",
    "explicit_missing_evidence",
    "intentionally_unsupported",
]

CoverageCheck = Callable[[AssemblyContext, EvidencePacketV030], "bool | None"]
"""Returns True (verified), False (regression), or None (not applicable to
this particular scenario, e.g. a replay check on a non-replay fixture)."""


@dataclass(frozen=True)
class SemanticCategory:
    category: str
    classification: CoverageClassification
    v020_location: str
    v030_location: str
    check: CoverageCheck
    notes: str = ""


def _legacy_packet_dict(context: AssemblyContext) -> dict | None:
    return context.legacy_packet.packet if context.legacy_packet is not None else None


def _legacy_section(context: AssemblyContext, section: str) -> dict:
    packet = _legacy_packet_dict(context)
    if packet is None:
        return {}
    value = packet.get(section)
    return value if isinstance(value, dict) else {}


def _evidence(packet: EvidencePacketV030, evidence_type: str) -> EvidenceItem | None:
    return next(
        (item for item in packet.evidence if item.evidence_type == evidence_type), None
    )


def _expected(
    packet: EvidencePacketV030, evidence_type: str
) -> ExpectedEvidence | None:
    return next(
        (
            item
            for item in packet.expected_evidence
            if item.evidence_type == evidence_type
        ),
        None,
    )


def _legacy_evidence_type(context: AssemblyContext) -> str | None:
    if context.legacy_packet is None:
        return None
    return legacy_packet_evidence_type(context.legacy_packet.packet_schema_version)


def _source_identifier_value(packet: EvidencePacketV030, namespace: str) -> str | None:
    return next(
        (
            si.value
            for si in packet.subject.source_identifiers
            if si.namespace == namespace
        ),
        None,
    )


def _correlation_value(packet: EvidencePacketV030, namespace: str) -> str | None:
    return next(
        (
            key.value
            for key in packet.subject.correlation_keys
            if key.namespace == namespace
        ),
        None,
    )


def _artifact(context: AssemblyContext, logical_name: str):
    return next(
        (
            artifact
            for artifact in context.artifacts
            if artifact.logical_name == logical_name
        ),
        None,
    )


# --- individual checks -----------------------------------------------------


def _check_packet_identity(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    if context.legacy_packet is None:
        return None
    legacy_type = _legacy_evidence_type(context)
    legacy_item = _evidence(packet, legacy_type) if legacy_type else None
    if legacy_item is None or not isinstance(legacy_item.payload, dict):
        return False
    identity = legacy_item.payload.get("identity")
    return (
        bool(packet.packet_id)
        and isinstance(identity, dict)
        and (identity.get("packet_id") == context.legacy_packet.packet_id)
    )


def _check_invocation_identity(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    if context.legacy_packet is None:
        return None
    return _source_identifier_value(packet, "dbt.invocation_id") == str(
        context.legacy_packet.invocation_id
    )


def _check_project_identity(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    if context.legacy_packet is None:
        return None
    return _source_identifier_value(packet, "dbt.project_name") == str(
        context.legacy_packet.project_name
    )


def _check_target_database_and_schema(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    environment = _legacy_section(context, "environment")
    if not environment.get("target_database") and not environment.get("target_schema"):
        return None
    return packet.subject.attributes.get("dbt.target_database") == environment.get(
        "target_database"
    ) and packet.subject.attributes.get("dbt.target_schema") == environment.get(
        "target_schema"
    )


def _check_execution_timing(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    invocation = _legacy_section(context, "invocation")
    if not invocation.get("started_at"):
        return None
    return packet.subject.started_at is not None and packet.subject.ended_at is not None


def _check_execution_status(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    invocation = _legacy_section(context, "invocation")
    if not invocation.get("status"):
        return None
    return packet.subject.status == invocation.get("status")


def _check_exit_code(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    invocation = _legacy_section(context, "invocation")
    if context.legacy_packet is None:
        return None
    return packet.subject.attributes.get("dbt.exit_code") == invocation.get(
        "dbt_exit_code"
    )


def _check_selection_expression(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    scope = _legacy_section(context, "scope")
    if not scope.get("selection_expression"):
        return None
    return packet.subject.attributes.get("dbt.selection_expression") == scope.get(
        "selection_expression"
    )


def _check_artifact_hash(
    context: AssemblyContext,
    packet: EvidencePacketV030,
    *,
    logical_name: str,
    evidence_type: str,
) -> bool | None:
    artifact = _artifact(context, logical_name)
    if artifact is None:
        return None
    expected = _expected(packet, evidence_type)
    if expected is None:
        return False
    if artifact.capture_status == "captured":
        if expected.availability != "available" or not expected.evidence_refs:
            return False
        item = next(
            (
                evidence
                for evidence in packet.evidence
                if evidence.evidence_id == expected.evidence_refs[0]
            ),
            None,
        )
        return item is not None and (
            item.integrity is None
            or item.integrity.content_hash == artifact.content_hash
        )
    if artifact.error_code == "REQUIRED_ARTIFACT_MISSING":
        return expected.availability == "collection_failed"
    if artifact.error_code == "HISTORICAL_CONTENT_NOT_RETAINED":
        return expected.availability == "not_retained"
    if artifact.capture_status == "invalid":
        return expected.availability == "inaccessible"
    return expected.availability in {"unknown", "not_produced", "not_collected"}


def _check_manifest(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    return _check_artifact_hash(
        context, packet, logical_name="manifest.json", evidence_type="dbt.manifest"
    )


def _check_run_results(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    return _check_artifact_hash(
        context,
        packet,
        logical_name="run_results.json",
        evidence_type="dbt.run_results",
    )


def _check_optional_artifact_availability(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    results = [
        _check_artifact_hash(
            context,
            packet,
            logical_name=name,
            evidence_type=f"dbt.{name.removesuffix('.json')}",
        )
        for name in ("catalog.json", "sources.json")
    ]
    applicable = [result for result in results if result is not None]
    if not applicable:
        return None
    return all(applicable)


def _check_git_state(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    code_context = _legacy_section(context, "code_context")
    if context.legacy_packet is None:
        return None
    if code_context.get("git_commit_sha"):
        item = _evidence(packet, "git.working_tree_state")
        return item is not None and item.payload.get(
            "git_commit_sha"
        ) == code_context.get("git_commit_sha")
    expected = _expected(packet, "git.working_tree_state")
    return expected is not None and expected.availability == "not_produced"


def _node_payload(packet: EvidencePacketV030) -> list | None:
    item = _evidence(packet, "dbt.node_executions")
    if item is None or not isinstance(item.payload, list):
        return None
    return item.payload


def _check_node_field_equality(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    legacy_nodes = _legacy_packet_dict(context)
    if legacy_nodes is None:
        return None
    legacy_list = legacy_nodes.get("node_executions")
    if not isinstance(legacy_list, list):
        return None
    payload = _node_payload(packet)
    return payload == legacy_list


def _check_replay_association(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    run = context.collection_run
    if not run.replay_of_collection_run_id:
        return None
    correlation_ok = (
        _correlation_value(packet, "collection.replay_of_collection_run_id")
        == run.replay_of_collection_run_id
    )
    lifecycle = _evidence(packet, "collection.run")
    lifecycle_ok = (
        lifecycle is not None
        and lifecycle.payload.get("replay_of_collection_run_id")
        == run.replay_of_collection_run_id
    )
    return correlation_ok and lifecycle_ok


def _check_conflict_status(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    run = context.collection_run
    if run.status != "conflict":
        return None
    lifecycle = _evidence(packet, "collection.run")
    return (
        lifecycle is not None
        and lifecycle.payload.get("status") == "conflict"
        and lifecycle.payload.get("existing_content_hash") == run.existing_content_hash
        and lifecycle.payload.get("incoming_content_hash") == run.incoming_content_hash
    )


def _check_collection_status_distinct_from_execution_status(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    lifecycle = _evidence(packet, "collection.run")
    if lifecycle is None:
        return None
    # These two fields must be able to differ; the check verifies they are
    # tracked in independent locations rather than collapsed into one field.
    return lifecycle.payload.get("status") == context.collection_run.status


def _check_redaction_provenance(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    provenance = _legacy_section(context, "provenance")
    if not provenance.get("redacted_argument_keys"):
        return None
    invocation_item = _evidence(packet, "dbt.invocation")
    return invocation_item is not None and invocation_item.provenance.redacted is True


def _check_integrity_preserved_in_legacy_payload(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    if context.legacy_packet is None:
        return None
    legacy_type = _legacy_evidence_type(context)
    legacy_item = _evidence(packet, legacy_type) if legacy_type else None
    return (
        legacy_item is not None
        and legacy_item.integrity is not None
        and legacy_item.integrity.content_hash
        == context.legacy_packet.packet_content_hash
    )


def _check_historical_content_gap(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    historical = [
        artifact
        for artifact in context.artifacts
        if artifact.error_code == "HISTORICAL_CONTENT_NOT_RETAINED"
    ]
    if not historical:
        return None
    return all(
        (
            expected := _expected(
                packet, _ARTIFACT_EVIDENCE_TYPES.get(artifact.logical_name, "")
            )
        )
        is not None
        and expected.availability == "not_retained"
        and expected.reason_code == "HISTORICAL_CONTENT_NOT_RETAINED"
        for artifact in historical
    )


def _check_required_artifact_failure(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    failed = [
        artifact
        for artifact in context.artifacts
        if artifact.error_code == "REQUIRED_ARTIFACT_MISSING"
    ]
    if not failed:
        return None
    return all(
        (
            expected := _expected(
                packet, _ARTIFACT_EVIDENCE_TYPES.get(artifact.logical_name, "")
            )
        )
        is not None
        and expected.availability == "collection_failed"
        and expected.reason_code == "REQUIRED_ARTIFACT_MISSING"
        for artifact in failed
    )


def _check_invalid_artifact_content(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    invalid = [
        artifact
        for artifact in context.artifacts
        if artifact.capture_status == "invalid"
    ]
    if not invalid:
        return None
    return all(
        (
            expected := _expected(
                packet, _ARTIFACT_EVIDENCE_TYPES.get(artifact.logical_name, "")
            )
        )
        is not None
        and expected.availability == "inaccessible"
        for artifact in invalid
    )


def _check_legacy_payload_fallback(
    context: AssemblyContext, packet: EvidencePacketV030
) -> bool | None:
    if context.legacy_packet is None:
        return None
    legacy_type = _legacy_evidence_type(context)
    legacy_item = _evidence(packet, legacy_type) if legacy_type else None
    return (
        legacy_item is not None and legacy_item.payload == context.legacy_packet.packet
    )


_ARTIFACT_EVIDENCE_TYPES = {
    "manifest.json": "dbt.manifest",
    "run_results.json": "dbt.run_results",
    "catalog.json": "dbt.catalog",
    "sources.json": "dbt.sources",
}


SEMANTIC_COVERAGE_MATRIX: tuple[SemanticCategory, ...] = (
    SemanticCategory(
        "packet_identity",
        "preserved_in_legacy_payload",
        "identity.packet_id",
        "evidence[legacy.evidence_packet.v*].payload.identity.packet_id",
        _check_packet_identity,
        "packet_id itself is re-derived deterministically; the original id "
        "is retained unchanged in the legacy payload.",
    ),
    SemanticCategory(
        "dbt_invocation_identity",
        "preserved_in_source_specific_evidence",
        "invocation.invocation_id",
        "subject.source_identifiers[dbt.invocation_id]",
        _check_invocation_identity,
    ),
    SemanticCategory(
        "project_identity",
        "preserved_in_source_specific_evidence",
        "scope.project_name",
        "subject.source_identifiers[dbt.project_name]",
        _check_project_identity,
    ),
    SemanticCategory(
        "target_database_and_schema",
        "preserved_in_source_specific_evidence",
        "environment.target_database, environment.target_schema",
        "subject.attributes['dbt.target_database'/'dbt.target_schema']",
        _check_target_database_and_schema,
    ),
    SemanticCategory(
        "execution_timing",
        "preserved_directly",
        "invocation.started_at, invocation.completed_at",
        "subject.started_at, subject.ended_at",
        _check_execution_timing,
    ),
    SemanticCategory(
        "execution_status",
        "preserved_directly",
        "invocation.status",
        "subject.status",
        _check_execution_status,
    ),
    SemanticCategory(
        "dbt_exit_code",
        "preserved_in_source_specific_evidence",
        "invocation.dbt_exit_code",
        "subject.attributes['dbt.exit_code']",
        _check_exit_code,
    ),
    SemanticCategory(
        "selection_expression",
        "preserved_in_source_specific_evidence",
        "scope.selection_expression",
        "subject.attributes['dbt.selection_expression']",
        _check_selection_expression,
    ),
    SemanticCategory(
        "manifest_availability_and_hash",
        "preserved_in_source_specific_evidence",
        "artifacts.manifest",
        "expected_evidence[dbt.manifest], evidence[dbt.manifest].integrity",
        _check_manifest,
    ),
    SemanticCategory(
        "run_results_availability_and_hash",
        "preserved_in_source_specific_evidence",
        "artifacts.run_results",
        "expected_evidence[dbt.run_results], evidence[dbt.run_results].integrity",
        _check_run_results,
    ),
    SemanticCategory(
        "optional_artifact_availability",
        "explicit_missing_evidence",
        "artifacts.catalog, artifacts.sources",
        "expected_evidence[dbt.catalog/dbt.sources].availability",
        _check_optional_artifact_availability,
    ),
    SemanticCategory(
        "repository_or_git_state",
        "preserved_in_source_specific_evidence",
        "code_context.repository, code_context.git_commit_sha",
        "evidence[git.working_tree_state] or expected_evidence[git.working_tree_state]",
        _check_git_state,
    ),
    SemanticCategory(
        "node_execution_count",
        "preserved_in_source_specific_evidence",
        "node_executions (length)",
        "evidence[dbt.node_executions].payload (length)",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "node_ids",
        "preserved_in_source_specific_evidence",
        "node_executions[].unique_id",
        "evidence[dbt.node_executions].payload[].unique_id",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "node_status",
        "preserved_in_source_specific_evidence",
        "node_executions[].status",
        "evidence[dbt.node_executions].payload[].status",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "node_timing",
        "preserved_in_source_specific_evidence",
        "node_executions[].timing",
        "evidence[dbt.node_executions].payload[].timing",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "node_dependencies",
        "preserved_in_source_specific_evidence",
        "node_executions[].depends_on_nodes",
        "evidence[dbt.node_executions].payload[].depends_on_nodes",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "node_configuration",
        "preserved_in_source_specific_evidence",
        "node_executions[].config",
        "evidence[dbt.node_executions].payload[].config",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "adapter_response",
        "preserved_in_source_specific_evidence",
        "node_executions[].adapter_response",
        "evidence[dbt.node_executions].payload[].adapter_response",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "code_hashes",
        "preserved_in_source_specific_evidence",
        "node_executions[].compiled_code_hash",
        "evidence[dbt.node_executions].payload[].compiled_code_hash",
        _check_node_field_equality,
    ),
    SemanticCategory(
        "replay_association",
        "preserved_directly",
        "collection_run.replay_of_collection_run_id",
        "subject.correlation_keys[collection.replay_of_collection_run_id], "
        "evidence[collection.run].payload.replay_of_collection_run_id",
        _check_replay_association,
    ),
    SemanticCategory(
        "conflict_status",
        "preserved_directly",
        "collection_run.status='conflict', existing/incoming_content_hash",
        "evidence[collection.run].payload",
        _check_conflict_status,
    ),
    SemanticCategory(
        "collection_status_distinct_from_execution_status",
        "preserved_directly",
        "collection_run.status vs. packet.invocation.status",
        "evidence[collection.run].payload.status vs. subject.status",
        _check_collection_status_distinct_from_execution_status,
        "Verifies the two are tracked as independent fields, not collapsed into one.",
    ),
    SemanticCategory(
        "redaction_provenance",
        "preserved_directly",
        "provenance.redacted_argument_keys, provenance.redaction_policy_version",
        "evidence[dbt.invocation].provenance.redacted",
        _check_redaction_provenance,
    ),
    SemanticCategory(
        "integrity_information",
        "preserved_in_legacy_payload",
        "integrity.packet_content_hash",
        "evidence[legacy.evidence_packet.v*].integrity.content_hash",
        _check_integrity_preserved_in_legacy_payload,
        "The version 0.3.0 packet computes its own integrity hash over the "
        "normalized 0.3.0 document; it does not reuse the 0.2.0 hash.",
    ),
    SemanticCategory(
        "historical_content_gaps",
        "explicit_missing_evidence",
        "evidence_artifact.error_code=HISTORICAL_CONTENT_NOT_RETAINED",
        "expected_evidence[...].availability='not_retained'",
        _check_historical_content_gap,
    ),
    SemanticCategory(
        "required_artifact_capture_failures",
        "explicit_missing_evidence",
        "evidence_artifact.error_code=REQUIRED_ARTIFACT_MISSING",
        "expected_evidence[...].availability='collection_failed'",
        _check_required_artifact_failure,
    ),
    SemanticCategory(
        "invalid_artifact_content",
        "explicit_missing_evidence",
        "evidence_artifact.capture_status=invalid",
        "expected_evidence[...].availability='inaccessible'",
        _check_invalid_artifact_content,
    ),
    SemanticCategory(
        "full_legacy_packet_fallback",
        "preserved_in_legacy_payload",
        "the complete 0.1.0/0.2.0 packet document",
        "evidence[legacy.evidence_packet.v*].payload",
        _check_legacy_payload_fallback,
        "Guarantees no field this adapter does not individually promote is "
        "ever silently dropped.",
    ),
)


def evaluate_semantic_coverage(
    context: AssemblyContext, packet: EvidencePacketV030
) -> dict[str, bool | None]:
    """Run every applicable check in the matrix, returning
    ``{category: True|False|None}`` (``None`` means not applicable to this
    scenario)."""
    return {
        entry.category: entry.check(context, packet)
        for entry in SEMANTIC_COVERAGE_MATRIX
    }


def assert_no_silent_semantic_loss(
    context: AssemblyContext, packet: EvidencePacketV030
) -> None:
    results = evaluate_semantic_coverage(context, packet)
    failures = sorted(category for category, ok in results.items() if ok is False)
    if failures:
        raise AssertionError(
            "Semantic coverage regression: the following version 0.2.0 "
            f"semantics were not preserved as classified: {failures}"
        )
