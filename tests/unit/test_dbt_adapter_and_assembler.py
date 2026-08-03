from __future__ import annotations

from pathlib import Path

import pytest

from evidence_packets.adapters.dbt import DbtSourceAdapter
from evidence_packets.assembly import Assembler, AssemblyError
from evidence_packets.compatibility.v020 import (
    build_context,
    load_snapshot_from_fixtures,
)

REPO_ROOT = Path(__file__).parents[2]
FIXTURE_ROOT = REPO_ROOT / "tests/fixtures/corpus/v0.2.0"


def _context(collection_run_id: str):
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    return build_context(snapshot, collection_run_id=collection_run_id)


def test_dbt_adapter_supports_only_dbt_sources() -> None:
    adapter = DbtSourceAdapter()
    context = _context("00000000-0000-0000-0000-000000000001")
    assert adapter.supports(context) is True

    from dataclasses import replace

    other_source = replace(context.source, source_type="postgres")
    other_context = replace(context, source=other_source)
    assert adapter.supports(other_context) is False


def test_assembler_no_supporting_adapter_raises_useful_error() -> None:
    context = _context("00000000-0000-0000-0000-000000000001")
    from dataclasses import replace

    other_context = replace(
        context, source=replace(context.source, source_type="airflow")
    )
    with pytest.raises(AssemblyError, match="No adapter supports"):
        Assembler().assemble(context=other_context, adapters=[DbtSourceAdapter()])


def test_assembler_ambiguous_adapters_raises_useful_error() -> None:
    context = _context("00000000-0000-0000-0000-000000000001")
    with pytest.raises(AssemblyError, match="Ambiguous adapter selection"):
        Assembler().assemble(
            context=context, adapters=[DbtSourceAdapter(), DbtSourceAdapter()]
        )


def test_assembled_packet_evidence_types_are_namespaced_and_no_core_field_is_dbt_specific() -> (
    None
):
    context = _context("00000000-0000-0000-0000-000000000001")
    packet = Assembler().assemble(context=context, adapters=[DbtSourceAdapter()])

    assert packet.subject.event_type == "pipeline.execution"
    assert packet.subject.event_type != "dbt_execution"
    for item in packet.evidence:
        assert "." in item.evidence_type
    for expected in packet.expected_evidence:
        assert "." in expected.evidence_type

    evidence_types = {item.evidence_type for item in packet.evidence}
    assert "collection.run" in evidence_types
    assert "dbt.manifest" in evidence_types
    assert "dbt.run_results" in evidence_types
    assert "dbt.node_executions" in evidence_types
    assert "legacy.evidence_packet.v0_2_0" in evidence_types


def test_collection_status_distinct_from_subject_execution_status() -> None:
    context = _context("00000000-0000-0000-0000-000000000002")  # partial
    packet = Assembler().assemble(context=context, adapters=[DbtSourceAdapter()])
    lifecycle = next(
        item for item in packet.evidence if item.evidence_type == "collection.run"
    )
    assert lifecycle.payload["status"] == "partial"
    # The underlying dbt invocation succeeded even though collection was partial.
    assert packet.subject.status == "success"


def test_replay_run_produces_replay_correlation_key() -> None:
    context = _context("00000000-0000-0000-0000-000000000005")  # replay-linked
    packet = Assembler().assemble(context=context, adapters=[DbtSourceAdapter()])
    replay_keys = [
        key
        for key in packet.subject.correlation_keys
        if key.namespace == "collection.replay_of_collection_run_id"
    ]
    assert len(replay_keys) == 1
    assert replay_keys[0].value == "00000000-0000-0000-0000-000000000001"
    assert replay_keys[0].method == "exact"


def test_failed_collection_run_has_no_dbt_invocation_evidence_but_has_lifecycle_evidence() -> (
    None
):
    context = _context("00000000-0000-0000-0000-000000000003")  # failed
    packet = Assembler().assemble(context=context, adapters=[DbtSourceAdapter()])
    evidence_types = {item.evidence_type for item in packet.evidence}
    assert "dbt.invocation" not in evidence_types
    assert "dbt.node_executions" not in evidence_types
    assert "collection.run" in evidence_types
    assert packet.completeness.overall_status == "incomplete"
    assert packet.completeness.missing_required_count == 2


def test_referenced_storage_used_when_legacy_payload_excluded() -> None:
    snapshot = load_snapshot_from_fixtures(FIXTURE_ROOT)
    context = build_context(
        snapshot,
        collection_run_id="00000000-0000-0000-0000-000000000001",
        include_legacy_payload=False,
    )
    packet = Assembler().assemble(context=context, adapters=[DbtSourceAdapter()])
    manifest_item = next(
        item for item in packet.evidence if item.evidence_type == "dbt.manifest"
    )
    assert manifest_item.storage.mode == "referenced"
    assert manifest_item.storage.reference_uri is not None
    assert manifest_item.payload is None
