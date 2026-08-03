from __future__ import annotations

from dataclasses import dataclass

from .models import FieldClassification

ASSESSMENT_SCHEMA_VERSION = "0.1.0"
FIELD_CLASSIFICATION_VERSION = "v0.2.0-corpus-assessment-v1"


@dataclass(frozen=True)
class PacketFieldDefinition:
    path: tuple[str, ...]
    classification: FieldClassification
    description: str


FIELD_DEFINITIONS: tuple[PacketFieldDefinition, ...] = (
    PacketFieldDefinition(
        ("identity", "packet_id"), "source_neutral", "Packet identifier."
    ),
    PacketFieldDefinition(
        ("identity", "packet_schema_version"),
        "source_neutral",
        "Evidence Packet schema version.",
    ),
    PacketFieldDefinition(
        ("scope", "project_name"), "dbt_specific", "dbt project identity."
    ),
    PacketFieldDefinition(
        ("scope", "selection_expression"),
        "dbt_specific",
        "dbt selector expression.",
    ),
    PacketFieldDefinition(
        ("scope", "resolved_node_ids"),
        "dbt_specific",
        "dbt node identifiers selected for the invocation.",
    ),
    PacketFieldDefinition(
        ("invocation", "invocation_id"),
        "dbt_specific",
        "dbt invocation identifier.",
    ),
    PacketFieldDefinition(
        ("invocation", "dbt_exit_code"), "dbt_specific", "dbt process exit code."
    ),
    PacketFieldDefinition(
        ("environment", "target_name"),
        "dbt_specific",
        "dbt target name.",
    ),
    PacketFieldDefinition(
        ("environment", "target_database"),
        "dbt_specific",
        "dbt target database identity.",
    ),
    PacketFieldDefinition(
        ("environment", "target_schema"),
        "dbt_specific",
        "dbt target schema identity.",
    ),
    PacketFieldDefinition(
        ("environment", "target_identity_provenance"),
        "dbt_specific",
        "dbt target provenance details.",
    ),
    PacketFieldDefinition(
        ("code_context", "repository"),
        "source_neutral",
        "Repository identity for the collected source.",
    ),
    PacketFieldDefinition(
        ("code_context", "repository_identity_source"),
        "source_neutral",
        "How repository identity was obtained.",
    ),
    PacketFieldDefinition(
        ("code_context", "git_commit_sha"),
        "source_neutral",
        "Source commit identity.",
    ),
    PacketFieldDefinition(
        ("code_context", "git_branch"), "source_neutral", "Source branch identity."
    ),
    PacketFieldDefinition(
        ("code_context", "git_dirty"), "source_neutral", "Dirty working tree state."
    ),
    PacketFieldDefinition(
        ("code_context", "dirty_diff_hash"),
        "source_neutral",
        "Hash of the uncommitted diff when source is dirty.",
    ),
    PacketFieldDefinition(
        ("code_context", "source_reconstructable"),
        "source_neutral",
        "Whether the source state can be reconstructed deterministically.",
    ),
    PacketFieldDefinition(
        ("artifacts", "manifest", "hash"),
        "dbt_specific",
        "dbt manifest artifact hash.",
    ),
    PacketFieldDefinition(
        ("artifacts", "run_results", "hash"),
        "dbt_specific",
        "dbt run-results artifact hash.",
    ),
    PacketFieldDefinition(
        ("artifacts", "catalog", "hash"),
        "dbt_specific",
        "dbt catalog artifact hash.",
    ),
    PacketFieldDefinition(
        ("artifacts", "sources", "hash"),
        "dbt_specific",
        "dbt sources artifact hash.",
    ),
    PacketFieldDefinition(
        ("provenance", "collector_name"),
        "source_neutral",
        "Collector identity.",
    ),
    PacketFieldDefinition(
        ("provenance", "redaction_policy_version"),
        "source_neutral",
        "Versioned redaction provenance.",
    ),
    PacketFieldDefinition(
        ("integrity", "packet_content_hash"),
        "source_neutral",
        "Deterministic packet content hash.",
    ),
)


FUTURE_SOURCE_REQUIREMENTS: tuple[tuple[str, str, str], ...] = (
    (
        "postgresql-session-identity",
        "postgresql_runtime",
        "Capture backend PID, application_name, role, database, and backend start time.",
    ),
    (
        "postgresql-lock-and-wait-state",
        "postgresql_runtime",
        "Capture locks, blockers, wait events, and wait classifications for correlated executions.",
    ),
    (
        "postgresql-sql-and-plan-evidence",
        "postgresql_runtime",
        "Capture SQL fingerprints, bounded SQL text, and EXPLAIN plans where policy permits.",
    ),
    (
        "postgresql-before-after-catalog-state",
        "postgresql_catalog",
        "Capture relation columns, indexes, constraints, sizes, and before/after catalog state.",
    ),
    (
        "postgresql-runtime-error-linkage",
        "postgresql_runtime",
        "Capture server-side error linkage and relation to execution failures.",
    ),
    (
        "postgresql-effective-settings",
        "postgresql_runtime",
        "Capture effective settings and search path used by the observed execution.",
    ),
)
