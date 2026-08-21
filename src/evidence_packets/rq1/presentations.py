from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .canonical import CanonicalEvidenceSet


@dataclass(frozen=True)
class ConventionalPresentation:
    schema_version: str
    materials: tuple[dict[str, Any], ...]
    capture_notices: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class PacketPresentation:
    schema_version: str
    materials: tuple[dict[str, Any], ...]
    capture_notices: tuple[dict[str, Any], ...]
    relationships: tuple[dict[str, Any], ...]
    organization: dict[str, Any]


RawPresentation = ConventionalPresentation
EvidencePacketPresentation = PacketPresentation


def build_conventional(canonical: CanonicalEvidenceSet) -> ConventionalPresentation:
    rows = tuple(
        {
            "source": x.source,
            "media_type": x.media_type,
            "captured_at": x.captured_at,
            "native_name": x.native_name,
            "content": x.content,
        }
        for x in canonical.source_artifacts
    )
    return ConventionalPresentation("rq1-view-v0.3.0", rows, canonical.capture_notices)


def build_packet(canonical: CanonicalEvidenceSet) -> PacketPresentation:
    artifacts = {x.artifact_id: x for x in canonical.source_artifacts}
    artifact_refs = {
        item.artifact_id: f"source-{index:04d}"
        for index, item in enumerate(canonical.source_artifacts)
    }
    rows = tuple(
        {
            "artifact_ref": artifact_refs[x.artifact_id],
            "source": artifacts[x.artifact_id].source,
            "media_type": artifacts[x.artifact_id].media_type,
            "captured_at": artifacts[x.artifact_id].captured_at,
            "native_name": artifacts[x.artifact_id].native_name,
            "pointer": x.pointer,
            "value": x.semantic_value,
        }
        for x in canonical.factual_inventory
    )
    relationships = tuple(
        {
            "rule": x.rule,
            "value": x.value,
            "members": tuple(
                _public_fact(canonical, fact_id) for fact_id in x.fact_ids
            ),
        }
        for x in canonical.correlation_derivations
    )
    organization = {
        "scope": "single execution",
        "sources": sorted({x.source for x in canonical.source_artifacts}),
    }
    return PacketPresentation(
        "rq1-view-v0.3.0", rows, canonical.capture_notices, relationships, organization
    )


def _public_fact(canonical: CanonicalEvidenceSet, fact_id: str) -> dict[str, str]:
    fact = next(x for x in canonical.factual_inventory if x.fact_id == fact_id)
    artifact = next(
        x for x in canonical.source_artifacts if x.artifact_id == fact.artifact_id
    )
    artifact_index = next(
        index
        for index, item in enumerate(canonical.source_artifacts)
        if item.artifact_id == fact.artifact_id
    )
    return {
        "artifact_ref": f"source-{artifact_index:04d}",
        "source": artifact.source,
        "captured_at": artifact.captured_at,
        "native_name": artifact.native_name,
        "pointer": fact.pointer,
    }


build_raw = build_conventional
