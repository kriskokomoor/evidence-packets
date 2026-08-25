#!/usr/bin/env python3
"""Prospectively specified RQ1 Local v0.2 capture, views, grading, and audits."""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from pathlib import Path
from typing import Any

MARK = "LOCAL RQ1 V0.2 QUALIFICATION — NOT RQ1 STUDY DATA"
CAPTURE_VERSION = "rq1-local-capture-v0.2-remediation-1"
SERIALIZER_VERSION = "rq1-local-compact-json-v0.2-remediation-1"
RELATIONSHIP_VERSION = "rq1-local-relationships-v0.2"
MAX_UPSTREAM_DEPTH = 8
MAX_MANIFEST_NODES = 64

OUTCOMES = {
    "nominal-execution",
    "airflow-task-failure",
    "dbt-sql-execution-failure",
    "dbt-test-failure",
    "not-executed",
}
ROOT_CAUSES = {
    "none-identified",
    "invalid-sql",
    "missing-postgresql-relation",
    "database-unavailable",
    "source-schema-incompatibility",
    "source-data-null-anomaly",
    "source-data-uniqueness-anomaly",
    "orchestration-preflight-stop",
    "execution-time-limit",
    "transient-failure-recovered",
    "numeric-computation-error",
    "permission-denied",
}


def canonical(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    ).encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def node(manifest, uid):
    for section in ("nodes", "sources", "exposures", "metrics", "semantic_models"):
        if uid in manifest.get(section, {}):
            return manifest[section][uid]
    return None


def manifest_slice(
    manifest, run_results, *, max_depth=MAX_UPSTREAM_DEPTH, max_nodes=MAX_MANIFEST_NODES
):
    seeds = sorted(
        {r["unique_id"] for r in run_results.get("results", []) if r.get("unique_id")}
    )
    queue = deque((uid, 0) for uid in seeds)
    selected = {}
    visited = set()
    notices = []
    while queue:
        uid, depth = queue.popleft()
        if uid in visited:
            continue
        visited.add(uid)
        item = node(manifest, uid)
        if item is None:
            notices.append({"type": "manifest-node-unavailable", "unique_id": uid})
            continue
        if len(selected) >= max_nodes:
            notices.append(
                {
                    "type": "manifest-traversal-truncated",
                    "reason": "maximum_nodes",
                    "limit": max_nodes,
                    "next_unique_id": uid,
                }
            )
            break
        selected[uid] = item
        if item.get("resource_type") == "source":
            continue
        parents = sorted(item.get("depends_on", {}).get("nodes", []))
        if parents and depth >= max_depth:
            notices.append(
                {
                    "type": "manifest-traversal-truncated",
                    "reason": "maximum_depth",
                    "limit": max_depth,
                    "at_unique_id": uid,
                    "excluded_parent_count": len(parents),
                }
            )
            continue
        queue.extend((parent, depth + 1) for parent in parents)
    all_ids = set().union(
        *(
            set(manifest.get(s, {}))
            for s in ("nodes", "sources", "exposures", "metrics", "semantic_models")
        )
    )
    audit = {
        "original_bytes": len(canonical(manifest)),
        "content_sha256": digest(manifest),
        "seed_ids": seeds,
        "traversal": "breadth-first sorted upstream until source boundary",
        "cycle_handling": "visited unique_id set",
        "max_depth": max_depth,
        "max_nodes": max_nodes,
        "captured_nodes": len(selected),
        "excluded_nodes": len(all_ids - set(selected)),
        "notices": notices,
    }
    return {
        "metadata": manifest.get("metadata", {}),
        "executed_unique_ids": seeds,
        "entries": {k: selected[k] for k in sorted(selected)},
        "traversal_notices": notices,
    }, audit


def capture(bundle):
    gaps = []
    evidence = {}
    audit = {}
    execution = bundle.get("execution")
    if "execution" in bundle:
        evidence["execution"] = execution
    else:
        gaps.append(
            {
                "source": "runtime",
                "artifact": "execution-identity",
                "status": "unavailable",
                "reason": "not-observed",
            }
        )
    run_results = bundle.get("dbt_run_results")
    manifest = bundle.get("dbt_manifest")
    if "dbt_run_results" not in bundle:
        gaps.append(
            {
                "source": "dbt",
                "artifact": "run_results.json",
                "status": "unavailable",
                "reason": "not-produced",
            }
        )
    if "dbt_manifest" not in bundle:
        gaps.append(
            {
                "source": "dbt",
                "artifact": "manifest.json",
                "status": "unavailable",
                "reason": "not-produced",
            }
        )
    sliced = None
    if manifest is not None and run_results is not None:
        sliced, manifest_audit = manifest_slice(manifest, run_results)
        audit["manifest"] = manifest_audit
    refs = []
    for item in (sliced or {}).get("entries", {}).values():
        ident = item.get("identifier") or item.get("alias") or item.get("name")
        if item.get("schema") and ident:
            refs.append(
                (item.get("database", "") + "." + item["schema"] + "." + ident).strip(
                    "."
                )
            )
    pg = []
    observations = bundle.get("postgres_observations")
    if "postgres_observations" not in bundle:
        gaps.append(
            {
                "source": "postgresql",
                "artifact": "relation-observations",
                "status": "unavailable",
                "reason": "not-observed",
            }
        )
    for ref in sorted(set(refs)):
        if observations is not None and ref in observations:
            pg.append(
                {
                    "relation_ref": ref,
                    "observation": observations[ref],
                }
            )
        else:
            gaps.append(
                {
                    "source": "postgresql",
                    "artifact": ref,
                    "status": "unavailable",
                    "reason": "observation-not-returned",
                }
            )
    airflow = {}
    if "airflow_run" in bundle:
        airflow["dag_run"] = bundle["airflow_run"]
    else:
        gaps.append(
            {
                "source": "airflow",
                "artifact": "dag-run",
                "status": "unavailable",
                "reason": "not-observed",
            }
        )
    if "airflow_task_instances" in bundle:
        airflow["task_instances"] = bundle["airflow_task_instances"]
    else:
        gaps.append(
            {
                "source": "airflow",
                "artifact": "task-instances",
                "status": "unavailable",
                "reason": "not-observed",
            }
        )
    if "airflow_log" in bundle:
        rid = (execution or {}).get("run_id", "")
        matched = [x for x in bundle["airflow_log"].splitlines() if not rid or rid in x]
        kept = list(dict.fromkeys(matched[:200] + matched[-200:]))
        text = "\n".join(kept) + ("\n" if kept else "")
        airflow["task_log"] = {
            "run_id": rid,
            "max_lines": 400,
            "max_bytes": 32768,
            "original_bytes": len(bundle["airflow_log"].encode()),
            "matching_lines": len(matched),
            "captured_lines": len(kept),
            "log_truncated": len(kept) < len(matched) or len(text.encode()) > 32768,
            "content": text.encode()[:32768].decode(errors="replace"),
        }
    else:
        gaps.append(
            {
                "source": "airflow",
                "artifact": "task-log",
                "status": "unavailable",
                "reason": "not-produced",
            }
        )
    evidence["airflow"] = airflow
    dbt = {}
    if "dbt_run_results" in bundle:
        dbt["run_results"] = run_results
    if sliced is not None:
        dbt["manifest_slice"] = sliced
    evidence["dbt"] = dbt
    if "postgres_observations" in bundle:
        evidence["postgresql"] = {"observations": pg}
    if "runtime_metadata" in bundle:
        evidence["runtime"] = bundle["runtime_metadata"]
    else:
        gaps.append(
            {
                "source": "runtime",
                "artifact": "runtime-metadata",
                "status": "unavailable",
                "reason": "not-observed",
            }
        )
    result = {
        "designation": MARK,
        "capture_version": CAPTURE_VERSION,
        "capture_decided_at": "2026-08-25T00:00:00Z",
        "evidence": evidence,
        "capture_gaps": gaps,
        "capture_audit": audit,
    }
    result["canonical_evidence_sha256"] = digest(
        {"evidence": evidence, "capture_gaps": gaps}
    )
    return result


def esc(s):
    return str(s).replace("~", "~0").replace("/", "~1")


def leaves(value, path=""):
    if isinstance(value, dict):
        if not value:
            return [(path, {})]
        return [z for k in sorted(value) for z in leaves(value[k], path + "/" + esc(k))]
    if isinstance(value, list):
        if not value:
            return [(path, [])]
        return [z for i, v in enumerate(value) for z in leaves(v, path + f"/{i}")]
    return [(path, value)]


def derive_relationships(evidence, fact_index):
    relationships = []
    candidates = [
        ("run-identity", "/execution/run_id", "/airflow/dag_run/run_id"),
        (
            "dbt-invocation-correlation",
            "/execution/run_id",
            "/dbt/run_results/metadata/invocation_id",
        ),
    ]
    for rule, a, b in candidates:
        if a in fact_index and b in fact_index and fact_index[a] == fact_index[b]:
            relationships.append(
                {
                    "relationship_id": f"rel-{len(relationships) + 1:03d}",
                    "rule": rule,
                    "kind": "equal-captured-values",
                    "fact_refs": [a, b],
                    "value": fact_index[a],
                }
            )
    # Model identities are mechanically correlated through exact unique_id equality.
    result_paths = sorted(
        p
        for p in fact_index
        if re.fullmatch(r"/dbt/run_results/results/\d+/unique_id", p)
    )
    entry_paths = sorted(
        p
        for p in fact_index
        if p.startswith("/dbt/manifest_slice/entries/") and p.endswith("/unique_id")
    )
    for a in result_paths:
        for b in entry_paths:
            if fact_index[a] == fact_index[b]:
                relationships.append(
                    {
                        "relationship_id": f"rel-{len(relationships) + 1:03d}",
                        "rule": "dbt-node-identity",
                        "kind": "equal-captured-values",
                        "fact_refs": [a, b],
                        "value": fact_index[a],
                    }
                )
    return relationships


def presentations(captured):
    basis = {"evidence": captured["evidence"], "capture_gaps": captured["capture_gaps"]}
    conventional = {
        "canonical_evidence_sha256": captured["canonical_evidence_sha256"],
        "source_oriented_material": basis,
    }
    groups = []
    allfacts = {}
    materials = [
        (name, content) for name, content in sorted(basis["evidence"].items())
    ] + [("capture_gaps", basis["capture_gaps"])]
    for name, content in materials:
        facts = []
        for pointer, value in leaves(content):
            absolute = (
                "/capture_gaps" if name == "capture_gaps" else "/" + name
            ) + pointer
            facts.append({"pointer": pointer or "", "value": value})
            allfacts[absolute] = value
        groups.append(
            {
                "artifact_ref": name,
                "source": name,
                "provenance": {
                    "capture_version": CAPTURE_VERSION,
                    "canonical_prefix": "/" + name,
                },
                "facts": facts,
            }
        )
    relationships = derive_relationships(basis["evidence"], allfacts)
    truncations = (
        (basis["evidence"].get("dbt", {}).get("manifest_slice") or {}).get(
            "traversal_notices", []
        )
    ).copy()
    task_log = basis["evidence"].get("airflow", {}).get("task_log")
    if task_log and task_log.get("log_truncated"):
        truncations.append(task_log)
    packet = {
        "canonical_evidence_sha256": captured["canonical_evidence_sha256"],
        "execution_organization": {
            "run_id": (basis["evidence"].get("execution") or {}).get("run_id"),
            "captured_sources": sorted(
                k for k in basis["evidence"] if k != "execution"
            ),
        },
        "materials": groups,
        "relationships": relationships,
        "capture_state": {
            "gaps": basis["capture_gaps"],
            "truncations": truncations,
        },
    }
    reconstructed = {}
    for g in groups:
        prefix = g["provenance"]["canonical_prefix"]
        for f in g["facts"]:
            reconstructed[prefix + f["pointer"]] = f["value"]
    source = {p: v for p, v in leaves(basis)}
    # basis paths start /evidence; packet intentionally hoists that invariant prefix.
    normalized = {
        p.removeprefix("/evidence") if p.startswith("/evidence/") else p: v
        for p, v in source.items()
    }
    valid_rel = all(
        len(r["fact_refs"]) >= 2
        and all(
            ref in reconstructed and reconstructed[ref] == r["value"]
            for ref in r["fact_refs"]
        )
        for r in relationships
    )
    source_pairs = {(p, json.dumps(v, sort_keys=True)) for p, v in normalized.items()}
    packet_pairs = {
        (p, json.dumps(v, sort_keys=True)) for p, v in reconstructed.items()
    }
    eq = {
        "equivalence_scope": "bounded canonical evidence",
        "source_fact_count": len(normalized),
        "packet_fact_count": len(reconstructed),
        "source_to_packet_coverage": len(source_pairs & packet_pairs) / len(normalized),
        "packet_to_source_coverage": len(source_pairs & packet_pairs)
        / len(reconstructed),
        "relationship_count": len(relationships),
        "relationships_traceable": valid_rel,
        "presentation_source_queries": {"conventional": 0, "packet": 0},
    }
    return conventional, packet, eq


def grade(truth, output):
    return {
        "execution_outcome_correct": output.get("execution_outcome")
        == truth["execution_outcome"],
        "root_cause_correct": output.get("root_cause") == truth["root_cause"],
        "contract_correct": output.get("execution_outcome")
        == truth["execution_outcome"]
        and output.get("root_cause") == truth["root_cause"],
    }


def leakage_scan(paths, ontology=None):
    findings = []
    forbidden = tuple(
        "".join(parts)
        for parts in (
            ("case", "-01"),
            ("case", "-02"),
            ("case", "-03"),
            ("intended", "_condition"),
            ("ground", "_truth"),
            ("answer", "_key"),
        )
    )
    ontology_terms = (
        []
        if ontology is None
        else sorted(set(ontology.get("mapping", {})) | OUTCOMES | ROOT_CAUSES)
    )
    legitimate = []
    treatment_terms = (
        "competent-conventional",
        "evidence-packet",
        'presentation":"packet',
    )
    for path in paths:
        text = Path(path).read_text().lower()
        findings += [
            {"path": str(path), "term": term} for term in forbidden if term in text
        ]
        findings += [
            {"path": str(path), "term": term, "category": "explicit-treatment-label"}
            for term in treatment_terms
            if term in text
        ]
        for term in ontology_terms:
            if term.lower() in text:
                legitimate.append(
                    {
                        "path": str(path),
                        "term": term,
                        "classification": "source-native-or-contract-vocabulary; retained for audit",
                    }
                )
    return {
        "passed": not findings,
        "findings": findings,
        "legitimate_ontology_occurrences": legitimate,
        "rules": {
            "forbidden_metadata": list(forbidden),
            "ontology_vocabulary": ontology_terms,
            "treatment_labels": list(treatment_terms),
        },
    }
