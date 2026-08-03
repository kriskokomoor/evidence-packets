from __future__ import annotations

import json
from pathlib import Path

from evidence_packets.assessment import (
    assess_corpus,
    load_fixture_corpus,
    render_corpus_assessment_markdown,
    render_corpus_assessment_text,
    select_fixture_scenarios,
    serialize_corpus_assessment,
)
from evidence_packets.validation import validate_evidence_packet, validate_json_document

REPO_ROOT = Path(__file__).parents[2]
FIXTURE_ROOT = REPO_ROOT / "tests/fixtures/corpus/v0.2.0"
PACKET_SCHEMA = REPO_ROOT / "src/evidence_packets/schemas/evidence-packet.schema.json"
ASSESSMENT_SCHEMA = (
    REPO_ROOT
    / "src/evidence_packets/schemas/evidence-packet-corpus-assessment-v0.1.0.schema.json"
)


def _scenario_documents() -> list[dict]:
    return json.loads((FIXTURE_ROOT / "index.json").read_text(encoding="utf-8"))[
        "scenarios"
    ]


def test_fixture_packets_remain_structurally_recognizable() -> None:
    required_sections = {
        "identity",
        "scope",
        "invocation",
        "environment",
        "code_context",
        "node_executions",
        "execution_summary",
        "artifacts",
        "provenance",
        "integrity",
    }
    for scenario in _scenario_documents():
        packet = scenario["evidence_packet"]
        if packet is None:
            continue
        assert set(packet["packet"]) == required_sections
        if packet["packet_schema_version"] == "0.2.0":
            validate_evidence_packet(packet["packet"], PACKET_SCHEMA)


def test_fixture_semantics_preserve_replay_conflict_and_gap_meaning() -> None:
    scenarios = {
        scenario["scenario_id"]: scenario for scenario in _scenario_documents()
    }
    replay = scenarios["replay-linked-collection"]["collection_run"]
    conflict = scenarios["invocation-content-conflict"]["collection_run"]
    failed = scenarios["failed-required-artifact-missing"]
    historical = scenarios["historical-content-not-retained"]

    assert replay["replay_of_collection_run_id"] is not None
    assert replay["status"] == "success"
    assert conflict["status"] == "conflict"
    assert conflict["existing_content_hash"] != conflict["incoming_content_hash"]

    failed_codes = {
        artifact["logical_name"]: artifact["error_code"]
        for artifact in failed["artifacts"]
    }
    historical_codes = {
        artifact["logical_name"]: artifact["error_code"]
        for artifact in historical["artifacts"]
    }
    assert failed_codes["manifest.json"] == "REQUIRED_ARTIFACT_MISSING"
    assert failed_codes["run_results.json"] == "REQUIRED_ARTIFACT_MISSING"
    assert historical_codes["manifest.json"] == "HISTORICAL_CONTENT_NOT_RETAINED"
    assert historical_codes["run_results.json"] == "HISTORICAL_CONTENT_NOT_RETAINED"


def test_packet_round_trip_preserves_integrity_and_extension_fields() -> None:
    packet = _scenario_documents()[0]["evidence_packet"]["packet"]
    round_trip = json.loads(json.dumps(packet))
    assert round_trip["integrity"] == packet["integrity"]
    assert (
        round_trip["environment"]["target_identity_provenance"]
        == (packet["environment"]["target_identity_provenance"])
    )
    assert (
        round_trip["provenance"]["redacted_argument_keys"]
        == (packet["provenance"]["redacted_argument_keys"])
    )


def test_assessment_over_fixture_corpus_matches_expected_metrics() -> None:
    snapshot = load_fixture_corpus(FIXTURE_ROOT)
    assert [
        scenario.scenario_id for scenario in select_fixture_scenarios(snapshot)
    ] == [
        "success-complete-collection",
        "partial-optional-artifact-missing",
        "failed-required-artifact-missing",
        "historical-content-not-retained",
        "replay-linked-collection",
        "invocation-content-conflict",
        "invalid-optional-artifact",
    ]

    assessment = assess_corpus(snapshot)
    document = serialize_corpus_assessment(assessment)
    validate_json_document(
        document,
        ASSESSMENT_SCHEMA,
        label="Evidence Packet corpus assessment",
    )

    assert assessment.inventory.packet_count == 4
    assert assessment.inventory.collection_run_count == 7
    assert assessment.inventory.artifact_count == 28
    assert assessment.inventory.node_execution_count == 8
    assert assessment.inventory.evidence_source_count == 4
    assert assessment.inventory.assessed_packet_versions == ("0.1.0", "0.2.0")

    top_level = {
        section.section: section.packet_count
        for section in assessment.packet_shape.top_level_sections
    }
    assert top_level["identity"] == 4
    assert assessment.packet_shape.node_execution_count.minimum == 2
    assert assessment.packet_shape.node_execution_count.maximum == 2
    assert "code_context.repository" in assessment.packet_shape.always_null_fields
    assert (
        "artifacts.catalog.hash" in assessment.packet_shape.intermittently_absent_fields
    )

    statuses = {
        metric.value: metric.count
        for metric in assessment.collection_outcomes.status_counts
    }
    assert statuses == {"conflict": 1, "failed": 1, "partial": 2, "success": 3}
    assert assessment.collection_outcomes.replay_linked_run_count == 1
    assert assessment.collection_outcomes.true_content_conflict_count == 1

    completeness = {
        metric.metric_id: metric for metric in assessment.completeness.metrics
    }
    assert completeness["manifest_availability"].available_count == 4
    assert completeness["catalog_availability"].available_count == 3
    assert completeness["sources_availability"].available_count == 3
    assert completeness["repository_identity_availability"].available_count == 0
    assert completeness["source_reconstructability"].available_count == 0
    assert completeness["failed_node_outcomes_present"].available_count == 0
    assert completeness["successful_node_outcomes_present"].available_count == 8

    capabilities = {
        capability.capability_id: capability for capability in assessment.capabilities
    }
    assert capabilities["collection-success-or-failure"].status == "supported"
    assert capabilities["replay-versus-content-conflict"].status == "supported"
    assert capabilities["repository-identity"].status == "unsupported"
    assert capabilities["source-state-reconstructability"].status == "unsupported"

    text = render_corpus_assessment_text(assessment)
    markdown = render_corpus_assessment_markdown(document)
    assert "Evidence Packet Corpus Assessment" in text
    assert "# Version 0.2.0 Corpus Assessment" in markdown
