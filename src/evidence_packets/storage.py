from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from .artifacts import CapturedArtifact
from .redaction import REDACTION_POLICY_VERSION, redact_message
from .util import canonical_json, sha256_bytes
from .version import collector_version


@dataclass(frozen=True)
class PacketPersistence:
    packet_id: str
    outcome: str  # inserted, replay, conflict
    existing_hash: str | None = None
    incoming_hash: str | None = None
    replay_collection_run_id: str | None = None


class CollectionConflict(RuntimeError):
    def __init__(self, result: PacketPersistence):
        super().__init__(
            f"Conflicting evidence for existing packet {result.packet_id}: "
            f"{result.existing_hash} != {result.incoming_hash}"
        )
        self.result = result


def _utc_now() -> datetime:
    return datetime.now(UTC)


def source_fingerprint(source_type: str, source_key: str) -> str:
    return sha256_bytes(
        canonical_json({"source_key": source_key, "source_type": source_type})
    )


def resolve_source(
    dsn: str,
    *,
    source_key: str,
    display_name: str | None = None,
    source_type: str = "dbt",
) -> str:
    source_id = str(
        uuid.uuid5(uuid.NAMESPACE_URL, f"evidence-source:{source_type}:{source_key}")
    )
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO operational_intelligence.evidence_source (
                    source_id, source_type, source_key, display_name, configuration_fingerprint
                ) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (source_type, source_key) DO UPDATE
                  SET display_name = COALESCE(operational_intelligence.evidence_source.display_name,
                                              EXCLUDED.display_name)
                RETURNING source_id
                """,
                (
                    source_id,
                    source_type,
                    source_key,
                    display_name,
                    source_fingerprint(source_type, source_key),
                ),
            )
            row = cursor.fetchone()
        connection.commit()
    return str(row[0])


def create_collection_run(dsn: str, *, source_id: str) -> str:
    run_id = str(uuid.uuid4())
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO operational_intelligence.collection_run (
                    collection_run_id, source_id, collector_name, collector_version,
                    redaction_policy_version, status, collection_started_at
                ) VALUES (%s, %s, 'evidence-packets', %s, %s, 'running', %s)
                """,
                (
                    run_id,
                    source_id,
                    collector_version(),
                    REDACTION_POLICY_VERSION,
                    _utc_now(),
                ),
            )
        connection.commit()
    return run_id


def persist_artifact(
    dsn: str, collection_run_id: str, artifact: CapturedArtifact
) -> None:
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO operational_intelligence.evidence_artifact (
                    artifact_id, collection_run_id, logical_name, source_artifact_type,
                    artifact_schema_version, media_type, content_hash, byte_size,
                    content_json, capture_status, event_time, error_code,
                    error_message_redacted
                ) VALUES (
                    %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s
                )
                """,
                (
                    str(uuid.uuid4()),
                    collection_run_id,
                    artifact.logical_name,
                    artifact.source_artifact_type,
                    artifact.artifact_schema_version,
                    artifact.media_type,
                    artifact.content_hash,
                    artifact.byte_size,
                    Jsonb(artifact.content_json)
                    if artifact.content_json is not None
                    else None,
                    artifact.capture_status,
                    artifact.event_time,
                    artifact.error_code,
                    artifact.error_message_redacted,
                ),
            )
        connection.commit()


def update_collection_execution_id(dsn: str, run_id: str, invocation_id: str) -> None:
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE operational_intelligence.collection_run "
                "SET external_execution_id=%s WHERE collection_run_id=%s",
                (invocation_id, run_id),
            )
        connection.commit()


def finalize_collection_run(
    dsn: str,
    run_id: str,
    *,
    status: str,
    packet_id: str | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    replay_of: str | None = None,
    existing_hash: str | None = None,
    incoming_hash: str | None = None,
) -> None:
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE operational_intelligence.collection_run SET
                    status=%s, collection_completed_at=%s, evidence_packet_id=%s,
                    error_code=%s, error_message_redacted=%s,
                    replay_of_collection_run_id=%s, existing_content_hash=%s,
                    incoming_content_hash=%s
                WHERE collection_run_id=%s AND status='running'
                """,
                (
                    status,
                    _utc_now(),
                    packet_id,
                    error_code,
                    redact_message(error_message) if error_message else None,
                    replay_of,
                    existing_hash,
                    incoming_hash,
                    run_id,
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError(f"Collection run {run_id} was not running")
        connection.commit()


def _insert_packet_and_nodes(cursor: Any, packet: dict[str, Any]) -> None:
    identity, scope, invocation = (
        packet["identity"],
        packet["scope"],
        packet["invocation"],
    )
    cursor.execute(
        """
        INSERT INTO operational_intelligence.evidence_packet (
            packet_id, packet_schema_version, packet_type, invocation_id,
            project_name, invocation_status, started_at, completed_at,
            elapsed_seconds, packet_content_hash, packet
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            identity["packet_id"],
            identity["packet_schema_version"],
            identity["packet_type"],
            invocation["invocation_id"],
            scope["project_name"],
            invocation["status"],
            invocation["started_at"],
            invocation["completed_at"],
            invocation["elapsed_seconds"],
            packet["integrity"]["packet_content_hash"],
            Jsonb(packet),
        ),
    )
    for node in packet["node_executions"]:
        relation = node.get("relation") or {}
        cursor.execute(
            """
            INSERT INTO operational_intelligence.node_execution (
                packet_id, unique_id, resource_type, node_name, package_name,
                relation_name, status, execution_seconds, adapter_response, node_payload
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                identity["packet_id"],
                node["unique_id"],
                node["resource_type"],
                node["name"],
                node.get("package_name"),
                relation.get("relation_name"),
                node["status"],
                node["execution_seconds"],
                Jsonb(node.get("adapter_response") or {}),
                Jsonb(node),
            ),
        )


def persist_packet(dsn: str, packet: dict[str, Any]) -> tuple[str, bool]:
    result = persist_packet_explicit(dsn, packet)
    if result.outcome == "conflict":
        raise CollectionConflict(result)
    return result.packet_id, result.outcome == "inserted"


def persist_packet_explicit(dsn: str, packet: dict[str, Any]) -> PacketPersistence:
    scope, invocation = packet["scope"], packet["invocation"]
    incoming_hash = packet["integrity"]["packet_content_hash"]
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            # Serialize contenders for the same logical execution.
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (f"{scope['project_name']}:{invocation['invocation_id']}",),
            )
            cursor.execute(
                """
                SELECT packet_id, packet_content_hash
                FROM operational_intelligence.evidence_packet
                WHERE project_name=%s AND invocation_id=%s
                FOR SHARE
                """,
                (scope["project_name"], invocation["invocation_id"]),
            )
            existing = cursor.fetchone()
            if existing:
                cursor.execute(
                    """
                    SELECT collection_run_id
                    FROM operational_intelligence.collection_run
                    WHERE evidence_packet_id=%s AND status IN ('success','partial')
                    ORDER BY collection_completed_at NULLS LAST, created_at
                    LIMIT 1
                    """,
                    (existing[0],),
                )
                replay = cursor.fetchone()
                outcome = "replay" if existing[1] == incoming_hash else "conflict"
                connection.commit()
                return PacketPersistence(
                    str(existing[0]),
                    outcome,
                    str(existing[1]),
                    incoming_hash,
                    str(replay[0]) if replay else None,
                )
            _insert_packet_and_nodes(cursor, packet)
        connection.commit()
    return PacketPersistence(
        packet["identity"]["packet_id"], "inserted", incoming_hash=incoming_hash
    )
