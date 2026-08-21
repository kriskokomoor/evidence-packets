from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evidence_packets.util import canonical_json

from .canonical import CanonicalEvidenceSet

REFERENCE_RESOLVER_VERSION = "rq1-reference-resolver-v1"


@dataclass(frozen=True)
class EvidenceReference:
    description: str
    source: str | None = None
    native_name: str | None = None
    pointer: str | None = None
    quoted_value: Any | None = None


@dataclass(frozen=True)
class ResolvedReference:
    reference: EvidenceReference
    fact_ids: tuple[str, ...]
    resolution: str


class ReferenceResolver:
    """Resolve either native/prose or normalized-pointer citations to private facts."""

    version = REFERENCE_RESOLVER_VERSION

    def __init__(self, inventory: CanonicalEvidenceSet):
        self._inventory = inventory
        self._artifacts = {
            item.artifact_id: item for item in inventory.source_artifacts
        }

    def resolve(self, reference: EvidenceReference) -> ResolvedReference:
        candidates = list(self._inventory.factual_inventory)
        if reference.source:
            candidates = [
                x
                for x in candidates
                if self._artifacts[x.artifact_id].source == reference.source
            ]
        if reference.native_name:
            candidates = [
                x
                for x in candidates
                if self._artifacts[x.artifact_id].native_name == reference.native_name
            ]
        if reference.pointer:
            candidates = [x for x in candidates if x.pointer == reference.pointer]
        if reference.quoted_value is not None:
            expected = canonical_json(reference.quoted_value)
            candidates = [
                x for x in candidates if canonical_json(x.semantic_value) == expected
            ]
        if not reference.pointer and reference.quoted_value is None:
            words = reference.description.casefold()
            candidates = [
                x for x in candidates if _describes(words, x.pointer, x.semantic_value)
            ]
        ids = tuple(x.fact_id for x in candidates)
        resolution = (
            "RESOLVED" if len(ids) == 1 else ("AMBIGUOUS" if ids else "UNRESOLVED")
        )
        return ResolvedReference(reference, ids, resolution)


def _describes(words: str, pointer: str, value: Any) -> bool:
    label = pointer.rsplit("/", 1)[-1].replace("_", " ").casefold()
    rendered = str(value).casefold()
    return bool(label and label in words and rendered in words)
