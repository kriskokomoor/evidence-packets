from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..assessment.models import (
    StoredArtifact,
    StoredCollectionRun,
    StoredPacket,
    StoredSource,
)


@dataclass(frozen=True)
class AssemblyContext:
    """Everything an adapter needs to build one Evidence Packet.

    This is built directly from the existing source-neutral collection
    substrate (``evidence_source`` / ``collection_run`` / ``evidence_artifact``,
    plus the current packet projection when one exists) rather than from a
    second, parallel representation. It carries no dbt-specific fields:
    adapters interpret ``legacy_packet.packet`` and ``artifacts`` according to
    their own ``source_type``.
    """

    source: StoredSource
    collection_run: StoredCollectionRun
    artifacts: tuple[StoredArtifact, ...]
    legacy_packet: StoredPacket | None = None
    include_legacy_payload: bool = True
    assembled_at: datetime | None = None
