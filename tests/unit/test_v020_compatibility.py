from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from evidence_packets.assembly.context import AssemblyContext
from evidence_packets.compatibility.v020 import (
    SEMANTIC_COVERAGE_MATRIX,
    LegacyPacketLookupError,
    build_context,
    evaluate_semantic_coverage,
    is_legacy_packet_version,
    load_snapshot_from_fixtures,
    translate_legacy_context,
)
from evidence_packets.validation import validate_evidence_packet, validate_json_document

REPO_ROOT = Path(__file__).parents[2]
FIXTURE_ROOT = REPO_ROOT / "tests/fixtures/corpus/v0.2.0"
V020_SCHEMA = REPO_ROOT / "src/evidence_packets/schemas/evidence-packet.schema.json"
V030_SCHEMA = (
    REPO_ROOT / "src/evidence_packets/schemas/evidence-packet-v0.3.0.schema.json"
)


def test_is_legacy_packet_version() -> None:
    assert is_legacy_packet_version("0.1.0")
    assert is_legacy_packet_version("0.2.0")
    assert not is_legacy_packet_version("0.3.0")


def test_build_context_requires_exactly_one_selector() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    with pytest.raises(LegacyPacketLookupError):
        build_context(snapshot)
    with pytest.raises(LegacyPacketLookupError):
        build_context(
            snapshot,
            collection_run_id="00000000-0000-0000-0000-000000000001",
            packet_id="00000000-0000-0000-0000-000000000201",
        )


def test_build_context_unknown_ids_raise_lookup_error() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    with pytest.raises(LegacyPacketLookupError):
        build_context(snapshot, collection_run_id="does-not-exist")
    with pytest.raises(LegacyPacketLookupError):
        build_context(snapshot, packet_id="does-not-exist")


def test_build_context_ambiguous_packet_id_raises_lookup_error() -> None:
    # 0201 is referenced by both the original run and the replay-linked run.
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    with pytest.raises(LegacyPacketLookupError, match="multiple collection runs"):
        build_context(snapshot, packet_id="00000000-0000-0000-0000-000000000201")


def test_build_context_by_packet_id_resolves_unambiguous_packet() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    context = build_context(snapshot, packet_id="00000000-0000-0000-0000-000000000202")
    assert context.legacy_packet is not None
    assert context.legacy_packet.packet_id == "00000000-0000-0000-0000-000000000202"


@pytest.mark.parametrize(
    "collection_run_id",
    [
        "00000000-0000-0000-0000-000000000001",  # success-complete-collection
        "00000000-0000-0000-0000-000000000002",  # partial-optional-artifact-missing
        "00000000-0000-0000-0000-000000000003",  # failed-required-artifact-missing
        "00000000-0000-0000-0000-000000000004",  # historical-content-not-retained
        "00000000-0000-0000-0000-000000000005",  # replay-linked-collection
        "00000000-0000-0000-0000-000000000006",  # invocation-content-conflict
        "00000000-0000-0000-0000-000000000007",  # invalid-optional-artifact
    ],
)
def test_every_fixture_scenario_translates_to_a_valid_v030_packet_without_silent_loss(
    collection_run_id: str,
) -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    context = build_context(snapshot, collection_run_id=collection_run_id)
    packet = translate_legacy_context(context)

    from evidence_packets.serialization import serialize_packet_v030

    document = serialize_packet_v030(packet)
    validate_json_document(document, V030_SCHEMA, label="Evidence Packet v0.3.0")

    results = evaluate_semantic_coverage(context, packet)
    regressions = {category: ok for category, ok in results.items() if ok is False}
    assert regressions == {}

    if (
        context.legacy_packet is not None
        and context.legacy_packet.packet_schema_version == "0.2.0"
    ):
        validate_evidence_packet(context.legacy_packet.packet, V020_SCHEMA)


def test_semantic_coverage_matrix_has_no_duplicate_categories() -> None:
    categories = [entry.category for entry in SEMANTIC_COVERAGE_MATRIX]
    assert len(categories) == len(set(categories))
    assert len(categories) >= 25


def test_reassembling_the_same_collection_run_is_idempotent() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    context = build_context(
        snapshot, collection_run_id="00000000-0000-0000-0000-000000000001"
    )
    packet_a = translate_legacy_context(context)
    packet_b = translate_legacy_context(context)
    assert packet_a.packet_id == packet_b.packet_id
    assert (
        packet_a.integrity.packet_content_hash == packet_b.integrity.packet_content_hash
    )


def test_unknown_legacy_fields_are_not_dropped_from_legacy_evidence_item() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    context = build_context(
        snapshot, collection_run_id="00000000-0000-0000-0000-000000000001"
    )
    # Simulate a future 0.2.0 packet field this adapter does not know about.
    assert context.legacy_packet is not None
    mutated_packet_dict = {**context.legacy_packet.packet, "future_section": {"x": 1}}
    mutated_legacy = replace(context.legacy_packet, packet=mutated_packet_dict)
    mutated_context: AssemblyContext = replace(context, legacy_packet=mutated_legacy)

    packet = translate_legacy_context(mutated_context)
    legacy_item = next(
        item
        for item in packet.evidence
        if item.evidence_type.startswith("legacy.evidence_packet.v")
    )
    assert legacy_item.payload["future_section"] == {"x": 1}


def test_malformed_legacy_packet_missing_node_executions_does_not_crash() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    context = build_context(
        snapshot, collection_run_id="00000000-0000-0000-0000-000000000001"
    )
    assert context.legacy_packet is not None
    stripped = {
        key: value
        for key, value in context.legacy_packet.packet.items()
        if key != "node_executions"
    }
    mutated_legacy = replace(context.legacy_packet, packet=stripped)
    mutated_context: AssemblyContext = replace(context, legacy_packet=mutated_legacy)

    packet = translate_legacy_context(mutated_context)
    evidence_types = {item.evidence_type for item in packet.evidence}
    assert "dbt.node_executions" not in evidence_types
    # The rest of the packet must still assemble.
    assert "dbt.invocation" in evidence_types
