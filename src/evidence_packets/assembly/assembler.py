from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from ..domain import (
    EVIDENCE_PACKET_SCHEMA_VERSION,
    CorrelationKey,
    EvidenceItem,
    EvidencePacketV030,
    EvidenceProvenance,
    EvidenceStorage,
    PacketIntegrity,
)
from ..domain.packet import AdapterProvenance, PacketProvenance
from ..serialization.packet_v030 import CANONICALIZATION_METHOD, serialize_packet_v030
from ..util import deterministic_uuid
from .completeness import compute_completeness
from .context import AssemblyContext
from .integrity import compute_packet_integrity

if TYPE_CHECKING:
    # Deferred to break the adapters<->assembly import cycle: adapters.base
    # needs AssemblyContext, and this module only needs the adapter Protocol
    # for type hints, never at runtime.
    from ..adapters.base import EvidenceSourceAdapter

ASSEMBLER_NAME = "evidence-packets.assembly"
ASSEMBLER_VERSION = "0.3.0"


class AssemblyError(RuntimeError):
    """Raised when a packet cannot be assembled from the given context."""


def _collection_lifecycle_evidence(context: AssemblyContext) -> EvidenceItem:
    """Build the one evidence item every adapter gets for free: the outcome
    of the collection substrate itself (``collection_run``). This is
    source-neutral — it only depends on fields already present on any
    ``StoredCollectionRun`` row, never on a specific source type — so
    collection lifecycle status remains distinguishable from subject
    execution status for every current and future adapter without each
    adapter having to reimplement it.
    """
    run = context.collection_run
    source = context.source
    payload = {
        "collection_run_id": run.collection_run_id,
        "source_type": source.source_type,
        "source_key": source.source_key,
        "status": run.status,
        "error_code": run.error_code,
        "error_message_redacted": run.error_message_redacted,
        "replay_of_collection_run_id": run.replay_of_collection_run_id,
        "existing_content_hash": run.existing_content_hash,
        "incoming_content_hash": run.incoming_content_hash,
        "collector_name": run.collector_name,
        "collector_version": run.collector_version,
        "redaction_policy_version": run.redaction_policy_version,
    }
    return EvidenceItem(
        evidence_id=deterministic_uuid(
            "evidence-packets:v0.3.0", run.collection_run_id, "collection.run"
        ),
        evidence_type="collection.run",
        source_type=source.source_type,
        captured_at=run.collection_completed_at or run.collection_started_at,
        observed_at=run.collection_started_at,
        collection_run_id=run.collection_run_id,
        content_type="application/json",
        payload=payload,
        storage=EvidenceStorage(mode="embedded", media_type="application/json"),
        provenance=EvidenceProvenance(
            collector_name=run.collector_name,
            collector_version=run.collector_version,
            collection_method="collection-substrate-projection",
            collection_run_id=run.collection_run_id,
            redaction_policy_version=run.redaction_policy_version,
            redacted=bool(run.error_message_redacted),
        ),
        integrity=None,
    )


def _replay_correlation_keys(context: AssemblyContext) -> tuple[CorrelationKey, ...]:
    run = context.collection_run
    if not run.replay_of_collection_run_id:
        return ()
    return (
        CorrelationKey(
            namespace="collection.replay_of_collection_run_id",
            value=run.replay_of_collection_run_id,
            method="exact",
            confidence=1.0,
        ),
    )


def _dedupe_correlation_keys(
    keys: Sequence[CorrelationKey],
) -> tuple[CorrelationKey, ...]:
    seen: dict[tuple[str, str, str], CorrelationKey] = {}
    for key in keys:
        seen[(key.namespace, key.value, key.method)] = key
    return tuple(seen.values())


class Assembler:
    """Combines one or more source adapters over a substrate context into a
    single source-neutral :class:`EvidencePacketV030`.

    The assembler owns everything an adapter must not decide for itself:
    packet identity, schema version, final integrity, and completeness
    aggregation, so behavior stays consistent regardless of which or how
    many adapters contributed.
    """

    def assemble(
        self,
        *,
        context: AssemblyContext,
        adapters: Sequence[EvidenceSourceAdapter],
    ) -> EvidencePacketV030:
        supporting = [adapter for adapter in adapters if adapter.supports(context)]
        if not supporting:
            raise AssemblyError(
                f"No adapter supports source_type={context.source.source_type!r} "
                f"for collection_run_id={context.collection_run.collection_run_id!r}."
            )
        if len(supporting) > 1:
            names = ", ".join(sorted(a.source_type for a in supporting))
            raise AssemblyError(
                "Ambiguous adapter selection: more than one adapter supports "
                f"collection_run_id={context.collection_run.collection_run_id!r}: {names}."
            )
        adapter = supporting[0]

        subject = adapter.build_subject(context)
        evidence = (
            _collection_lifecycle_evidence(context),
            *adapter.build_evidence(context),
        )
        expected_evidence = tuple(adapter.build_expected_evidence(context))
        correlation_keys = _dedupe_correlation_keys(
            (
                *subject.correlation_keys,
                *adapter.build_correlation_keys(context),
                *_replay_correlation_keys(context),
            )
        )
        subject = replace(subject, correlation_keys=correlation_keys)
        completeness = compute_completeness(expected_evidence)
        provenance = PacketProvenance(
            collector_name=context.collection_run.collector_name,
            collector_version=context.collection_run.collector_version,
            assembler_name=ASSEMBLER_NAME,
            assembler_version=ASSEMBLER_VERSION,
            adapters=(
                AdapterProvenance(
                    source_type=adapter.source_type,
                    adapter_version=adapter.adapter_version,
                ),
            ),
            redaction_policy_version=context.collection_run.redaction_policy_version,
        )

        identity_seed = (
            context.legacy_packet.packet_id
            if context.legacy_packet is not None
            else context.collection_run.collection_run_id
        )
        packet_id = deterministic_uuid("evidence-packets:v0.3.0:packet", identity_seed)
        created_at = context.assembled_at or datetime.now(UTC)
        placeholder_integrity = PacketIntegrity(
            canonicalization_method=CANONICALIZATION_METHOD, packet_content_hash=""
        )
        draft = EvidencePacketV030(
            packet_id=packet_id,
            schema_version=EVIDENCE_PACKET_SCHEMA_VERSION,
            collector_version=context.collection_run.collector_version,
            created_at=created_at,
            subject=subject,
            evidence=evidence,
            expected_evidence=expected_evidence,
            completeness=completeness,
            provenance=provenance,
            integrity=placeholder_integrity,
        )
        document = serialize_packet_v030(draft)
        integrity = compute_packet_integrity(document)
        return replace(draft, integrity=integrity)
