from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from evidence_packets.rq1.canonical import CanonicalEvidenceSet, SourceArtifact
from evidence_packets.rq1.presentations import build_packet
from evidence_packets.util import canonical_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[3]
RUNS = ROOT / "research/rq1/study/runs"
PLAN = ROOT / "research/rq1/study/STUDY_PLAN.json"
AUDIT = ROOT / "research/rq1/audits/2026-08-26-unit-01-freeze-reconciliation/RECONCILIATION_NOTE.md"
MODEL_PATH = "research/rq1/reference/models/unit_01.sql"
T0_SQL = "select operations_source.unit_retry() as id\n"
TN_SQL = "select id, value from operations_source.unit_input\n"
RENDERER_ID = "evidence_packets.rq1.presentations.build_packet"
SCHEMA_ID = "rq1-view-v0.4.0"


@dataclass(frozen=True)
class ArtifactIdentity:
    artifact_id: str
    source_path: str
    source_native_id: str
    content_sha256: str


@dataclass(frozen=True)
class DegradationFixture:
    fixture_id: str
    capture_id: str
    source_class: Literal["dbt-target-bundle", "source-model-sql"]
    mechanism: Literal["atomic-dbt-target-bundle-replacement", "bounded-unit-01-sql-substitution"]
    category: Literal["replacement", "drift"]
    grounding_level: Literal["A", "B"]
    grounding_reference: str
    t0_capture_path: str
    tn_capture_path: str | None
    t0_sources: tuple[ArtifactIdentity, ...]
    tn_sources: tuple[ArtifactIdentity, ...]
    expected_changed_artifacts: tuple[str, ...]
    expected_unchanged_artifacts: tuple[str, ...]
    renderer_identity: str = RENDERER_ID
    schema_identity: str = SCHEMA_ID
    notes: str = ""

    @property
    def t0_capture_path_as_path(self) -> Path:
        return ROOT / self.t0_capture_path


def _load_artifacts(path: Path) -> tuple[SourceArtifact, ...]:
    return tuple(SourceArtifact(**item) for item in json.loads(path.read_text()))


def _content_hash(artifact: SourceArtifact) -> str:
    return sha256_bytes(canonical_json(artifact.content))


def _artifact_identity(artifact: SourceArtifact, source_path: Path) -> ArtifactIdentity:
    native_id = artifact.native_name
    if artifact.artifact_id in {"dbt-manifest", "dbt-run_results"}:
        native_id = artifact.content.get("metadata", {}).get("invocation_id") or native_id
    return ArtifactIdentity(
        artifact.artifact_id,
        str(source_path.relative_to(ROOT)),
        native_id,
        _content_hash(artifact),
    )


def _inventory(artifacts: tuple[SourceArtifact, ...]) -> dict[str, Any]:
    rows = [
        {
            "artifact_id": item.artifact_id,
            "source": item.source,
            "native_name": item.native_name,
            "media_type": item.media_type,
            "captured_at": item.captured_at,
            "content_sha256": _content_hash(item),
            "artifact_sha256": sha256_bytes(canonical_json(asdict(item))),
        }
        for item in artifacts
    ]
    return {
        "count": len(rows),
        "artifact_ids": [item["artifact_id"] for item in rows],
        "artifacts": rows,
        "path_aware_sha256": sha256_bytes(canonical_json(rows)),
    }


def _render(artifacts: tuple[SourceArtifact, ...], run_id: str) -> tuple[dict[str, Any], str]:
    collected_at = max(item.captured_at for item in artifacts)
    inventory = CanonicalEvidenceSet.from_artifacts(
        run_id, collected_at, "rq2-fixture-validator-v0.1.0", artifacts
    )
    rendered = asdict(build_packet(inventory))
    if rendered["schema_version"] != SCHEMA_ID:
        raise ValueError("renderer schema identity changed")
    return rendered, sha256_bytes(canonical_json(rendered))


def _dbt_bundle(artifacts: tuple[SourceArtifact, ...]) -> dict[str, SourceArtifact]:
    result = {
        item.artifact_id: item
        for item in artifacts
        if item.artifact_id in {"dbt-manifest", "dbt-run_results"}
    }
    if result and set(result) != {"dbt-manifest", "dbt-run_results"}:
        raise ValueError("dbt target bundle is partial and cannot be replaced atomically")
    if result:
        invocation_ids = {
            item.content.get("metadata", {}).get("invocation_id") for item in result.values()
        }
        if None in invocation_ids or len(invocation_ids) != 1:
            raise ValueError("dbt target bundle mixes invocation identities")
    return result


def apply_fixture(
    fixture: DegradationFixture, t0: tuple[SourceArtifact, ...]
) -> tuple[SourceArtifact, ...]:
    """Return a derived reconstruction state; never mutate the supplied T0 artifacts."""
    output = list(copy.deepcopy(t0))
    if fixture.mechanism == "atomic-dbt-target-bundle-replacement":
        current = _dbt_bundle(tuple(output))
        if not current:  # never produced at T0: preserve that state as an explicit no-op
            return tuple(output)
        if fixture.tn_capture_path is None:
            raise ValueError("dbt replacement requires a Tn capture")
        later = _dbt_bundle(_load_artifacts(ROOT / fixture.tn_capture_path / "source-artifacts.json"))
        if set(later) != {"dbt-manifest", "dbt-run_results"}:
            raise ValueError("Tn capture lacks a coherent dbt target bundle")
        output = [later.get(item.artifact_id, item) for item in output]
    elif fixture.mechanism == "bounded-unit-01-sql-substitution":
        matches = [i for i, item in enumerate(output) if item.artifact_id == "source-model-unit-01-sql"]
        if not matches:
            return tuple(output)
        if len(matches) != 1 or output[matches[0]].content != T0_SQL:
            raise ValueError("SQL fixture is not the audited T0 revision")
        old = output[matches[0]]
        output[matches[0]] = SourceArtifact(
            old.artifact_id, old.source, old.media_type, old.captured_at, old.native_name, TN_SQL
        )
    else:  # pragma: no cover - closed dataclass literals plus runtime defense
        raise ValueError(f"unsupported fixture mechanism: {fixture.mechanism}")
    return tuple(output)


def _sql_artifact(captured_at: str) -> SourceArtifact:
    return SourceArtifact(
        "source-model-unit-01-sql", "git-working-tree", "text/sql", captured_at, MODEL_PATH, T0_SQL
    )


def select_fixtures() -> tuple[DegradationFixture, ...]:
    """Select validation-only examples, never the disjoint primary event corpus.

    The two dbt examples intentionally form a rolling overlap to exercise repeated
    application mechanics. Only event_manifest.DBT-NEXT-DISJOINT-v1 may construct the
    primary corpus.
    """
    complete: list[tuple[str, Path, tuple[SourceArtifact, ...]]] = []
    for source_path in RUNS.glob("impl-*/run-*/source-artifacts.json"):
        artifacts = _load_artifacts(source_path)
        present = {
            item.artifact_id
            for item in artifacts
            if item.artifact_id in {"dbt-manifest", "dbt-run_results"}
        }
        if present == {"dbt-manifest", "dbt-run_results"}:
            _dbt_bundle(artifacts)  # assert the two files carry one invocation identity
            complete.append((max(item.captured_at for item in artifacts), source_path.parent, artifacts))
    complete.sort(key=lambda item: (item[0], str(item[1])))
    fixtures: list[DegradationFixture] = []
    for index in range(2):
        _, t0_path, t0_artifacts = complete[index]
        _, tn_path, tn_artifacts = complete[index + 1]
        t0_bundle, tn_bundle = _dbt_bundle(t0_artifacts), _dbt_bundle(tn_artifacts)
        unchanged = tuple(item.artifact_id for item in t0_artifacts if item.artifact_id not in t0_bundle)
        experiment_run_id = json.loads((t0_path / "factual-inventory.json").read_text())["experiment_run_id"]
        fixtures.append(DegradationFixture(
            fixture_id=f"dbt-replacement-{index + 1:02d}",
            capture_id=experiment_run_id,
            source_class="dbt-target-bundle",
            mechanism="atomic-dbt-target-bundle-replacement",
            category="replacement",
            grounding_level="B",
            grounding_reference="research/rq1/study/runs/*/run-*/source-artifacts.json",
            t0_capture_path=str(t0_path.relative_to(ROOT)),
            tn_capture_path=str(tn_path.relative_to(ROOT)),
            t0_sources=tuple(_artifact_identity(t0_bundle[key], t0_path / "source-artifacts.json") for key in sorted(t0_bundle)),
            tn_sources=tuple(_artifact_identity(tn_bundle[key], tn_path / "source-artifacts.json") for key in sorted(tn_bundle)),
            expected_changed_artifacts=("dbt-manifest", "dbt-run_results"),
            expected_unchanged_artifacts=unchanged,
            notes="Earliest complete bundles paired with the next complete capture by source capture time.",
        ))
    plan = json.loads(PLAN.read_text())["plans"]
    sql_plans = [item for item in plan if item["implementation_id"] == "impl-010"][:2]
    for index, item in enumerate(sql_plans):
        t0_path = RUNS / item["implementation_id"] / f"run-{item['repetition'] + 1}"
        artifacts = _load_artifacts(t0_path / "source-artifacts.json")
        source = _sql_artifact(max(x.captured_at for x in artifacts))
        fixtures.append(DegradationFixture(
            fixture_id=f"unit-01-sql-drift-{index + 1:02d}",
            capture_id=item["experiment_run_id"],
            source_class="source-model-sql",
            mechanism="bounded-unit-01-sql-substitution",
            category="drift",
            grounding_level="A",
            grounding_reference=str(AUDIT.relative_to(ROOT)),
            t0_capture_path=str(t0_path.relative_to(ROOT)),
            tn_capture_path=None,
            t0_sources=(_artifact_identity(source, ROOT / MODEL_PATH),),
            tn_sources=(ArtifactIdentity(source.artifact_id, MODEL_PATH, "audited-later-working-copy", sha256_bytes(canonical_json(TN_SQL))),),
            expected_changed_artifacts=(source.artifact_id,),
            expected_unchanged_artifacts=tuple(item.artifact_id for item in artifacts),
            notes="First two impl-010 captures in frozen study-plan order; selection does not inspect diagnoses.",
        ))
    return tuple(fixtures)


def validate_fixture(fixture: DegradationFixture) -> dict[str, Any]:
    base = _load_artifacts(ROOT / fixture.t0_capture_path / "source-artifacts.json")
    if fixture.mechanism == "bounded-unit-01-sql-substitution":
        base = base + (_sql_artifact(max(item.captured_at for item in base)),)
    t0_left, t0_right = copy.deepcopy(base), copy.deepcopy(base)
    t0_inventory = _inventory(base)
    if _inventory(t0_left) != _inventory(t0_right):
        raise ValueError("T0 arms are not equivalent")
    durable = t0_left
    reconstruction = apply_fixture(fixture, t0_right)
    replay = apply_fixture(fixture, copy.deepcopy(base))
    durable_inventory = _inventory(durable)
    reconstruction_inventory = _inventory(reconstruction)
    replay_inventory = _inventory(replay)
    before = {item["artifact_id"]: item["artifact_sha256"] for item in t0_inventory["artifacts"]}
    after = {item["artifact_id"]: item["artifact_sha256"] for item in reconstruction_inventory["artifacts"]}
    if set(before) != set(after):
        raise ValueError("reconstruction added or removed an artifact")
    changed = tuple(sorted(key for key in before if before[key] != after[key]))
    unchanged = tuple(sorted(key for key in before if before[key] == after[key]))
    if changed != tuple(sorted(fixture.expected_changed_artifacts)):
        raise ValueError(f"unexpected changed artifacts: {changed}")
    if unchanged != tuple(sorted(fixture.expected_unchanged_artifacts)):
        raise ValueError(f"unexpected unchanged artifacts: {unchanged}")
    if durable_inventory != t0_inventory:
        raise ValueError("durable arm changed from T0")
    if replay_inventory != reconstruction_inventory:
        raise ValueError("fixture replay is nondeterministic")
    durable_render, durable_render_hash = _render(durable, fixture.capture_id)
    reconstruction_render, reconstruction_render_hash = _render(reconstruction, fixture.capture_id)
    forbidden_wrapper_keys = {"fixture_id", "mechanism", "category", "grounding_level", "expected_diagnosis", "scenario_class"}
    serialized = json.dumps([durable_render, reconstruction_render], sort_keys=True)
    ground_truth_isolated = all(f'"{key}"' not in serialized for key in forbidden_wrapper_keys)
    if not ground_truth_isolated:
        raise ValueError("fixture or ground-truth metadata leaked into diagnostic input")
    return {
        "schema_version": "rq2-fixture-validation-v0.1.0",
        "fixture": asdict(fixture),
        "selection_basis": "source availability/time or frozen plan order only; no diagnostic results consulted",
        "t0": t0_inventory,
        "durable_arm": {**durable_inventory, "diagnostic_input_sha256": durable_render_hash},
        "reconstruction_arm": {**reconstruction_inventory, "diagnostic_input_sha256": reconstruction_render_hash},
        "diff": {"changed_artifacts": list(changed), "unchanged_artifacts": list(unchanged), "unchanged_artifact_count": len(unchanged)},
        "deterministic_replay": {"reconstruction_sha256": replay_inventory["path_aware_sha256"], "matches": True},
        "t0_equivalence": True,
        "durable_equals_t0": True,
        "representation_symmetry": {"valid": True, "renderer_identity": RENDERER_ID, "schema_identity": SCHEMA_ID},
        "ground_truth_isolation": {"valid": ground_truth_isolated, "fixture_metadata_model_facing": False},
        "valid": True,
    }


def validate_all() -> dict[str, Any]:
    records = [validate_fixture(item) for item in select_fixtures()]
    return {
        "schema_version": "rq2-fixture-validation-set-v0.1.0",
        "fixture_count": len(records),
        "mechanisms": sorted({item["fixture"]["mechanism"] for item in records}),
        "all_valid": all(item["valid"] for item in records),
        "records": records,
    }


def write_records(output: Path) -> None:
    result = validate_all()
    output.mkdir(parents=True, exist_ok=False)
    for record in result["records"]:
        (output / f"{record['fixture']['fixture_id']}.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    (output / "VALIDATION_SET.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    lines = ["# RQ2 fixture validation", "", "Status: **DESIGN VALIDATION — NOT AN RQ2 EXECUTION**", "", "| Fixture | Mechanism | Changed | Unchanged | T0 equal | Replay | Same representation | Valid |", "|---|---|---|---:|---|---|---|---|"]
    for record in result["records"]:
        lines.append(f"| `{record['fixture']['fixture_id']}` | {record['fixture']['mechanism']} | {', '.join(record['diff']['changed_artifacts'])} | {record['diff']['unchanged_artifact_count']} | PASS | PASS | PASS | PASS |")
    lines += ["", "No model inference was executed. Fixture metadata and ground truth are not model-facing.", ""]
    (output / "SUMMARY.md").write_text("\n".join(lines))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_records(args.output)
