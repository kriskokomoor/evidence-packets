from __future__ import annotations

import platform
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import EvidencePacket
from .errors import CollectorError
from .git_context import collect_git_context
from .redaction import REDACTION_POLICY_VERSION, sanitize_command, sanitize_dbt_args
from .util import packet_hash, read_json, sha256_file, sha256_text, utc_now_iso
from .version import collector_version

SUCCESS = {"success", "pass"}
WARNING = {"warn", "warning"}
SKIPPED = {"skipped", "skip"}
FAILED = {"error", "fail", "failed", "runtime error"}


def _metadata(artifact: dict[str, Any]) -> dict[str, Any]:
    value = artifact.get("metadata", {})
    return value if isinstance(value, dict) else {}


def _iso(value: Any) -> str | None:
    if not value:
        return None
    text = str(value).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).astimezone(UTC).isoformat()
    except ValueError:
        return str(value)


def _timing_bounds(results: list[dict[str, Any]], generated_at: Any) -> tuple[str, str]:
    starts: list[str] = []
    ends: list[str] = []
    for result in results:
        for timing in result.get("timing") or []:
            if timing.get("started_at"):
                starts.append(_iso(timing["started_at"]) or "")
            if timing.get("completed_at"):
                ends.append(_iso(timing["completed_at"]) or "")
    fallback = _iso(generated_at) or utc_now_iso()
    return (min(starts) if starts else fallback, max(ends) if ends else fallback)


def _overall_status(statuses: list[str]) -> str:
    normalized = {s.lower() for s in statuses}
    if normalized & FAILED:
        return "error"
    if normalized & WARNING:
        return "warning"
    if normalized and normalized <= (SUCCESS | SKIPPED):
        return "success"
    return "unknown"


def _selection_expression(value: Any) -> str | None:
    """Normalize dbt's selector representation for the packet schema.

    Current dbt versions serialize ``args.select`` as a list even when only
    one selector was supplied. Older artifacts may contain a string or omit
    the value entirely.
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return " ".join(str(selector) for selector in value)
    return str(value)


def _relation(node: dict[str, Any]) -> dict[str, Any] | None:
    database = node.get("database")
    schema = node.get("schema")
    alias = node.get("alias") or node.get("name")
    relation_name = node.get("relation_name")
    if not any((database, schema, alias, relation_name)):
        return None
    return {
        "database": database,
        "schema": schema,
        "identifier": alias,
        "relation_name": relation_name,
    }


def _target_identity(
    args: dict[str, Any],
    rr_meta: dict[str, Any],
    mf_meta: dict[str, Any],
    node_executions: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    target_name = (
        args.get("target") or rr_meta.get("target_name") or mf_meta.get("target_name")
    )
    name_source = (
        "run_results.args.target"
        if args.get("target")
        else "run_results.metadata.target_name"
        if rr_meta.get("target_name")
        else "manifest.metadata.target_name"
        if mf_meta.get("target_name")
        else None
    )
    databases = sorted(
        {
            str(relation["database"])
            for node in node_executions
            if node["resource_type"] == "model"
            for relation in [node.get("relation") or {}]
            if relation.get("database")
        }
    )
    schemas = sorted(
        {
            str(relation["schema"])
            for node in node_executions
            if node["resource_type"] == "model"
            for relation in [node.get("relation") or {}]
            if relation.get("schema")
        }
    )

    def resolved(
        metadata_value: Any, metadata_source: str, observed: list[str]
    ) -> tuple[Any, dict[str, Any]]:
        if metadata_value:
            return metadata_value, {
                "value": metadata_value,
                "source": metadata_source,
                "confidence": "direct",
            }
        if len(observed) == 1:
            return observed[0], {
                "value": observed[0],
                "source": "executed_model_relations",
                "confidence": "derived_consensus",
                "observed_values": observed,
            }
        return None, {
            "value": None,
            "source": None,
            "confidence": "unresolved",
            "observed_values": observed,
            "reason": "no observed value"
            if not observed
            else "executed models disagree",
        }

    database, database_provenance = resolved(
        rr_meta.get("target_database") or mf_meta.get("target_database"),
        "artifact.metadata.target_database",
        databases,
    )
    schema, schema_provenance = resolved(
        rr_meta.get("target_schema") or mf_meta.get("target_schema"),
        "artifact.metadata.target_schema",
        schemas,
    )
    name_provenance = {
        "value": target_name,
        "source": name_source,
        "confidence": "direct" if name_source else "unresolved",
    }
    return (
        {
            "target_name": target_name,
            "target_database": database,
            "target_schema": schema,
        },
        {
            "target_name": name_provenance,
            "target_database": database_provenance,
            "target_schema": schema_provenance,
        },
    )


def _build_node_execution(
    result: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    unique_id = str(result.get("unique_id", ""))
    nodes = manifest.get("nodes", {})
    node = nodes.get(unique_id, {}) if isinstance(nodes, dict) else {}
    compiled_code = node.get("compiled_code") or node.get("compiled_sql")
    depends_on = node.get("depends_on") or {}
    depends_on_nodes = (
        depends_on.get("nodes", []) if isinstance(depends_on, dict) else []
    )

    return {
        "unique_id": unique_id,
        "resource_type": str(
            node.get("resource_type") or unique_id.split(".", 1)[0] or "unknown"
        ),
        "name": str(node.get("name") or unique_id.rsplit(".", 1)[-1]),
        "package_name": node.get("package_name"),
        "status": str(result.get("status", "unknown")),
        "message": result.get("message"),
        "execution_seconds": float(result.get("execution_time") or 0.0),
        "thread_id": result.get("thread_id"),
        "timing": result.get("timing") or [],
        "adapter_response": result.get("adapter_response") or {},
        "failures": result.get("failures"),
        "relation": _relation(node),
        "config": node.get("config") or {},
        "tags": node.get("tags") or [],
        "depends_on_nodes": depends_on_nodes,
        "original_file_path": node.get("original_file_path"),
        "compiled_code_hash": sha256_text(compiled_code) if compiled_code else None,
    }


def build_evidence_packet(
    project_dir: Path,
    target_dir: Path,
    *,
    command: str | None = None,
    command_args: list[str] | None = None,
    dbt_exit_code: int | None = None,
    manifest_data: dict[str, Any] | None = None,
    run_results_data: dict[str, Any] | None = None,
    artifact_descriptors: dict[str, dict[str, Any]] | None = None,
) -> EvidencePacket:
    manifest_path = target_dir / "manifest.json"
    run_results_path = target_dir / "run_results.json"

    missing = []
    if manifest_data is None and not manifest_path.exists():
        missing.append(str(manifest_path))
    if run_results_data is None and not run_results_path.exists():
        missing.append(str(run_results_path))
    if missing:
        raise CollectorError(
            f"Required dbt artifacts are missing: {', '.join(missing)}"
        )

    manifest = manifest_data if manifest_data is not None else read_json(manifest_path)
    run_results = (
        run_results_data
        if run_results_data is not None
        else read_json(run_results_path)
    )
    results = run_results.get("results")
    if not isinstance(results, list):
        raise CollectorError("run_results.json does not contain a results array")

    rr_meta = _metadata(run_results)
    mf_meta = _metadata(manifest)
    invocation_id = rr_meta.get("invocation_id") or mf_meta.get("invocation_id")
    if not invocation_id:
        raise CollectorError("No invocation_id found in dbt artifact metadata")

    node_executions = [_build_node_execution(r, manifest) for r in results]
    statuses = [n["status"] for n in node_executions]
    started_at, completed_at = _timing_bounds(results, rr_meta.get("generated_at"))

    elapsed = run_results.get("elapsed_time")
    if elapsed is None:
        start_dt = datetime.fromisoformat(started_at)
        end_dt = datetime.fromisoformat(completed_at)
        elapsed = max(0.0, (end_dt - start_dt).total_seconds())

    project_name = (
        mf_meta.get("project_name")
        or manifest.get("project_name")
        or project_dir.resolve().name
    )
    raw_args = (
        run_results.get("args") if isinstance(run_results.get("args"), dict) else {}
    )
    if command_args:
        raw_args = {**raw_args, "collector_wrapper_argv": command_args}
    args, redacted_arg_keys = sanitize_dbt_args(raw_args)

    normalized_statuses = [s.lower() for s in statuses]
    summary = {
        "total": len(statuses),
        "succeeded": sum(s in SUCCESS for s in normalized_statuses),
        "warned": sum(s in WARNING for s in normalized_statuses),
        "failed": sum(s in FAILED for s in normalized_statuses),
        "skipped": sum(s in SKIPPED for s in normalized_statuses),
        "overall_status": _overall_status(statuses),
    }

    if artifact_descriptors is not None:
        artifacts = artifact_descriptors
    else:
        artifacts = {
            "manifest": {
                "logical_name": "manifest.json",
                "hash": sha256_file(manifest_path),
            },
            "run_results": {
                "logical_name": "run_results.json",
                "hash": sha256_file(run_results_path),
            },
        }
        for filename in ("catalog.json", "sources.json"):
            path = target_dir / filename
            artifacts[filename.removesuffix(".json")] = {
                "logical_name": filename,
                "available": path.exists(),
                "hash": sha256_file(path) if path.exists() else None,
            }

    target_identity, target_provenance = _target_identity(
        raw_args, rr_meta, mf_meta, node_executions
    )
    packet: EvidencePacket = {
        "identity": {
            "packet_id": str(uuid.uuid4()),
            "packet_schema_version": "0.2.0",
            "packet_type": "dbt_execution",
            "packet_created_at": utc_now_iso(),
        },
        "scope": {
            "platform": "dbt",
            "scope_type": "invocation",
            "project_name": str(project_name),
            "selection_expression": _selection_expression(args.get("select")),
            "resolved_node_ids": [n["unique_id"] for n in node_executions],
        },
        "invocation": {
            "invocation_id": str(invocation_id),
            "command": sanitize_command(command) or str(args.get("which") or "unknown"),
            "args": args,
            "started_at": started_at,
            "completed_at": completed_at,
            "elapsed_seconds": float(elapsed),
            "status": summary["overall_status"],
            "dbt_exit_code": dbt_exit_code,
        },
        "environment": {
            "dbt_version": rr_meta.get("dbt_version") or mf_meta.get("dbt_version"),
            "adapter_type": rr_meta.get("adapter_type") or mf_meta.get("adapter_type"),
            **target_identity,
            "target_identity_provenance": target_provenance,
            "python_version": platform.python_version(),
            "operating_system": platform.platform(),
            "collector_host": platform.node(),
        },
        "code_context": {
            **collect_git_context(project_dir),
            "manifest_hash": artifacts["manifest"]["hash"],
        },
        "node_executions": node_executions,
        "execution_summary": summary,
        "artifacts": artifacts,
        "provenance": {
            "collector_name": "evidence-packets",
            "collector_version": collector_version(),
            "collection_method": "post-invocation-artifact-parse",
            "source_types": ["manifest.json", "run_results.json"],
            "redaction_policy_version": REDACTION_POLICY_VERSION,
            "redacted_argument_keys": redacted_arg_keys,
        },
        "integrity": {
            "canonicalization_method": "sorted-json-v2",
            "packet_content_hash": "",
        },
    }

    # Hash the complete packet with only the hash value blanked. This is stable
    # and permits verification without removing arbitrary fields.
    packet["integrity"]["packet_content_hash"] = packet_hash(packet)
    return packet
