from __future__ import annotations

from datetime import datetime
from typing import Any

from ...assembly.context import AssemblyContext
from ...assessment.models import StoredArtifact
from ...domain import (
    CorrelationKey,
    EvidenceAvailability,
    EvidenceIntegrity,
    EvidenceItem,
    EvidenceProvenance,
    EvidenceStorage,
    ExpectedEvidence,
    JsonValue,
    SourceIdentifier,
    SubjectEvent,
)
from ...util import canonical_json, deterministic_uuid, sha256_bytes

SOURCE_TYPE = "dbt"

REQUIRED_ARTIFACTS = frozenset({"manifest.json", "run_results.json"})
OPTIONAL_ARTIFACTS = frozenset({"catalog.json", "sources.json"})

_ARTIFACT_EVIDENCE_TYPES = {
    "manifest.json": "dbt.manifest",
    "run_results.json": "dbt.run_results",
    "catalog.json": "dbt.catalog",
    "sources.json": "dbt.sources",
}


def _evidence_id(collection_run_id: str, discriminator: str) -> str:
    return deterministic_uuid(
        "evidence-packets:v0.3.0:dbt", collection_run_id, discriminator
    )


def legacy_packet_evidence_type(packet_schema_version: str) -> str:
    """The namespaced evidence_type for a wrapped legacy packet, e.g.
    ``legacy.evidence_packet.v0_2_0`` for schema version ``0.2.0``.

    Dots in the version are replaced with underscores because the packet
    schema version itself contains dots, and evidence_type values are
    required to be dot-namespaced segments (see the evidence-packet-v0.3.0
    schema's ``namespaced_type`` pattern).
    """
    return f"legacy.evidence_packet.v{packet_schema_version.replace('.', '_')}"


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _legacy_artifact_descriptor(
    context: AssemblyContext, logical_name: str
) -> dict[str, Any]:
    if context.legacy_packet is None:
        return {}
    artifacts = context.legacy_packet.packet.get("artifacts")
    if not isinstance(artifacts, dict):
        return {}
    descriptor = artifacts.get(logical_name.removesuffix(".json"))
    return descriptor if isinstance(descriptor, dict) else {}


def _artifact_availability(
    artifact: StoredArtifact, *, required: bool
) -> tuple[EvidenceAvailability, str | None]:
    """Map a captured ``evidence_artifact`` row's outcome onto the
    source-neutral availability vocabulary, distinguishing the materially
    different version 0.2.0 conditions rather than collapsing them:
    ``HISTORICAL_CONTENT_NOT_RETAINED`` (backfill gap) is not
    ``REQUIRED_ARTIFACT_MISSING`` (this collection attempt failed), and
    ``INVALID_JSON`` (bytes captured, content unparseable) is not either.
    """
    if artifact.capture_status == "captured":
        return "available", None
    if artifact.error_code == "HISTORICAL_CONTENT_NOT_RETAINED":
        return "not_retained", artifact.error_code
    if artifact.error_code == "REQUIRED_ARTIFACT_MISSING":
        return "collection_failed", artifact.error_code
    if artifact.capture_status == "invalid":
        return "inaccessible", artifact.error_code or "INVALID_JSON"
    if artifact.capture_status == "missing":
        if required:
            # A required artifact missing without the historical/required
            # reason codes still means the collection attempt could not
            # produce a packet.
            return "collection_failed", artifact.error_code
        # Optional dbt artifacts (catalog.json, sources.json) are only
        # produced by specific dbt subcommands (e.g. `dbt docs generate`,
        # `dbt source freshness`). A bare "missing" capture status cannot
        # prove whether dbt never produced the file or the collector failed
        # to retrieve one that existed, so this deliberately reports
        # "unknown" instead of guessing "not_produced".
        return "unknown", artifact.error_code
    return "unknown", artifact.error_code


def build_artifact_evidence(
    context: AssemblyContext, artifact: StoredArtifact
) -> tuple[EvidenceItem | None, ExpectedEvidence]:
    evidence_type = _ARTIFACT_EVIDENCE_TYPES.get(
        artifact.logical_name, f"dbt.artifact.{artifact.logical_name}"
    )
    required = artifact.logical_name in REQUIRED_ARTIFACTS
    availability, reason_code = _artifact_availability(artifact, required=required)
    expected_id = _evidence_id(
        context.collection_run.collection_run_id, f"expected:{artifact.logical_name}"
    )
    collection_run_id = context.collection_run.collection_run_id

    if availability != "available":
        details: dict[str, JsonValue] = {}
        if artifact.byte_size is not None:
            details["byte_size"] = artifact.byte_size
        if artifact.error_message_redacted:
            details["error_message"] = artifact.error_message_redacted
        return None, ExpectedEvidence(
            expected_evidence_id=expected_id,
            evidence_type=evidence_type,
            source_type=SOURCE_TYPE,
            required=required,
            availability=availability,
            reason_code=reason_code,
            evidence_refs=(),
            collection_run_id=collection_run_id,
            details=details,
        )

    descriptor = _legacy_artifact_descriptor(context, artifact.logical_name)
    evidence_id = _evidence_id(collection_run_id, f"artifact:{artifact.logical_name}")
    if context.include_legacy_payload and artifact.content_json is not None:
        storage = EvidenceStorage(
            mode="embedded",
            media_type=artifact.media_type,
            byte_size=artifact.byte_size,
            content_hash=artifact.content_hash,
        )
        payload: JsonValue | None = artifact.content_json
    else:
        storage = EvidenceStorage(
            mode="referenced",
            media_type=artifact.media_type,
            byte_size=artifact.byte_size,
            content_hash=artifact.content_hash,
            reference_uri=f"evidence-artifact:{artifact.artifact_id}",
            retention_notes=(
                "Original content is retained in evidence_artifact.content_json "
                "and was not embedded in this packet."
            ),
        )
        payload = None
    item = EvidenceItem(
        evidence_id=evidence_id,
        evidence_type=evidence_type,
        source_type=SOURCE_TYPE,
        captured_at=artifact.collected_at,
        observed_at=artifact.event_time,
        collection_run_id=collection_run_id,
        content_type=artifact.media_type,
        payload=payload,
        storage=storage,
        provenance=EvidenceProvenance(
            collector_name=context.collection_run.collector_name,
            collector_version=context.collection_run.collector_version,
            collection_method="post-invocation-artifact-parse",
            collection_run_id=collection_run_id,
            redaction_policy_version=context.collection_run.redaction_policy_version,
            redacted=bool(descriptor.get("redaction_applied", False)),
        ),
        integrity=(
            EvidenceIntegrity(
                canonicalization_method="sorted-json-v2",
                content_hash=artifact.content_hash,
            )
            if artifact.content_hash
            else None
        ),
    )
    expected = ExpectedEvidence(
        expected_evidence_id=expected_id,
        evidence_type=evidence_type,
        source_type=SOURCE_TYPE,
        required=required,
        availability="available",
        reason_code=None,
        evidence_refs=(evidence_id,),
        collection_run_id=collection_run_id,
        details={},
    )
    return item, expected


def build_invocation_evidence(context: AssemblyContext) -> EvidenceItem | None:
    if context.legacy_packet is None:
        return None
    invocation = context.legacy_packet.packet.get("invocation")
    if not isinstance(invocation, dict):
        return None
    collection_run_id = context.collection_run.collection_run_id
    return EvidenceItem(
        evidence_id=_evidence_id(collection_run_id, "dbt.invocation"),
        evidence_type="dbt.invocation",
        source_type=SOURCE_TYPE,
        captured_at=context.legacy_packet.collected_at,
        observed_at=_parse_dt(invocation.get("started_at")),
        collection_run_id=collection_run_id,
        content_type="application/json",
        payload=invocation,
        storage=EvidenceStorage(mode="embedded", media_type="application/json"),
        provenance=EvidenceProvenance(
            collector_name=context.collection_run.collector_name,
            collector_version=context.collection_run.collector_version,
            collection_method="post-invocation-artifact-parse",
            collection_run_id=collection_run_id,
            redaction_policy_version=context.collection_run.redaction_policy_version,
            redacted=True,
        ),
        integrity=None,
    )


def build_node_executions_evidence(context: AssemblyContext) -> EvidenceItem | None:
    if context.legacy_packet is None:
        return None
    node_executions = context.legacy_packet.packet.get("node_executions")
    if not isinstance(node_executions, list):
        return None
    collection_run_id = context.collection_run.collection_run_id
    content_hash = sha256_bytes(canonical_json(node_executions))
    return EvidenceItem(
        evidence_id=_evidence_id(collection_run_id, "dbt.node_executions"),
        evidence_type="dbt.node_executions",
        source_type=SOURCE_TYPE,
        captured_at=context.legacy_packet.collected_at,
        observed_at=None,
        collection_run_id=collection_run_id,
        content_type="application/json",
        payload=node_executions,
        storage=EvidenceStorage(mode="embedded", media_type="application/json"),
        provenance=EvidenceProvenance(
            collector_name=context.collection_run.collector_name,
            collector_version=context.collection_run.collector_version,
            collection_method="post-invocation-artifact-parse",
            collection_run_id=collection_run_id,
            redaction_policy_version=context.collection_run.redaction_policy_version,
            redacted=True,
        ),
        integrity=EvidenceIntegrity(
            canonicalization_method="sorted-json-v2", content_hash=content_hash
        ),
    )


def build_git_evidence_and_expected(
    context: AssemblyContext,
) -> tuple[EvidenceItem | None, ExpectedEvidence | None]:
    if context.legacy_packet is None:
        return None, None
    code_context = context.legacy_packet.packet.get("code_context")
    if not isinstance(code_context, dict):
        return None, None
    collection_run_id = context.collection_run.collection_run_id
    expected_id = _evidence_id(collection_run_id, "expected:git.working_tree_state")
    commit_sha = code_context.get("git_commit_sha")
    if not commit_sha:
        return None, ExpectedEvidence(
            expected_evidence_id=expected_id,
            evidence_type="git.working_tree_state",
            source_type="git",
            required=False,
            availability="not_produced",
            reason_code="NO_GIT_REPOSITORY",
            evidence_refs=(),
            collection_run_id=collection_run_id,
            details={
                key: value for key, value in code_context.items() if value is not None
            },
        )
    evidence_id = _evidence_id(collection_run_id, "git.working_tree_state")
    item = EvidenceItem(
        evidence_id=evidence_id,
        evidence_type="git.working_tree_state",
        source_type="git",
        captured_at=context.legacy_packet.collected_at,
        observed_at=None,
        collection_run_id=collection_run_id,
        content_type="application/json",
        payload=code_context,
        storage=EvidenceStorage(mode="embedded", media_type="application/json"),
        provenance=EvidenceProvenance(
            collector_name=context.collection_run.collector_name,
            collector_version=context.collection_run.collector_version,
            collection_method="post-invocation-artifact-parse",
            collection_run_id=collection_run_id,
            redaction_policy_version=context.collection_run.redaction_policy_version,
            redacted=False,
        ),
        integrity=None,
    )
    details: dict[str, JsonValue] = {}
    if code_context.get("source_reconstructable") is False:
        details["source_reconstructable"] = False
    if code_context.get("provenance_limitation"):
        details["provenance_limitation"] = code_context["provenance_limitation"]
    expected = ExpectedEvidence(
        expected_evidence_id=expected_id,
        evidence_type="git.working_tree_state",
        source_type="git",
        required=False,
        availability="available",
        reason_code=None,
        evidence_refs=(evidence_id,),
        collection_run_id=collection_run_id,
        details=details,
    )
    return item, expected


def build_legacy_packet_evidence(context: AssemblyContext) -> EvidenceItem | None:
    """Wrap the complete, unmodified version 0.2.0 (or 0.1.0) packet document
    as one evidence item so no legacy field — including ones this adapter
    does not individually promote — is ever silently dropped."""
    if context.legacy_packet is None:
        return None
    legacy = context.legacy_packet
    version = legacy_packet_evidence_type(legacy.packet_schema_version)
    collection_run_id = context.collection_run.collection_run_id
    legacy_provenance = legacy.packet.get("provenance")
    legacy_collector_version = (
        legacy_provenance.get(
            "collector_version", context.collection_run.collector_version
        )
        if isinstance(legacy_provenance, dict)
        else context.collection_run.collector_version
    )
    legacy_integrity = legacy.packet.get("integrity")
    legacy_canonicalization_method = (
        legacy_integrity.get("canonicalization_method", "sorted-json-v2")
        if isinstance(legacy_integrity, dict)
        else "sorted-json-v2"
    )
    return EvidenceItem(
        evidence_id=_evidence_id(collection_run_id, version),
        evidence_type=version,
        source_type=SOURCE_TYPE,
        captured_at=legacy.collected_at,
        observed_at=legacy.started_at,
        collection_run_id=collection_run_id,
        content_type="application/json",
        payload=legacy.packet,
        storage=EvidenceStorage(mode="embedded", media_type="application/json"),
        provenance=EvidenceProvenance(
            collector_name=context.collection_run.collector_name,
            collector_version=legacy_collector_version,
            collection_method="legacy-packet-preservation",
            collection_run_id=collection_run_id,
            redaction_policy_version=context.collection_run.redaction_policy_version,
            redacted=True,
        ),
        integrity=EvidenceIntegrity(
            canonicalization_method=legacy_canonicalization_method,
            content_hash=legacy.packet_content_hash,
        ),
    )


def _invocation_status(context: AssemblyContext) -> str | None:
    if context.legacy_packet is None:
        return None
    invocation = context.legacy_packet.packet.get("invocation")
    if not isinstance(invocation, dict):
        return None
    status = invocation.get("status")
    return str(status) if status else None


def build_subject(context: AssemblyContext) -> SubjectEvent:
    run = context.collection_run
    source = context.source
    legacy = context.legacy_packet

    source_identifiers = [SourceIdentifier("dbt.source_key", source.source_key)]
    attributes: dict[str, JsonValue] = {
        "dbt.collector_name": run.collector_name,
        "dbt.collector_version": run.collector_version,
    }
    started_at = run.collection_started_at
    ended_at = run.collection_completed_at
    event_id = run.external_execution_id or run.collection_run_id

    if legacy is not None:
        packet = legacy.packet
        invocation = (
            packet.get("invocation")
            if isinstance(packet.get("invocation"), dict)
            else {}
        )
        scope = packet.get("scope") if isinstance(packet.get("scope"), dict) else {}
        environment = (
            packet.get("environment")
            if isinstance(packet.get("environment"), dict)
            else {}
        )
        invocation_id = invocation.get("invocation_id") or legacy.invocation_id
        project_name = scope.get("project_name") or legacy.project_name
        source_identifiers.append(
            SourceIdentifier("dbt.invocation_id", str(invocation_id))
        )
        source_identifiers.append(
            SourceIdentifier("dbt.project_name", str(project_name))
        )
        target_database = environment.get("target_database")
        if target_database:
            source_identifiers.append(
                SourceIdentifier("dbt.target_database", str(target_database))
            )
        commit_sha = None
        code_context = packet.get("code_context")
        if isinstance(code_context, dict) and code_context.get("git_commit_sha"):
            commit_sha = str(code_context["git_commit_sha"])
            source_identifiers.append(SourceIdentifier("git.commit_sha", commit_sha))

        started_at = _parse_dt(invocation.get("started_at")) or started_at
        ended_at = _parse_dt(invocation.get("completed_at")) or ended_at
        attributes.update(
            {
                "dbt.invocation_id": invocation.get("invocation_id"),
                "dbt.project_name": scope.get("project_name"),
                "dbt.selection_expression": scope.get("selection_expression"),
                "dbt.command": invocation.get("command"),
                "dbt.exit_code": invocation.get("dbt_exit_code"),
                "dbt.target_name": environment.get("target_name"),
                "dbt.target_database": environment.get("target_database"),
                "dbt.target_schema": environment.get("target_schema"),
                "dbt.adapter_type": environment.get("adapter_type"),
                "dbt.dbt_version": environment.get("dbt_version"),
                "dbt.node_count": len(packet.get("node_executions") or []),
            }
        )

    return SubjectEvent(
        event_id=str(event_id),
        event_type="pipeline.execution",
        producer="dbt",
        started_at=started_at,
        ended_at=ended_at,
        status=_invocation_status(context),
        source_identifiers=tuple(source_identifiers),
        correlation_keys=(),
        attributes=attributes,
    )


def build_correlation_keys(context: AssemblyContext) -> tuple[CorrelationKey, ...]:
    keys: list[CorrelationKey] = []
    if context.legacy_packet is not None:
        packet = context.legacy_packet.packet
        invocation = packet.get("invocation")
        if isinstance(invocation, dict) and invocation.get("invocation_id"):
            keys.append(
                CorrelationKey(
                    namespace="dbt.invocation_id",
                    value=str(invocation["invocation_id"]),
                    method="exact",
                    confidence=1.0,
                )
            )
        code_context = packet.get("code_context")
        if isinstance(code_context, dict) and code_context.get("git_commit_sha"):
            keys.append(
                CorrelationKey(
                    namespace="git.commit_sha",
                    value=str(code_context["git_commit_sha"]),
                    method="exact",
                    confidence=1.0,
                )
            )
    return tuple(keys)


def build_evidence(context: AssemblyContext) -> tuple[EvidenceItem, ...]:
    items: list[EvidenceItem] = []
    for artifact in context.artifacts:
        item, _expected = build_artifact_evidence(context, artifact)
        if item is not None:
            items.append(item)
    invocation_item = build_invocation_evidence(context)
    if invocation_item is not None:
        items.append(invocation_item)
    node_item = build_node_executions_evidence(context)
    if node_item is not None:
        items.append(node_item)
    git_item, _git_expected = build_git_evidence_and_expected(context)
    if git_item is not None:
        items.append(git_item)
    legacy_item = build_legacy_packet_evidence(context)
    if legacy_item is not None:
        items.append(legacy_item)
    return tuple(items)


def build_expected_evidence(context: AssemblyContext) -> tuple[ExpectedEvidence, ...]:
    expectations: list[ExpectedEvidence] = []
    for artifact in context.artifacts:
        _item, expected = build_artifact_evidence(context, artifact)
        expectations.append(expected)
    _git_item, git_expected = build_git_evidence_and_expected(context)
    if git_expected is not None:
        expectations.append(git_expected)
    return tuple(expectations)
