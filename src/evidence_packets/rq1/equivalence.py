from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from evidence_packets.util import canonical_json

from .canonical import CanonicalEvidenceSet, decompose_artifacts
from .presentations import ConventionalPresentation, PacketPresentation

EQUIVALENCE_VERSION = "rq1-lossless-equivalence-v0.3.0"


@dataclass(frozen=True)
class DerivationRecord:
    presentation: str
    public_locator: str
    artifact_id: str
    fact_ids: tuple[str, ...]
    classification: str


@dataclass(frozen=True)
class EquivalenceResult:
    version: str
    valid: bool
    run_id: str
    conventional_complete: bool
    packet_factually_complete: bool
    packet_traceable: bool
    relationships_traceable: bool
    source_artifact_count: int
    source_datum_count: int
    packet_fact_count: int
    mapped_source_datums: int
    unmapped_source_datums: int
    duplicate_mappings: int
    untraceable_packet_facts: int
    derived_relationships: int
    source_to_packet_coverage: float
    packet_to_source_coverage: float
    derivations: tuple[DerivationRecord, ...]
    failures: tuple[str, ...]

    @property
    def canonical_count(self) -> int:
        return self.source_datum_count

    @property
    def conventional_count(self) -> int:
        return self.source_artifact_count

    @property
    def raw_count(self) -> int:
        return self.conventional_count

    @property
    def packet_count(self) -> int:
        return self.packet_fact_count


def verify_equivalence(
    canonical: CanonicalEvidenceSet,
    conventional: ConventionalPresentation,
    packet: PacketPresentation,
) -> EquivalenceResult:
    failures: list[str] = []
    derivations: list[DerivationRecord] = []
    artifacts = canonical.source_artifacts
    expected_artifacts = Counter(_artifact_key(x) for x in artifacts)
    actual_artifacts = Counter(_conventional_key(x) for x in conventional.materials)
    conventional_complete = actual_artifacts == expected_artifacts
    if not conventional_complete:
        failures.append(
            "conventional presentation does not preserve every source artifact"
        )

    expected_facts = decompose_artifacts(artifacts)
    inventory_keys = Counter(_inventory_key(x) for x in canonical.factual_inventory)
    source_keys = Counter(_inventory_key(x) for x in expected_facts)
    inventory_missing = source_keys - inventory_keys
    inventory_extra = inventory_keys - source_keys
    inventory_duplicates = sum((inventory_keys - Counter(source_keys.keys())).values())
    if inventory_missing:
        failures.append("factual inventory omits source-visible datums")
    if inventory_extra:
        failures.append("factual inventory contains untraceable datums")
    if inventory_duplicates:
        failures.append("factual inventory maps a source datum more than once")

    public_expected = Counter(
        _expected_public_key(canonical, x) for x in expected_facts
    )
    public_actual = Counter(_packet_key(group, fact) for group in packet.materials
                            for fact in group.get("facts", ()))
    packet_missing = public_expected - public_actual
    packet_extra = public_actual - public_expected
    duplicate_mappings = sum((public_actual - Counter(public_expected.keys())).values())
    unmapped = max(sum(packet_missing.values()), sum(inventory_missing.values()))
    untraceable = max(sum(packet_extra.values()), sum(inventory_extra.values()))
    duplicate_mappings = max(duplicate_mappings, inventory_duplicates)
    packet_complete = not packet_missing and not inventory_missing
    packet_traceable = (
        not packet_extra and not inventory_extra and not duplicate_mappings
    )
    if packet_missing:
        failures.append("packet omits source-visible datums")
    if packet_extra:
        failures.append("packet contains facts absent from source material")
    if duplicate_mappings:
        failures.append("packet maps a source datum more than once")

    fact_ids = {x.fact_id for x in canonical.factual_inventory}
    relationships_traceable = all(
        set(x.fact_ids) <= fact_ids for x in canonical.correlation_derivations
    )
    if not relationships_traceable:
        failures.append("derived relationship references an unmapped fact")
    expected_relationships = Counter(
        (x.rule, _stable(x.value), tuple(x.fact_ids))
        for x in canonical.correlation_derivations
    )
    actual_relationships = Counter(
        (
            x["rule"],
            _stable(x["value"]),
            _relationship_fact_ids(canonical, x["members"]),
        )
        for x in packet.relationships
    )
    if expected_relationships != actual_relationships:
        relationships_traceable = False
        failures.append("packet relationships differ from deterministic derivations")

    for index, artifact in enumerate(artifacts):
        ids = tuple(
            x.fact_id for x in expected_facts if x.artifact_id == artifact.artifact_id
        )
        derivations.append(
            DerivationRecord(
                "conventional",
                f"materials[{index}]",
                artifact.artifact_id,
                ids,
                "captured-artifact",
            )
        )
    fact_indexes: dict[str, int] = {}
    for fact in canonical.factual_inventory:
        fact_index = fact_indexes.get(fact.artifact_id, 0)
        fact_indexes[fact.artifact_id] = fact_index + 1
        artifact_index = next(
            index for index, item in enumerate(canonical.source_artifacts)
            if item.artifact_id == fact.artifact_id
        )
        derivations.append(
            DerivationRecord(
                "packet",
                f"materials[{artifact_index}].facts[{fact_index}]",
                fact.artifact_id,
                (fact.fact_id,),
                "lossless-normalized-datum",
            )
        )
    for index, relation in enumerate(canonical.correlation_derivations):
        derivations.append(
            DerivationRecord(
                "packet",
                f"relationships[{index}]",
                "multiple",
                relation.fact_ids,
                "derived-relationship",
            )
        )

    notices_equal = (
        conventional.capture_notices == canonical.capture_notices
        and packet.capture_notices == canonical.capture_notices
    )
    if not notices_equal:
        failures.append("capture notices differ")
    source_count = sum(source_keys.values())
    packet_count = sum(len(group.get("facts", ())) for group in packet.materials)
    mapped = max(0, source_count - unmapped)
    source_coverage = mapped / source_count if source_count else 1.0
    traceable_count = max(0, packet_count - untraceable - duplicate_mappings)
    packet_coverage = traceable_count / packet_count if packet_count else 1.0
    valid = (
        conventional_complete
        and packet_complete
        and packet_traceable
        and relationships_traceable
        and notices_equal
        and source_coverage == packet_coverage == 1.0
    )
    return EquivalenceResult(
        EQUIVALENCE_VERSION,
        valid,
        canonical.experiment_run_id,
        conventional_complete,
        packet_complete,
        packet_traceable,
        relationships_traceable,
        len(artifacts),
        source_count,
        packet_count,
        mapped,
        unmapped,
        duplicate_mappings,
        untraceable,
        len(packet.relationships),
        source_coverage,
        packet_coverage,
        tuple(derivations),
        tuple(dict.fromkeys(failures)),
    )


def _artifact_key(value: Any) -> tuple[Any, ...]:
    return (
        value.source,
        value.media_type,
        value.captured_at,
        value.native_name,
        _stable(value.content),
    )


def _conventional_key(value: dict[str, Any]) -> tuple[Any, ...]:
    return (
        value["source"],
        value["media_type"],
        value["captured_at"],
        value["native_name"],
        _stable(value["content"]),
    )


def _inventory_key(value: Any) -> tuple[str, str, str]:
    return value.artifact_id, value.pointer, _stable(value.semantic_value)


def _expected_public_key(canonical: CanonicalEvidenceSet, fact: Any) -> tuple[Any, ...]:
    index = next(
        i
        for i, x in enumerate(canonical.source_artifacts)
        if x.artifact_id == fact.artifact_id
    )
    artifact = canonical.source_artifacts[index]
    return (
        f"source-{index:04d}",
        artifact.source,
        artifact.media_type,
        artifact.captured_at,
        artifact.native_name,
        fact.pointer,
        _stable(fact.semantic_value),
    )


def _packet_key(group: dict[str, Any], fact: dict[str, Any]) -> tuple[Any, ...]:
    return (
        group.get("artifact_ref"),
        group.get("source"),
        group.get("media_type"),
        group.get("captured_at"),
        group.get("native_name"),
        fact.get("pointer"),
        _stable(fact.get("value")),
    )


def _relationship_fact_ids(
    canonical: CanonicalEvidenceSet, members: tuple[dict[str, str], ...]
) -> tuple[str, ...]:
    ids = []
    for member in members:
        index = int(member["artifact_ref"].split("-")[-1])
        artifact_id = canonical.source_artifacts[index].artifact_id
        matches = [
            x.fact_id
            for x in canonical.factual_inventory
            if x.artifact_id == artifact_id and x.pointer == member["pointer"]
        ]
        ids.extend(matches)
    return tuple(ids)


def _stable(value: Any) -> str:
    return canonical_json(value).decode()
