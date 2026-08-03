from __future__ import annotations

from pathlib import Path

from ...assembly.context import AssemblyContext
from ...assessment.fixtures import load_fixture_corpus
from ...assessment.models import CorpusSnapshot
from ...assessment.repository import load_corpus_snapshot

LEGACY_PACKET_VERSIONS = frozenset({"0.1.0", "0.2.0"})


class LegacyPacketLookupError(LookupError):
    """Raised when a requested collection run or packet cannot be found, or
    the request is ambiguous, in a loaded corpus snapshot."""


def is_legacy_packet_version(packet_schema_version: str) -> bool:
    return packet_schema_version in LEGACY_PACKET_VERSIONS


def load_snapshot_from_fixtures(root: Path) -> CorpusSnapshot:
    """Load the committed sanitized version 0.2.0 fixture corpus.

    This is the only supported way to exercise the compatibility layer and
    CLI without a live PostgreSQL database.
    """
    return load_fixture_corpus(root)


def load_snapshot_from_database(
    dsn: str,
    *,
    schema: str = "operational_intelligence",
    include_artifact_content: bool = True,
) -> CorpusSnapshot:
    return load_corpus_snapshot(
        dsn, schema=schema, include_artifact_content=include_artifact_content
    )


def build_context(
    snapshot: CorpusSnapshot,
    *,
    collection_run_id: str | None = None,
    packet_id: str | None = None,
    include_legacy_payload: bool = True,
) -> AssemblyContext:
    """Resolve a single collection run (directly, or via its packet) into an
    :class:`AssemblyContext`, raising a clear error when the request is
    missing or ambiguous rather than silently picking one candidate."""
    if bool(collection_run_id) == bool(packet_id):
        raise LegacyPacketLookupError(
            "Exactly one of collection_run_id or packet_id must be provided."
        )

    if packet_id is not None:
        matches = [
            run
            for run in snapshot.collection_runs
            if run.evidence_packet_id == packet_id
        ]
        if not matches:
            raise LegacyPacketLookupError(
                f"No collection run references packet_id={packet_id!r}."
            )
        if len(matches) > 1:
            run_ids = ", ".join(sorted(run.collection_run_id for run in matches))
            raise LegacyPacketLookupError(
                f"packet_id={packet_id!r} is referenced by multiple collection runs "
                f"({run_ids}); pass --collection-run-id to disambiguate."
            )
        run = matches[0]
    else:
        candidates = [
            item
            for item in snapshot.collection_runs
            if item.collection_run_id == collection_run_id
        ]
        if not candidates:
            raise LegacyPacketLookupError(
                f"No collection run found with collection_run_id={collection_run_id!r}."
            )
        run = candidates[0]

    sources = [item for item in snapshot.sources if item.source_id == run.source_id]
    if not sources:
        raise LegacyPacketLookupError(
            f"collection_run_id={run.collection_run_id!r} references unknown "
            f"source_id={run.source_id!r}."
        )
    source = sources[0]
    artifacts = tuple(
        artifact
        for artifact in snapshot.artifacts
        if artifact.collection_run_id == run.collection_run_id
    )
    legacy_packet = next(
        (
            packet
            for packet in snapshot.packets
            if packet.packet_id == run.evidence_packet_id
        ),
        None,
    )
    return AssemblyContext(
        source=source,
        collection_run=run,
        artifacts=artifacts,
        legacy_packet=legacy_packet,
        include_legacy_payload=include_legacy_payload,
    )
