from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..util import canonical_json, sha256_bytes
from .models import (
    CorpusSnapshot,
    StoredArtifact,
    StoredCollectionRun,
    StoredPacket,
    StoredSource,
)

FIXTURE_CORPUS_VERSION = "0.1.0"


@dataclass(frozen=True)
class FixtureScenario:
    scenario_id: str
    description: str
    collection_run_id: str


def select_fixture_scenarios(snapshot: CorpusSnapshot) -> tuple[FixtureScenario, ...]:
    selected: list[FixtureScenario] = []

    def choose(scenario_id: str, description: str, predicate: Any) -> None:
        for run in snapshot.collection_runs:
            if any(
                item.collection_run_id == run.collection_run_id for item in selected
            ):
                continue
            if predicate(run):
                selected.append(
                    FixtureScenario(scenario_id, description, run.collection_run_id)
                )
                return

    choose(
        "success-complete-collection",
        "A complete successful collection run with a persisted 0.2.0 packet.",
        lambda run: (
            run.status == "success"
            and run.evidence_packet_id is not None
            and _packet_version(snapshot, run.evidence_packet_id) == "0.2.0"
            and run.replay_of_collection_run_id is None
        ),
    )
    choose(
        "partial-optional-artifact-missing",
        "A partial collection run caused by unavailable optional artifacts.",
        lambda run: (
            run.status == "partial"
            and run.error_code == "OPTIONAL_ARTIFACT_UNAVAILABLE"
            and _run_has_artifact_status(
                snapshot, run.collection_run_id, "catalog.json", "missing"
            )
        ),
    )
    choose(
        "failed-required-artifact-missing",
        "A failed collection run caused by missing required artifacts.",
        lambda run: (
            run.status == "failed"
            and _run_has_artifact_error(
                snapshot, run.collection_run_id, "REQUIRED_ARTIFACT_MISSING"
            )
        ),
    )
    choose(
        "historical-content-not-retained",
        "A historical backfill run whose original artifact content was not retained.",
        lambda run: (
            run.evidence_packet_id is not None
            and _packet_version(snapshot, run.evidence_packet_id) == "0.1.0"
            and _run_has_artifact_error(
                snapshot, run.collection_run_id, "HISTORICAL_CONTENT_NOT_RETAINED"
            )
        ),
    )
    choose(
        "replay-linked-collection",
        "A replay-linked collection run that points at an existing packet without conflict.",
        lambda run: run.replay_of_collection_run_id is not None,
    )
    choose(
        "invocation-content-conflict",
        "A collection run finalized as an invocation content conflict.",
        lambda run: (
            run.status == "conflict"
            and run.existing_content_hash != run.incoming_content_hash
        ),
    )
    choose(
        "invalid-optional-artifact",
        "A partial collection with an invalid optional artifact payload.",
        lambda run: (
            run.status == "partial"
            and _run_has_artifact_status(
                snapshot, run.collection_run_id, "catalog.json", "invalid"
            )
        ),
    )
    return tuple(selected)


def export_fixture_corpus(snapshot: CorpusSnapshot) -> dict[str, Any]:
    scenarios = select_fixture_scenarios(snapshot)
    bundles = [sanitize_fixture_scenario(snapshot, scenario) for scenario in scenarios]
    return {
        "fixture_corpus_version": FIXTURE_CORPUS_VERSION,
        "scenario_count": len(bundles),
        "scenarios": bundles,
    }


def write_fixture_corpus(snapshot: CorpusSnapshot, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    exported = export_fixture_corpus(snapshot)
    written: list[Path] = []
    for scenario in exported["scenarios"]:
        path = output_dir / f"{scenario['scenario_id']}.json"
        path.write_text(
            json.dumps(scenario, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        written.append(path)
    index = output_dir / "index.json"
    index.write_text(
        json.dumps(exported, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    written.append(index)
    return written


def load_fixture_corpus(root: Path) -> CorpusSnapshot:
    scenarios = json.loads((root / "index.json").read_text(encoding="utf-8"))[
        "scenarios"
    ]
    sources: dict[str, StoredSource] = {}
    runs: dict[str, StoredCollectionRun] = {}
    artifacts: dict[str, StoredArtifact] = {}
    packets: dict[str, StoredPacket] = {}
    for scenario in scenarios:
        source = scenario["source"]
        source_record = StoredSource(
            source_id=source["source_id"],
            source_type=source["source_type"],
            source_key=source["source_key"],
            display_name=source["display_name"],
            configuration_fingerprint=source["configuration_fingerprint"],
            created_at=_parse_datetime(source["created_at"]),
        )
        sources[source_record.source_id] = source_record
        run = scenario["collection_run"]
        run_record = StoredCollectionRun(
            collection_run_id=run["collection_run_id"],
            source_id=run["source_id"],
            external_execution_id=run["external_execution_id"],
            collector_name=run["collector_name"],
            collector_version=run["collector_version"],
            redaction_policy_version=run["redaction_policy_version"],
            status=run["status"],
            collection_started_at=_parse_datetime(run["collection_started_at"]),
            collection_completed_at=_parse_datetime(run["collection_completed_at"])
            if run["collection_completed_at"]
            else None,
            error_code=run["error_code"],
            error_message_redacted=run["error_message_redacted"],
            evidence_packet_id=run["evidence_packet_id"],
            replay_of_collection_run_id=run["replay_of_collection_run_id"],
            existing_content_hash=run["existing_content_hash"],
            incoming_content_hash=run["incoming_content_hash"],
            created_at=_parse_datetime(run["created_at"]),
        )
        runs[run_record.collection_run_id] = run_record
        for artifact in scenario["artifacts"]:
            collection_run_id = artifact.get(
                "collection_run_id", run_record.collection_run_id
            )
            artifact_record = StoredArtifact(
                artifact_id=artifact["artifact_id"],
                collection_run_id=collection_run_id,
                logical_name=artifact["logical_name"],
                source_artifact_type=artifact["source_artifact_type"],
                artifact_schema_version=artifact["artifact_schema_version"],
                media_type=artifact["media_type"],
                content_hash=artifact["content_hash"],
                byte_size=artifact["byte_size"],
                content_json=None,
                capture_status=artifact["capture_status"],
                event_time=_parse_datetime(artifact["event_time"])
                if artifact["event_time"]
                else None,
                collected_at=_parse_datetime(artifact["collected_at"]),
                error_code=artifact["error_code"],
                error_message_redacted=artifact["error_message_redacted"],
            )
            artifacts[artifact_record.artifact_id] = artifact_record
        packet = scenario.get("evidence_packet")
        if packet is not None:
            packet_record = StoredPacket(
                packet_id=packet["packet_id"],
                packet_schema_version=packet["packet_schema_version"],
                packet_type=packet["packet_type"],
                invocation_id=packet["invocation_id"],
                project_name=packet["project_name"],
                invocation_status=packet["invocation_status"],
                started_at=_parse_datetime(packet["started_at"]),
                completed_at=_parse_datetime(packet["completed_at"]),
                elapsed_seconds=float(packet["elapsed_seconds"]),
                packet_content_hash=packet["packet_content_hash"],
                packet=packet["packet"],
                collected_at=_parse_datetime(packet["collected_at"]),
            )
            packets[packet_record.packet_id] = packet_record
    return CorpusSnapshot(
        sources=tuple(sources.values()),
        collection_runs=tuple(runs.values()),
        artifacts=tuple(artifacts.values()),
        packets=tuple(packets.values()),
    )


def sanitize_fixture_scenario(
    snapshot: CorpusSnapshot, scenario: FixtureScenario
) -> dict[str, Any]:
    run = next(
        item
        for item in snapshot.collection_runs
        if item.collection_run_id == scenario.collection_run_id
    )
    source = next(item for item in snapshot.sources if item.source_id == run.source_id)
    packet = next(
        (item for item in snapshot.packets if item.packet_id == run.evidence_packet_id),
        None,
    )
    artifacts = [
        artifact
        for artifact in snapshot.artifacts
        if artifact.collection_run_id == run.collection_run_id
    ]
    state = _SanitizationState(scenario.scenario_id)
    return {
        "fixture_schema_version": FIXTURE_CORPUS_VERSION,
        "scenario_id": scenario.scenario_id,
        "scenario_description": scenario.description,
        "sanitization": {
            "identifier_namespace": str(state.namespace),
            "content_json_retained": False,
            "removed_fields": [
                "evidence_artifact.content_json",
            ],
            "replacement_notes": [
                "UUID-like identifiers were regenerated deterministically per scenario.",
                "Hash-like fields were replaced with synthetic sha256 digests.",
                "Project-specific names, hostnames, and filesystem paths were replaced.",
            ],
        },
        "source": _sanitize_source(source, state),
        "collection_run": _sanitize_collection_run(run, state),
        "artifacts": [_sanitize_artifact(artifact, state) for artifact in artifacts],
        "evidence_packet": _sanitize_packet_record(packet, state)
        if packet is not None
        else None,
    }


class _SanitizationState:
    def __init__(self, scenario_id: str) -> None:
        self.scenario_id = scenario_id
        self.namespace = uuid.uuid5(
            uuid.NAMESPACE_URL, f"evidence-packets-fixture:{scenario_id}"
        )
        self.project_map: dict[str, str] = {}
        self.package_map: dict[str, str] = {}
        self.unique_id_map: dict[str, str] = {}
        self.node_name_map: dict[str, str] = {}
        self.tag_map: dict[str, str] = {}
        self.database_map: dict[str, str] = {}
        self.schema_map: dict[str, str] = {}
        self.identifier_map: dict[str, str] = {}

    def uuid(self, label: str, original: str | None) -> str | None:
        if original is None:
            return None
        return str(uuid.uuid5(self.namespace, f"{label}:{original}"))

    def digest(self, label: str, original: str | None) -> str | None:
        if original is None:
            return None
        return sha256_bytes(
            canonical_json(
                {"label": label, "original": original, "scenario": self.scenario_id}
            )
        )

    def project(self, value: str | None) -> str | None:
        return self._mapped(self.project_map, value, "fixture_project")

    def package(self, value: str | None) -> str | None:
        return self._mapped(self.package_map, value, "fixture_package")

    def database(self, value: str | None) -> str | None:
        return self._mapped(self.database_map, value, "fixture_db")

    def schema(self, value: str | None) -> str | None:
        return self._mapped(self.schema_map, value, "fixture_schema")

    def identifier(self, value: str | None) -> str | None:
        return self._mapped(self.identifier_map, value, "fixture_identifier")

    def tag(self, value: str | None) -> str | None:
        return self._mapped(self.tag_map, value, "fixture_tag")

    def node_name(self, value: str | None) -> str | None:
        return self._mapped(self.node_name_map, value, "node")

    def unique_id(self, value: str | None) -> str | None:
        if value is None:
            return None
        if value not in self.unique_id_map:
            resource_type = value.split(".", 1)[0] if "." in value else "node"
            index = len(self.unique_id_map) + 1
            self.unique_id_map[value] = f"{resource_type}.fixture.node_{index}"
        return self.unique_id_map[value]

    def _mapped(
        self, mapping: dict[str, str], value: str | None, prefix: str
    ) -> str | None:
        if value is None:
            return None
        if value not in mapping:
            mapping[value] = f"{prefix}_{len(mapping) + 1}"
        return mapping[value]


def _sanitize_source(source: StoredSource, state: _SanitizationState) -> dict[str, Any]:
    return {
        "source_id": state.uuid("source_id", source.source_id),
        "source_type": source.source_type,
        "source_key": state.project(source.source_key),
        "display_name": state.project(source.display_name),
        "configuration_fingerprint": state.digest(
            "configuration_fingerprint", source.configuration_fingerprint
        ),
        "created_at": source.created_at.isoformat(),
    }


def _sanitize_collection_run(
    run: StoredCollectionRun, state: _SanitizationState
) -> dict[str, Any]:
    return {
        "collection_run_id": state.uuid("collection_run_id", run.collection_run_id),
        "source_id": state.uuid("source_id", run.source_id),
        "external_execution_id": _sanitize_text(run.external_execution_id, state),
        "collector_name": run.collector_name,
        "collector_version": run.collector_version,
        "redaction_policy_version": run.redaction_policy_version,
        "status": run.status,
        "collection_started_at": run.collection_started_at.isoformat(),
        "collection_completed_at": run.collection_completed_at.isoformat()
        if run.collection_completed_at
        else None,
        "error_code": run.error_code,
        "error_message_redacted": _sanitize_text(run.error_message_redacted, state),
        "evidence_packet_id": state.uuid("evidence_packet_id", run.evidence_packet_id),
        "replay_of_collection_run_id": state.uuid(
            "replay_of_collection_run_id", run.replay_of_collection_run_id
        ),
        "existing_content_hash": state.digest(
            "existing_content_hash", run.existing_content_hash
        ),
        "incoming_content_hash": state.digest(
            "incoming_content_hash", run.incoming_content_hash
        ),
        "created_at": run.created_at.isoformat(),
    }


def _sanitize_artifact(
    artifact: StoredArtifact, state: _SanitizationState
) -> dict[str, Any]:
    return {
        "artifact_id": state.uuid("artifact_id", artifact.artifact_id),
        "collection_run_id": state.uuid(
            "collection_run_id", artifact.collection_run_id
        ),
        "logical_name": artifact.logical_name,
        "source_artifact_type": artifact.source_artifact_type,
        "artifact_schema_version": artifact.artifact_schema_version,
        "media_type": artifact.media_type,
        "content_hash": state.digest("artifact_content_hash", artifact.content_hash),
        "byte_size": artifact.byte_size,
        "capture_status": artifact.capture_status,
        "event_time": artifact.event_time.isoformat() if artifact.event_time else None,
        "collected_at": artifact.collected_at.isoformat(),
        "error_code": artifact.error_code,
        "error_message_redacted": _sanitize_text(
            artifact.error_message_redacted, state
        ),
    }


def _sanitize_packet_record(
    packet: StoredPacket, state: _SanitizationState
) -> dict[str, Any]:
    sanitized_packet = _sanitize_value(packet.packet, state, ())
    return {
        "packet_id": state.uuid("packet_id", packet.packet_id),
        "packet_schema_version": packet.packet_schema_version,
        "packet_type": packet.packet_type,
        "invocation_id": _sanitize_text(packet.invocation_id, state),
        "project_name": state.project(packet.project_name),
        "invocation_status": packet.invocation_status,
        "started_at": packet.started_at.isoformat(),
        "completed_at": packet.completed_at.isoformat(),
        "elapsed_seconds": packet.elapsed_seconds,
        "packet_content_hash": state.digest(
            "packet_content_hash", packet.packet_content_hash
        ),
        "packet": sanitized_packet,
        "collected_at": packet.collected_at.isoformat(),
    }


def _sanitize_value(
    value: Any, state: _SanitizationState, path: tuple[str, ...]
) -> Any:
    if isinstance(value, dict):
        sanitized = {
            key: _sanitize_value(item, state, path + (str(key),))
            for key, item in value.items()
        }
        relation = sanitized.get("relation")
        if isinstance(relation, dict):
            relation_name = _relation_name_from_relation(relation)
            relation["relation_name"] = relation_name
        return sanitized
    if isinstance(value, list):
        return [_sanitize_value(item, state, path) for item in value]
    if isinstance(value, str):
        return _sanitize_string(value, state, path)
    return value


def _sanitize_string(
    value: str, state: _SanitizationState, path: tuple[str, ...]
) -> str:
    key = path[-1] if path else ""
    if key in {"packet_id", "source_id", "collection_run_id", "artifact_id"}:
        return state.uuid(key, value) or value
    if key in {
        "packet_content_hash",
        "hash",
        "content_hash",
        "compiled_code_hash",
        "manifest_hash",
        "dirty_diff_hash",
        "existing_content_hash",
        "incoming_content_hash",
        "configuration_fingerprint",
    }:
        return state.digest(key, value) or value
    if key in {"project_name", "source_key", "display_name"}:
        return state.project(value) or value
    if key in {"package_name"}:
        return state.package(value) or value
    if key in {"invocation_id", "external_execution_id"}:
        return f"fixture-invocation-{state.scenario_id}"
    if key in {"resolved_node_ids", "depends_on_nodes"}:
        return state.unique_id(value) or value
    if key in {"target_name"}:
        return "fixture_target"
    if key in {"target_database", "database"}:
        return state.database(value) or value
    if key in {"target_schema", "schema"}:
        return state.schema(value) or value
    if key == "observed_values":
        if "target_database" in path:
            return state.database(value) or value
        if "target_schema" in path:
            return state.schema(value) or value
    if key in {"identifier"}:
        return state.identifier(value) or value
    if key in {"repository_identity_source"}:
        return value
    if key in {"repository"}:
        return "[REPOSITORY]"
    if key in {"collector_host"}:
        return "[HOSTNAME]"
    if key in {"unique_id"}:
        return state.unique_id(value) or value
    if key in {"name", "node_name"}:
        return state.node_name(value) or value
    if key in {"original_file_path"}:
        suffix = Path(value).suffix or ".sql"
        return f"models/{state.node_name(value) or 'node'}{suffix}"
    if key in {"project_dir", "profiles_dir", "log_path"}:
        return "[REDACTED_PATH]"
    if key == "select":
        return "fixture_selector"
    if key in {"target"}:
        return "fixture_target"
    if key in {"command", "invocation_command", "collector_wrapper_argv"}:
        return "dbt build --target fixture_target --select fixture_selector"
    if key in {"tag", "tags"}:
        return state.tag(value) or value
    if key == "selection_expression":
        return "fixture_selector"
    if key == "relation_name":
        return value
    if value.startswith("postgresql://"):
        return "postgresql://[REDACTED]"
    if _looks_like_hash(value):
        return state.digest(key or "hash", value) or value
    if value.startswith(("/", "/opt/")):
        return "[REDACTED_PATH]"
    return _sanitize_text(value, state)


def _sanitize_text(value: str | None, state: _SanitizationState) -> str | None:
    if value is None:
        return None
    sanitized = value
    sanitized = sanitized.replace("platform_dbt", "fixture_project_1")
    sanitized = sanitized.replace("fixture_project", "fixture_project_1")
    sanitized = re.sub(r"/[^\\s,;]+", "[REDACTED_PATH]", sanitized)
    sanitized = sanitized.replace("33debb99d59b", "[HOSTNAME]")
    sanitized = re.sub(
        r"postgres(?:ql)?://[^\\s]+", "postgresql://[REDACTED]", sanitized
    )
    return sanitized


def _relation_name_from_relation(relation: dict[str, Any]) -> str | None:
    database = relation.get("database")
    schema = relation.get("schema")
    identifier = relation.get("identifier")
    if not all(
        isinstance(value, str) and value for value in (database, schema, identifier)
    ):
        return None
    return f'"{database}"."{schema}"."{identifier}"'


def _packet_version(snapshot: CorpusSnapshot, packet_id: str | None) -> str | None:
    if packet_id is None:
        return None
    for packet in snapshot.packets:
        if packet.packet_id == packet_id:
            return packet.packet_schema_version
    return None


def _run_has_artifact_status(
    snapshot: CorpusSnapshot,
    collection_run_id: str,
    logical_name: str,
    capture_status: str,
) -> bool:
    return any(
        artifact.collection_run_id == collection_run_id
        and artifact.logical_name == logical_name
        and artifact.capture_status == capture_status
        for artifact in snapshot.artifacts
    )


def _run_has_artifact_error(
    snapshot: CorpusSnapshot, collection_run_id: str, error_code: str
) -> bool:
    return any(
        artifact.collection_run_id == collection_run_id
        and artifact.error_code == error_code
        for artifact in snapshot.artifacts
    )


def _parse_datetime(value: str) -> Any:
    from datetime import datetime

    return datetime.fromisoformat(value)


def _looks_like_hash(value: str) -> bool:
    return value.startswith("sha256:") and len(value) == 71
