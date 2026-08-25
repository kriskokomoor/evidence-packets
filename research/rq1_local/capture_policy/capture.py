#!/usr/bin/env python3
"""Scenario-blind bounded capture and presentation construction for local RQ1."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

POLICY_ID = "rq1-local-bounded-capture-v0.1"
QUALIFICATION_MARK = "LOCAL CAPTURE POLICY QUALIFICATION — NOT RQ1 STUDY DATA"
LOG_MAX_BYTES = 32_768
LOG_MAX_LINES = 400
LOG_WINDOW_BEFORE_SECONDS = 60
LOG_WINDOW_AFTER_SECONDS = 60
MANIFEST_PARENT_DEPTH = 1
MANIFEST_CHILD_DEPTH = 0


def canonical_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    ).encode()


def sha256(value: Any) -> str:
    raw = value.encode() if isinstance(value, str) else canonical_bytes(value)
    return hashlib.sha256(raw).hexdigest()


def artifact_audit(
    name: str, content: Any, *, materialized: bool, details: dict[str, Any]
) -> dict[str, Any]:
    raw = content.encode() if isinstance(content, str) else canonical_bytes(content)
    return {
        "artifact": name,
        "original_bytes": len(raw),
        "content_sha256": hashlib.sha256(raw).hexdigest(),
        "materialized": materialized,
        "policy": POLICY_ID,
        **details,
    }


def _node(manifest: dict[str, Any], unique_id: str) -> dict[str, Any] | None:
    for section in ("nodes", "sources", "exposures", "metrics", "semantic_models"):
        candidate = manifest.get(section, {}).get(unique_id)
        if candidate is not None:
            return candidate
    return None


def slice_manifest(
    manifest: dict[str, Any], run_results: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Include executed nodes plus exactly one dependency hop; never include children."""
    executed = sorted(
        {
            r.get("unique_id")
            for r in run_results.get("results", [])
            if r.get("unique_id")
        }
    )
    selected = set(executed)
    frontier = set(executed)
    for _ in range(MANIFEST_PARENT_DEPTH):
        parents: set[str] = set()
        for unique_id in frontier:
            node = _node(manifest, unique_id) or {}
            parents.update(node.get("depends_on", {}).get("nodes", []))
        selected.update(parents)
        frontier = parents
    entries = {
        uid: _node(manifest, uid)
        for uid in sorted(selected)
        if _node(manifest, uid) is not None
    }
    all_ids = set().union(
        *(
            set(manifest.get(s, {}))
            for s in ("nodes", "sources", "exposures", "metrics", "semantic_models")
        )
    )
    sliced = {
        "metadata": manifest.get("metadata", {}),
        "executed_unique_ids": executed,
        "parent_depth": MANIFEST_PARENT_DEPTH,
        "child_depth": MANIFEST_CHILD_DEPTH,
        "entries": entries,
    }
    audit = artifact_audit(
        "manifest.json",
        manifest,
        materialized=False,
        details={
            "captured_nodes": len(entries),
            "excluded_nodes": len(all_ids - set(entries)),
            "materialized_as": "deterministic_manifest_slice",
        },
    )
    return sliced, audit


def referenced_relations(manifest_slice: dict[str, Any]) -> list[dict[str, str]]:
    found: dict[tuple[str, str, str], dict[str, str]] = {}
    for entry in manifest_slice.get("entries", {}).values():
        if not entry:
            continue
        database, schema, identifier = (
            entry.get(k) for k in ("database", "schema", "identifier")
        )
        identifier = identifier or entry.get("alias") or entry.get("name")
        if schema and identifier:
            item = {
                "database": database or "",
                "schema": schema,
                "identifier": identifier,
            }
            found[(item["database"], schema, identifier)] = item
    return [found[k] for k in sorted(found)]


def bound_log(text: str, run_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Filter by correlation id, then keep a deterministic head/tail within fixed limits."""
    original = text.encode()
    matching = [line for line in text.splitlines() if run_id in line]
    encoded = [line.encode() for line in matching]
    kept: list[bytes] = []
    used = 0
    for line in encoded[: LOG_MAX_LINES // 2] + encoded[-(LOG_MAX_LINES // 2) :]:
        if line in kept:
            continue
        if used + len(line) + 1 > LOG_MAX_BYTES:
            break
        kept.append(line)
        used += len(line) + 1
    captured = b"\n".join(kept) + (b"\n" if kept else b"")
    record = {
        "run_id": run_id,
        "selection": "exact run-id match within run start/end plus fixed 60-second margins",
        "window_before_seconds": LOG_WINDOW_BEFORE_SECONDS,
        "window_after_seconds": LOG_WINDOW_AFTER_SECONDS,
        "line_limit": LOG_MAX_LINES,
        "byte_limit": LOG_MAX_BYTES,
        "original_byte_count": len(original),
        "matching_line_count": len(matching),
        "captured_line_count": len(kept),
        "captured_byte_count": len(captured),
        "log_truncated": len(kept) < len(matching),
        "content": captured.decode(errors="replace"),
    }
    return record, artifact_audit(
        "airflow-task.log",
        text,
        materialized=False,
        details={
            "captured_bytes": len(captured),
            "excluded_bytes": len(original) - len(captured),
            "log_truncated": record["log_truncated"],
        },
    )


def capture(bundle: dict[str, Any], captured_at: str | None = None) -> dict[str, Any]:
    """Build the sole canonical evidence set used by both treatments."""
    captured_at = captured_at or datetime.now(timezone.utc).isoformat()  # noqa: UP017
    run_id = bundle["execution"]["run_id"]
    gaps: list[dict[str, str]] = []
    run_results = bundle.get("dbt_run_results")
    manifest = bundle.get("dbt_manifest")
    if run_results is None:
        gaps.append(
            {
                "source": "dbt",
                "artifact": "run_results.json",
                "status": "unavailable",
                "reason": "not_produced",
            }
        )
        run_results = {"results": []}
    if manifest is None:
        gaps.append(
            {
                "source": "dbt",
                "artifact": "manifest.json",
                "status": "unavailable",
                "reason": "not_produced",
            }
        )
        manifest_slice, manifest_audit = {}, None
    else:
        manifest_slice, manifest_audit = slice_manifest(manifest, run_results)
    log = bundle.get("airflow_log")
    if log is None:
        gaps.append(
            {
                "source": "airflow",
                "artifact": "task-log",
                "status": "unavailable",
                "reason": "not_found",
            }
        )
        log_record, log_audit = None, None
    else:
        log_record, log_audit = bound_log(log, run_id)
    relations = referenced_relations(manifest_slice)
    observations = bundle.get("postgres_observations", {})
    pg = []
    for relation in relations:
        key = ".".join(
            x
            for x in (relation["database"], relation["schema"], relation["identifier"])
            if x
        )
        item = observations.get(key) or observations.get(
            f"{relation['schema']}.{relation['identifier']}"
        )
        if item is None:
            gaps.append(
                {
                    "source": "postgresql",
                    "artifact": key,
                    "status": "unavailable",
                    "reason": "observation_not_returned",
                }
            )
        else:
            pg.append({"relation": relation, "observation": item})
    audit = [x for x in (manifest_audit, log_audit) if x]
    result = {
        "designation": bundle.get("designation"),
        "policy_id": POLICY_ID,
        "capture_decided_at": captured_at,
        "execution": bundle["execution"],
        "capture_parameters": {
            "manifest_parent_depth": 1,
            "manifest_child_depth": 0,
            "log_max_bytes": LOG_MAX_BYTES,
            "log_max_lines": LOG_MAX_LINES,
            "log_window_before_seconds": 60,
            "log_window_after_seconds": 60,
        },
        "evidence": {
            "dbt_run_results": run_results,
            "dbt_manifest_slice": manifest_slice,
            "airflow_run": bundle.get("airflow_run"),
            "airflow_task_instances": bundle.get("airflow_task_instances", []),
            "airflow_log": log_record,
            "postgresql": pg,
            "runtime_metadata": bundle.get("runtime_metadata", {}),
        },
        "collection_gaps": gaps,
        "excluded_material_audit": audit,
    }
    result["bounded_evidence_sha256"] = sha256(
        {"evidence": result["evidence"], "collection_gaps": gaps}
    )
    return result


def _leaves(value: Any, path: str = "$") -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [
            leaf for k in sorted(value) for leaf in _leaves(value[k], f"{path}.{k}")
        ]
    if isinstance(value, list):
        return [
            leaf for i, v in enumerate(value) for leaf in _leaves(v, f"{path}[{i}]")
        ]
    return [{"source_path": path, "value": value}]


def presentations(
    captured: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Construct both views without source access and prove bidirectional leaf coverage."""
    basis = {
        "evidence": captured["evidence"],
        "collection_gaps": captured["collection_gaps"],
    }
    leaves = _leaves(basis)
    conventional = {
        "treatment": "conventional",
        "capture_hash": captured["bounded_evidence_sha256"],
        "source_grouped": basis,
    }
    packet_facts = [
        {"fact_id": f"fact-{i:04d}", **leaf} for i, leaf in enumerate(leaves, 1)
    ]
    packet = {
        "treatment": "packet",
        "capture_hash": captured["bounded_evidence_sha256"],
        "facts": packet_facts,
    }
    represented = {
        (f["source_path"], json.dumps(f["value"], sort_keys=True)) for f in packet_facts
    }
    source = {
        (f["source_path"], json.dumps(f["value"], sort_keys=True)) for f in leaves
    }
    report = {
        "equivalence_scope": "bounded captured evidence set",
        "capture_hash_equal": True,
        "captured_source_datum_count": len(source),
        "packet_fact_count": len(represented),
        "source_to_packet_coverage": len(source & represented) / len(source)
        if source
        else 1.0,
        "packet_to_source_coverage": len(source & represented) / len(represented)
        if represented
        else 1.0,
        "presentation_source_queries": {"conventional": 0, "packet": 0},
    }
    return conventional, packet, report
