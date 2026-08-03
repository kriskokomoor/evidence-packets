from pathlib import Path

from evidence_packets.builder import build_evidence_packet
from evidence_packets.redaction import REDACTED, REDACTION_POLICY_VERSION
from evidence_packets.util import packet_hash
from evidence_packets.validation import validate_evidence_packet
from tests.fixtures.dbt_artifacts import SCHEMA, artifact_pair


def test_packet_v2_target_provenance_redaction_and_hash_stability(
    tmp_path: Path,
) -> None:
    manifest, run_results = artifact_pair()
    first = build_evidence_packet(
        tmp_path,
        tmp_path,
        command="dbt build --target fixture_dev",
        manifest_data=manifest,
        run_results_data=run_results,
        artifact_descriptors={
            name: {"logical_name": name + ".json", "hash": "sha256:" + "0" * 64}
            for name in ("manifest", "run_results", "catalog", "sources")
        },
    )
    second = build_evidence_packet(
        tmp_path,
        tmp_path,
        command="dbt build --target fixture_dev",
        manifest_data=manifest,
        run_results_data=run_results,
        artifact_descriptors=first["artifacts"],
    )
    validate_evidence_packet(first, SCHEMA)
    assert first["identity"]["packet_schema_version"] == "0.2.0"
    assert first["environment"]["target_name"] == "fixture_dev"
    assert first["environment"]["target_database"] == "analytics"
    assert first["environment"]["target_schema"] == "marts"
    assert first["environment"]["target_identity_provenance"]["target_name"][
        "source"
    ] == ("run_results.args.target")
    assert first["invocation"]["args"]["vars"] == REDACTED
    assert first["provenance"]["redaction_policy_version"] == REDACTION_POLICY_VERSION
    assert (
        first["integrity"]["packet_content_hash"]
        == second["integrity"]["packet_content_hash"]
    )
    assert packet_hash(first) == packet_hash(second)


def test_ambiguous_database_and_schema_are_explicit(tmp_path: Path) -> None:
    manifest, run_results = artifact_pair(
        statuses=("success", "success"),
        databases=("one", "two"),
        schemas=("left", "right"),
    )
    packet = build_evidence_packet(
        tmp_path,
        tmp_path,
        manifest_data=manifest,
        run_results_data=run_results,
        artifact_descriptors={
            name: {"logical_name": name + ".json", "hash": "sha256:" + "0" * 64}
            for name in ("manifest", "run_results", "catalog", "sources")
        },
    )
    assert packet["environment"]["target_database"] is None
    provenance = packet["environment"]["target_identity_provenance"]["target_database"]
    assert provenance["confidence"] == "unresolved"
    assert provenance["observed_values"] == ["one", "two"]
