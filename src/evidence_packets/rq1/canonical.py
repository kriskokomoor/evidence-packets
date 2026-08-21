from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from evidence_packets.util import canonical_json, sha256_bytes


@dataclass(frozen=True)
class SourceArtifact:
    """Source-native capture with no synthesized cross-source semantics."""

    artifact_id: str
    source: str
    media_type: str
    captured_at: str
    native_name: str
    content: Any

    def __post_init__(self) -> None:
        datetime.fromisoformat(self.captured_at)


@dataclass(frozen=True)
class FactualRecord:
    """Private bookkeeping; never copied automatically to diagnostic input."""

    fact_id: str
    artifact_id: str
    pointer: str
    semantic_value: Any


FACTUAL_DECOMPOSITION_VERSION = "json-pointer-leaves-v0.3.0"


def decompose_artifact(artifact: SourceArtifact) -> tuple[FactualRecord, ...]:
    """Deterministically retain every JSON leaf; empty containers are visible leaves."""
    if artifact.media_type not in {"application/json", "application/yaml"}:
        return (
            FactualRecord(
                f"{artifact.artifact_id}:root",
                artifact.artifact_id,
                "",
                artifact.content,
            ),
        )
    leaves: list[tuple[str, Any]] = []

    def walk(value: Any, pointer: str) -> None:
        if isinstance(value, dict) and value:
            for key in sorted(value):
                escaped = str(key).replace("~", "~0").replace("/", "~1")
                walk(value[key], f"{pointer}/{escaped}")
        elif isinstance(value, list) and value:
            for index, item in enumerate(value):
                walk(item, f"{pointer}/{index}")
        else:
            leaves.append((pointer, value))

    walk(artifact.content, "")
    return tuple(
        FactualRecord(
            f"{artifact.artifact_id}:{index:06d}", artifact.artifact_id, pointer, value
        )
        for index, (pointer, value) in enumerate(leaves)
    )


def decompose_artifacts(
    artifacts: Iterable[SourceArtifact],
) -> tuple[FactualRecord, ...]:
    return tuple(
        fact for artifact in artifacts for fact in decompose_artifact(artifact)
    )


@dataclass(frozen=True)
class CorrelationDerivation:
    relationship_id: str
    fact_ids: tuple[str, ...]
    rule: str
    value: str


@dataclass(frozen=True)
class CanonicalEvidenceSet:
    schema_version: str
    experiment_run_id: str
    collected_at: str
    collector_version: str
    source_artifacts: tuple[SourceArtifact, ...]
    factual_inventory: tuple[FactualRecord, ...]
    correlation_derivations: tuple[CorrelationDerivation, ...] = ()
    capture_notices: tuple[dict[str, Any], ...] = ()

    def __post_init__(self) -> None:
        if len(self.experiment_run_id) != 32:
            raise ValueError("experiment run ID must be opaque 128-bit hexadecimal")
        int(self.experiment_run_id, 16)
        artifact_ids = {x.artifact_id for x in self.source_artifacts}
        fact_ids = {x.fact_id for x in self.factual_inventory}
        if len(artifact_ids) != len(self.source_artifacts) or len(fact_ids) != len(
            self.factual_inventory
        ):
            raise ValueError("bookkeeping IDs must be unique")
        if any(x.artifact_id not in artifact_ids for x in self.factual_inventory):
            raise ValueError("facts must trace to captured artifacts")

    @property
    def private_inventory_hash(self) -> str:
        return sha256_bytes(canonical_json(self.to_dict()))

    @classmethod
    def create(
        cls,
        run_id: str,
        collected_at: str,
        collector_version: str,
        artifacts: Iterable[SourceArtifact],
        facts: Iterable[FactualRecord],
        correlations: Iterable[CorrelationDerivation] = (),
        notices: Iterable[dict[str, Any]] = (),
    ) -> CanonicalEvidenceSet:
        return cls(
            "rq1-factual-inventory-v0.3.0",
            run_id,
            collected_at,
            collector_version,
            tuple(artifacts),
            tuple(facts),
            tuple(correlations),
            tuple(notices),
        )

    @classmethod
    def from_artifacts(
        cls,
        run_id: str,
        collected_at: str,
        collector_version: str,
        artifacts: Iterable[SourceArtifact],
        correlations: Iterable[CorrelationDerivation] = (),
        notices: Iterable[dict[str, Any]] = (),
    ) -> CanonicalEvidenceSet:
        artifact_rows = tuple(artifacts)
        return cls.create(
            run_id,
            collected_at,
            collector_version,
            artifact_rows,
            decompose_artifacts(artifact_rows),
            correlations,
            notices,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def persist(self, root: Path) -> Path:
        target = root / self.experiment_run_id / "factual-inventory.json"
        target.parent.mkdir(parents=True, exist_ok=False)
        target.write_text(json.dumps(self.to_dict(), indent=2, sort_keys=True) + "\n")
        return target
