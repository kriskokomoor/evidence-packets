from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from evidence_packets.rq1.canonical import SourceArtifact
from evidence_packets.rq2.fixture_validation import (
    SCHEMA_ID,
    T0_SQL,
    TN_SQL,
    _dbt_bundle,
    _inventory,
    _load_artifacts,
    _sql_artifact,
    apply_fixture,
    select_fixtures,
    validate_fixture,
)


def _fixture(mechanism: str):
    return next(item for item in select_fixtures() if item.mechanism == mechanism)


def test_t0_arms_are_equivalent_and_durable_arm_is_unchanged():
    result = validate_fixture(_fixture("atomic-dbt-target-bundle-replacement"))
    assert result["t0_equivalence"]
    assert result["durable_equals_t0"]
    assert result["t0"]["path_aware_sha256"] == result["durable_arm"]["path_aware_sha256"]


def test_dbt_bundle_is_replaced_atomically_and_unrelated_artifacts_are_immutable():
    fixture = _fixture("atomic-dbt-target-bundle-replacement")
    result = validate_fixture(fixture)
    assert result["diff"]["changed_artifacts"] == ["dbt-manifest", "dbt-run_results"]
    assert result["diff"]["unchanged_artifact_count"] == 3


def test_dbt_bundle_rejects_cross_invocation_mixing():
    fixture = _fixture("atomic-dbt-target-bundle-replacement")
    artifacts = list(_load_artifacts(fixture.t0_capture_path_as_path / "source-artifacts.json"))
    index = next(i for i, item in enumerate(artifacts) if item.artifact_id == "dbt-run_results")
    content = copy.deepcopy(artifacts[index].content)
    content["metadata"]["invocation_id"] = "different-invocation"
    item = artifacts[index]
    artifacts[index] = SourceArtifact(item.artifact_id, item.source, item.media_type, item.captured_at, item.native_name, content)
    with pytest.raises(ValueError, match="mixes invocation"):
        _dbt_bundle(tuple(artifacts))


def test_sql_substitution_is_bounded_to_the_two_audited_revisions():
    fixture = _fixture("bounded-unit-01-sql-substitution")
    base = _load_artifacts(fixture.t0_capture_path_as_path / "source-artifacts.json")
    sql = _sql_artifact(max(item.captured_at for item in base))
    changed = apply_fixture(fixture, base + (sql,))
    assert changed[-1].content == TN_SQL
    altered = replace(sql, content="select arbitrary_mutation()\n")
    with pytest.raises(ValueError, match="not the audited T0"):
        apply_fixture(fixture, base + (altered,))
    assert sql.content == T0_SQL


def test_deterministic_replay_and_representation_symmetry():
    for fixture in select_fixtures():
        result = validate_fixture(fixture)
        assert result["deterministic_replay"]["matches"]
        assert result["representation_symmetry"] == {
            "valid": True,
            "renderer_identity": "evidence_packets.rq1.presentations.build_packet",
            "schema_identity": SCHEMA_ID,
        }


def test_fixture_metadata_and_ground_truth_are_not_model_facing():
    fixture = replace(
        _fixture("bounded-unit-01-sql-substitution"),
        notes="expected_diagnosis=SECRET scenario_class=SECRET",
    )
    result = validate_fixture(fixture)
    assert result["ground_truth_isolation"]["valid"]
    assert not result["ground_truth_isolation"]["fixture_metadata_model_facing"]


def test_missing_at_t0_dbt_bundle_is_a_no_op():
    fixture = _fixture("atomic-dbt-target-bundle-replacement")
    base = tuple(
        item
        for item in _load_artifacts(fixture.t0_capture_path_as_path / "source-artifacts.json")
        if item.artifact_id not in {"dbt-manifest", "dbt-run_results"}
    )
    assert _inventory(apply_fixture(fixture, base)) == _inventory(base)


def test_partial_t0_dbt_bundle_is_rejected():
    fixture = _fixture("atomic-dbt-target-bundle-replacement")
    base = tuple(
        item
        for item in _load_artifacts(fixture.t0_capture_path_as_path / "source-artifacts.json")
        if item.artifact_id != "dbt-run_results"
    )
    with pytest.raises(ValueError, match="partial"):
        apply_fixture(fixture, base)


def test_unexpected_mutation_causes_validation_failure(monkeypatch):
    fixture = _fixture("bounded-unit-01-sql-substitution")
    original = apply_fixture

    def mutate_extra(spec, artifacts):
        result = list(original(spec, artifacts))
        first = result[0]
        result[0] = replace(first, native_name=first.native_name + ".unexpected")
        return tuple(result)

    monkeypatch.setattr("evidence_packets.rq2.fixture_validation.apply_fixture", mutate_extra)
    with pytest.raises(ValueError, match="unexpected"):
        validate_fixture(fixture)


def test_selection_is_exactly_two_fixtures_per_authorized_mechanism():
    fixtures = select_fixtures()
    assert len(fixtures) == 4
    assert [item.mechanism for item in fixtures].count("atomic-dbt-target-bundle-replacement") == 2
    assert [item.mechanism for item in fixtures].count("bounded-unit-01-sql-substitution") == 2
