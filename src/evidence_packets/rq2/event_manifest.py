from __future__ import annotations

import json
import statistics
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from evidence_packets.rq1.canonical import SourceArtifact
from evidence_packets.util import canonical_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[3]
RUNS = ROOT / "research/rq1/study/runs"
RULE_ID = "DBT-NEXT-DISJOINT-v1"
ARTIFACT_IDS = ("dbt-manifest", "dbt-run_results")


@dataclass(frozen=True)
class BundleCandidate:
    capture_path: str
    capture_id: str
    implementation_id: str
    repetition: int
    invocation_id: str
    invocation_started_at: str
    bundle_time: str
    project_id: str
    project_name: str
    adapter_type: str
    dbt_version: str
    project_dir: str
    profiles_dir: str
    selected_resources: tuple[str, ...]
    artifact_identities: tuple[dict[str, str], ...]
    inventory_sha256: str


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _hash_artifact(artifact: SourceArtifact) -> str:
    return sha256_bytes(canonical_json(asdict(artifact)))


def _inventory_hash(artifacts: tuple[SourceArtifact, ...]) -> str:
    rows = [
        {
            "artifact_id": item.artifact_id,
            "source": item.source,
            "native_name": item.native_name,
            "media_type": item.media_type,
            "captured_at": item.captured_at,
            "artifact_sha256": _hash_artifact(item),
        }
        for item in artifacts
    ]
    return sha256_bytes(canonical_json(rows))


def _candidate(capture: Path) -> BundleCandidate | None:
    artifacts = tuple(SourceArtifact(**item) for item in _load(capture / "source-artifacts.json"))
    bundle = {item.artifact_id: item for item in artifacts if item.artifact_id in ARTIFACT_IDS}
    if set(bundle) != set(ARTIFACT_IDS):
        return None
    manifest, run_results = bundle["dbt-manifest"], bundle["dbt-run_results"]
    manifest_meta, results_meta = manifest.content["metadata"], run_results.content["metadata"]
    invocation_ids = {manifest_meta.get("invocation_id"), results_meta.get("invocation_id")}
    starts = {manifest_meta.get("invocation_started_at"), results_meta.get("invocation_started_at")}
    versions = {manifest_meta.get("dbt_version"), results_meta.get("dbt_version")}
    if None in invocation_ids or len(invocation_ids) != 1:
        raise ValueError(f"incoherent invocation IDs: {capture}")
    if None in starts or len(starts) != 1:
        raise ValueError(f"incoherent invocation start times: {capture}")
    if None in versions or len(versions) != 1:
        raise ValueError(f"incoherent dbt versions: {capture}")
    for artifact in bundle.values():
        datetime.fromisoformat(artifact.captured_at)
    args = run_results.content.get("args", {})
    reproduction = _load(capture / "reproducibility.json")
    inventory = _load(capture / "factual-inventory.json")
    if reproduction.get("excluded_from_study") is not False:
        raise ValueError(f"capture is not genuine primary corpus evidence: {capture}")
    return BundleCandidate(
        capture_path=str(capture.relative_to(ROOT)),
        capture_id=inventory["experiment_run_id"],
        implementation_id=capture.parent.name,
        repetition=int(capture.name.removeprefix("run-")),
        invocation_id=next(iter(invocation_ids)),
        invocation_started_at=next(iter(starts)),
        bundle_time=max(manifest.captured_at, run_results.captured_at),
        project_id=manifest_meta.get("project_id", ""),
        project_name=manifest_meta.get("project_name", ""),
        adapter_type=manifest_meta.get("adapter_type", ""),
        dbt_version=next(iter(versions)),
        project_dir=args.get("project_dir", ""),
        profiles_dir=args.get("profiles_dir", ""),
        selected_resources=tuple(args.get("select", ())),
        artifact_identities=tuple(
            {
                "artifact_id": item.artifact_id,
                "native_name": item.native_name,
                "source": item.source,
                "media_type": item.media_type,
                "captured_at": item.captured_at,
                "artifact_sha256": _hash_artifact(item),
            }
            for item in (manifest, run_results)
        ),
        inventory_sha256=_inventory_hash(artifacts),
    )


def select_disjoint(candidates: tuple[BundleCandidate, ...]) -> tuple[tuple[BundleCandidate, BundleCandidate], ...]:
    invocation_ids = [item.invocation_id for item in candidates]
    if len(set(invocation_ids)) != len(invocation_ids):
        raise ValueError("duplicate dbt invocation ID")
    times = [item.bundle_time for item in candidates]
    if len(set(times)) != len(times):
        raise ValueError("ambiguous duplicate bundle time")
    role_fields = (
        "project_id",
        "project_name",
        "adapter_type",
        "dbt_version",
        "project_dir",
        "profiles_dir",
        "selected_resources",
    )
    for field in role_fields:
        if len({getattr(item, field) for item in candidates}) != 1:
            raise ValueError(f"logical dbt artifact role differs: {field}")
    ordered = sorted(candidates, key=lambda item: item.bundle_time)
    return tuple((ordered[index], ordered[index + 1]) for index in range(0, len(ordered) - 1, 2))


def build_manifest() -> dict[str, Any]:
    candidates = tuple(
        candidate
        for capture in sorted(RUNS.glob("impl-*/run-*"))
        if (candidate := _candidate(capture)) is not None
    )
    pairs = select_disjoint(candidates)
    used = [item.capture_id for pair in pairs for item in pair]
    if len(set(used)) != len(used):
        raise ValueError("capture reused across replacement events")
    events = []
    gaps = []
    for ordinal, (t0, tn) in enumerate(pairs):
        t0_time = datetime.fromisoformat(t0.bundle_time)
        tn_time = datetime.fromisoformat(tn.bundle_time)
        if tn_time <= t0_time:
            raise ValueError("Tn is not strictly later than T0")
        gap_seconds = (tn_time - t0_time).total_seconds()
        gaps.append(gap_seconds)
        events.append({
            "event_id": f"dbt-replacement-event-{ordinal + 1:03d}",
            "ordinal": ordinal,
            "mechanism": "atomic-dbt-target-bundle-replacement",
            "degradation_category": "replacement",
            "grounding_level": "B",
            "t0": asdict(t0),
            "tn": asdict(tn),
            "t0_to_tn_gap_seconds": gap_seconds,
            "manipulation": {
                "changed_artifacts": list(ARTIFACT_IDS),
                "unchanged_artifacts": ["airflow-log", "airflow-state", "postgres-probe"],
                "application": "replace both dbt target artifacts atomically; preserve every unrelated T0 artifact envelope and byte content",
                "renderer_identity": "evidence_packets.rq1.presentations.build_packet",
                "schema_identity": "rq1-view-v0.4.0",
            },
        })
    batch_times: dict[str, list[datetime]] = {}
    for candidate in candidates:
        parsed = datetime.fromisoformat(candidate.bundle_time)
        batch_times.setdefault(parsed.date().isoformat(), []).append(parsed)
    capture_batches = {
        day: {
            "source_captures": len(values),
            "span_seconds": (max(values) - min(values)).total_seconds(),
        }
        for day, values in sorted(batch_times.items())
    }
    result = {
        "schema_version": "rq2-dbt-event-manifest-v0.1.0",
        "status": "DRAFT_NOT_FROZEN_NO_PRIMARY_EXECUTION_AUTHORIZED",
        "selection_rule": RULE_ID,
        "selection_inputs": "research/rq1/study/runs/impl-*/run-*/source-artifacts.json",
        "selection_is_treatment_blind": True,
        "eligible_complete_bundles": len(candidates),
        "events": events,
        "event_count": len(events),
        "unique_source_captures": len(set(used)),
        "unique_t0_captures": len({left.capture_id for left, _ in pairs}),
        "unique_tn_captures": len({right.capture_id for _, right in pairs}),
        "unique_invocation_ids": len({item.invocation_id for pair in pairs for item in pair}),
        "ambiguous_order_ties": 0,
        "unused_eligible_bundles": len(candidates) - len(used),
        "scope": "one reference stack, one dbt project, one controlled experimental corpus",
        "temporal_scope": {
            "minimum_gap_seconds": min(gaps),
            "median_gap_seconds": statistics.median(gaps),
            "maximum_gap_seconds": max(gaps),
            "events_under_180_seconds": sum(value < 180 for value in gaps),
            "events_total": len(gaps),
            "capture_batches": capture_batches,
            "cross_batch_events": sum(
                left.bundle_time[:10] != right.bundle_time[:10] for left, right in pairs
            ),
            "claim_limit": "source-native artifact replacement, predominantly within minutes; not long-delay decay or retention",
        },
    }
    result["manifest_sha256"] = sha256_bytes(canonical_json(result))
    return result


def write_manifest(path: Path, replace_existing: bool = False) -> None:
    if path.exists() and not replace_existing:
        raise FileExistsError(f"refusing to overwrite event manifest: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_manifest(), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--replace-existing", action="store_true")
    args = parser.parse_args()
    write_manifest(args.output, args.replace_existing)
