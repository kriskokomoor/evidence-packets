from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from evidence_packets.benchmark import Answerability, evaluate
from evidence_packets.benchmark.corpus import load_scenario
from evidence_packets.benchmark.level_c import (
    assemble_observed_packet,
    classify_gaps,
    compare,
    load_packet,
    observation,
)
from evidence_packets.benchmark.synthetic import FIXED_TIME, synthetic_packet
from evidence_packets.serialization import (
    deserialize_packet_v030,
    serialize_packet_v030,
)

ROOT = Path(__file__).parents[2]
LEVEL_C = ROOT / "research/benchmark/level_c"


def _harness_module():
    spec = importlib.util.spec_from_file_location(
        "level_c_harness", LEVEL_C / "harness.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_reference_environment_files_are_isolated() -> None:
    project = (LEVEL_C / "reference/dbt_project.yml").read_text()
    profile = (LEVEL_C / "reference/profiles.yml").read_text()
    dag = (LEVEL_C / "reference/dags/evidence_benchmark_level_c.py").read_text()
    assert "evidence_benchmark" in project
    assert "env_var('EVIDENCE_BENCHMARK_PG_PASSWORD')" in profile
    assert "evidence_benchmark_level_c" in dag
    assert "production" not in project.lower()


def test_harness_rejects_overwrite_and_redacts_dry_run(tmp_path: Path) -> None:
    harness = _harness_module()
    path = tmp_path / "baseline.log"
    path.write_text("preserved")
    with pytest.raises(FileExistsError):
        harness.reserve_artifact(path)
    config = harness.ReferenceConfig(
        "user", "secret", "database", "postgresql://secret"
    )
    command = harness.airflow_command("healthy-run", config)
    assert command[:3] == ["docker", "exec", "airflow-airflow-worker-1"]


def test_packet_deserialization_round_trip() -> None:
    packet = load_packet(LEVEL_C / "baseline/packets/healthy-run.json")
    assert deserialize_packet_v030(serialize_packet_v030(packet)) == packet


def test_gap_classification_and_level_a_c_comparison() -> None:
    scenario = load_scenario("healthy-run")
    baseline_packet = load_packet(LEVEL_C / "baseline/packets/healthy-run.json")
    baseline = evaluate(scenario, baseline_packet, evaluated_at=FIXED_TIME)
    assert {x["category"] for x in classify_gaps(baseline)} == {
        "COLLECTOR_GAP",
        "CORRELATION_GAP",
        "INTEGRITY_GAP",
    }
    level_a = evaluate(scenario, synthetic_packet(scenario), evaluated_at=FIXED_TIME)
    comparison = compare(level_a, baseline, level_a)
    assert comparison["baseline"]["completeness"] == 0.5


def test_improved_artifacts_are_preserved_and_answerable() -> None:
    for scenario_id in (
        "healthy-run",
        "dbt-model-sql-failure",
        "dbt-test-failure",
        "missing-source-relation",
        "airflow-pre-dbt-failure",
    ):
        packet = load_packet(LEVEL_C / "improved/packets" / f"{scenario_id}.json")
        result = evaluate(load_scenario(scenario_id), packet, evaluated_at=FIXED_TIME)
        assert result.completeness_score == 1.0
        assert result.diagnostic_answerability == Answerability.ANSWERABLE
        assert (LEVEL_C / "baseline/results" / f"{scenario_id}.json").exists()
        assert (LEVEL_C / "improved/results" / f"{scenario_id}.json").exists()


def test_collector_assembly_does_not_accept_scenario_expectations() -> None:
    item = observation(
        "pg",
        "postgres.connection",
        "postgres",
        {"status": "successful"},
        FIXED_TIME,
        "probe",
    )
    packet = assemble_observed_packet(
        scenario_id="opaque-id",
        baseline_packet=None,
        airflow_state="failed",
        postgres_observations=(item,),
        observed_at=FIXED_TIME,
    )
    assert not packet.expected_evidence
    assert packet.subject.correlation_keys[0].value == "opaque-id"
    assert all("ground_truth" not in json.dumps(x.payload) for x in packet.evidence)
