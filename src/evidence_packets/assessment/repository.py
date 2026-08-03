from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import psycopg

from .models import (
    CorpusSnapshot,
    PacketSample,
    StoredArtifact,
    StoredCollectionRun,
    StoredPacket,
    StoredSource,
)

REQUIRED_TABLES = (
    "evidence_source",
    "collection_run",
    "evidence_artifact",
    "evidence_packet",
    "node_execution",
)


class AssessmentRepositoryError(RuntimeError):
    """Raised when the assessment store cannot be queried safely."""


def _validated_schema_name(schema: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", schema):
        raise AssessmentRepositoryError(
            f"Unsupported schema name {schema!r}. Use an unquoted PostgreSQL identifier."
        )
    return schema


def _qualified(schema: str, table: str) -> str:
    return f"{_validated_schema_name(schema)}.{table}"


def _require_datetime(value: Any, label: str) -> datetime:
    if not isinstance(value, datetime):
        raise AssessmentRepositoryError(
            f"Expected {label} to be a timestamp, got {type(value)!r}"
        )
    return value


def _fetch_required_tables(connection: psycopg.Connection[Any], schema: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = %s AND table_name = ANY(%s)
            ORDER BY table_name
            """,
            (schema, list(REQUIRED_TABLES)),
        )
        present = {row[0] for row in cursor.fetchall()}
    missing = [table for table in REQUIRED_TABLES if table not in present]
    if missing:
        names = ", ".join(f"{schema}.{table}" for table in missing)
        raise AssessmentRepositoryError(
            f"Required Evidence Packet tables are unavailable: {names}"
        )


def load_corpus_snapshot(
    dsn: str,
    *,
    schema: str = "operational_intelligence",
    include_samples: bool = False,
    sample_limit: int = 5,
    include_artifact_content: bool = False,
) -> CorpusSnapshot:
    schema = _validated_schema_name(schema)
    sample_limit = max(0, sample_limit)
    with psycopg.connect(dsn) as connection:
        _fetch_required_tables(connection, schema)
        sources = _load_sources(connection, schema)
        collection_runs = _load_collection_runs(connection, schema)
        artifacts = _load_artifacts(
            connection, schema, include_artifact_content=include_artifact_content
        )
        packets = _load_packets(connection, schema)
    samples = _sample_packets(packets, limit=sample_limit) if include_samples else ()
    return CorpusSnapshot(
        sources=tuple(sources),
        collection_runs=tuple(collection_runs),
        artifacts=tuple(artifacts),
        packets=tuple(packets),
        sample_packets=tuple(samples),
    )


def _load_sources(
    connection: psycopg.Connection[Any], schema: str
) -> list[StoredSource]:
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT source_id::text, source_type, source_key, display_name,
                   configuration_fingerprint, created_at
            FROM {_qualified(schema, "evidence_source")}
            ORDER BY created_at, source_type, source_key
            """
        )
        rows = cursor.fetchall()
    return [
        StoredSource(
            source_id=row[0],
            source_type=row[1],
            source_key=row[2],
            display_name=row[3],
            configuration_fingerprint=row[4],
            created_at=_require_datetime(row[5], "evidence_source.created_at"),
        )
        for row in rows
    ]


def _load_collection_runs(
    connection: psycopg.Connection[Any], schema: str
) -> list[StoredCollectionRun]:
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT collection_run_id::text, source_id::text, external_execution_id,
                   collector_name, collector_version, redaction_policy_version,
                   status, collection_started_at, collection_completed_at,
                   error_code, error_message_redacted, evidence_packet_id::text,
                   replay_of_collection_run_id::text, existing_content_hash,
                   incoming_content_hash, created_at
            FROM {_qualified(schema, "collection_run")}
            ORDER BY collection_started_at, collection_run_id
            """
        )
        rows = cursor.fetchall()
    return [
        StoredCollectionRun(
            collection_run_id=row[0],
            source_id=row[1],
            external_execution_id=row[2],
            collector_name=row[3],
            collector_version=row[4],
            redaction_policy_version=row[5],
            status=row[6],
            collection_started_at=_require_datetime(
                row[7], "collection_run.collection_started_at"
            ),
            collection_completed_at=row[8],
            error_code=row[9],
            error_message_redacted=row[10],
            evidence_packet_id=row[11],
            replay_of_collection_run_id=row[12],
            existing_content_hash=row[13],
            incoming_content_hash=row[14],
            created_at=_require_datetime(row[15], "collection_run.created_at"),
        )
        for row in rows
    ]


def _load_artifacts(
    connection: psycopg.Connection[Any],
    schema: str,
    *,
    include_artifact_content: bool,
) -> list[StoredArtifact]:
    content_projection = "content_json" if include_artifact_content else "NULL::jsonb"
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT artifact_id::text, collection_run_id::text, logical_name,
                   source_artifact_type, artifact_schema_version, media_type,
                   content_hash, byte_size, {content_projection} AS content_json,
                   capture_status, event_time, collected_at, error_code,
                   error_message_redacted
            FROM {_qualified(schema, "evidence_artifact")}
            ORDER BY collected_at, artifact_id
            """
        )
        rows = cursor.fetchall()
    return [
        StoredArtifact(
            artifact_id=row[0],
            collection_run_id=row[1],
            logical_name=row[2],
            source_artifact_type=row[3],
            artifact_schema_version=row[4],
            media_type=row[5],
            content_hash=row[6],
            byte_size=row[7],
            content_json=row[8],
            capture_status=row[9],
            event_time=row[10],
            collected_at=_require_datetime(row[11], "evidence_artifact.collected_at"),
            error_code=row[12],
            error_message_redacted=row[13],
        )
        for row in rows
    ]


def _load_packets(
    connection: psycopg.Connection[Any], schema: str
) -> list[StoredPacket]:
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT packet_id::text, packet_schema_version, packet_type,
                   invocation_id, project_name, invocation_status, started_at,
                   completed_at, elapsed_seconds::float8, packet_content_hash,
                   packet, collected_at
            FROM {_qualified(schema, "evidence_packet")}
            ORDER BY started_at, packet_id
            """
        )
        rows = cursor.fetchall()
    return [
        StoredPacket(
            packet_id=row[0],
            packet_schema_version=row[1],
            packet_type=row[2],
            invocation_id=row[3],
            project_name=row[4],
            invocation_status=row[5],
            started_at=_require_datetime(row[6], "evidence_packet.started_at"),
            completed_at=_require_datetime(row[7], "evidence_packet.completed_at"),
            elapsed_seconds=float(row[8]),
            packet_content_hash=row[9],
            packet=row[10],
            collected_at=_require_datetime(row[11], "evidence_packet.collected_at"),
        )
        for row in rows
    ]


def _sample_packets(
    packets: list[StoredPacket], *, limit: int
) -> tuple[PacketSample, ...]:
    selected = packets[:limit]
    return tuple(
        PacketSample(
            packet_id=packet.packet_id,
            packet_schema_version=packet.packet_schema_version,
            packet_type=packet.packet_type,
            project_name=packet.project_name,
            invocation_status=packet.invocation_status,
            started_at=packet.started_at,
            collected_at=packet.collected_at,
            node_execution_count=len(packet.packet.get("node_executions") or []),
        )
        for packet in selected
    )
