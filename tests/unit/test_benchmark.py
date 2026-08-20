from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from evidence_packets.adapters.dbt import DbtSourceAdapter
from evidence_packets.assembly import Assembler
from evidence_packets.benchmark import Answerability, evaluate
from evidence_packets.benchmark.corpus import load_scenario, load_scenarios
from evidence_packets.benchmark.models import ScenarioDefinition
from evidence_packets.benchmark.results import (
    aggregate,
    render_markdown,
    result_document,
)
from evidence_packets.benchmark.synthetic import (
    FIXED_TIME,
    mutate_packet,
    synthetic_packet,
)
from evidence_packets.cli import main
from evidence_packets.compatibility.v020 import (
    build_context,
    load_snapshot_from_fixtures,
)


def test_scenario_round_trip_and_corpus_is_versioned() -> None:
    scenarios = load_scenarios()
    assert len(scenarios) == 10
    original = scenarios[0]
    assert (
        ScenarioDefinition.from_dict(json.loads(json.dumps(original.to_dict())))
        == original
    )
    assert all(x.scenario_version == "0.1.0" for x in scenarios)


def test_all_level_a_scenarios_are_complete_answerable_and_repeatable() -> None:
    for scenario in load_scenarios():
        packet = synthetic_packet(scenario)
        first = evaluate(scenario, packet, evaluated_at=FIXED_TIME)
        second = evaluate(scenario, packet, evaluated_at=FIXED_TIME)
        assert first == second
        assert first.completeness_score == 1.0
        assert first.diagnostic_answerability == Answerability.ANSWERABLE
        assert not first.missing_required_evidence


def test_required_optional_and_critical_missing_evidence() -> None:
    scenario = load_scenario("healthy-run")
    packet = synthetic_packet(scenario)
    missing_required = evaluate(
        scenario, mutate_packet(packet, "remove_required"), evaluated_at=FIXED_TIME
    )
    assert (
        missing_required.required_observed_count
        == missing_required.required_expected_count - 1
    )
    assert missing_required.diagnostic_answerability == Answerability.NOT_ANSWERABLE
    optional_id = next(
        x.evidence_id for x in packet.evidence if x.evidence_type == "airflow.task_log"
    )
    without_optional = replace(
        packet,
        evidence=tuple(x for x in packet.evidence if x.evidence_id != optional_id),
    )
    result = evaluate(scenario, without_optional, evaluated_at=FIXED_TIME)
    assert result.completeness_score == 1.0
    assert len(result.missing_optional_evidence) == 1


def test_provenance_integrity_and_correlation_failures() -> None:
    scenario = load_scenario("healthy-run")
    packet = synthetic_packet(scenario)
    assert evaluate(
        scenario, mutate_packet(packet, "remove_provenance"), evaluated_at=FIXED_TIME
    ).provenance_failures
    assert evaluate(
        scenario, mutate_packet(packet, "remove_integrity"), evaluated_at=FIXED_TIME
    ).integrity_failures
    assert evaluate(
        scenario, mutate_packet(packet, "break_correlation"), evaluated_at=FIXED_TIME
    ).correlation_failures


def test_result_and_report_generation() -> None:
    scenario = load_scenario("healthy-run")
    evaluation = evaluate(scenario, synthetic_packet(scenario), evaluated_at=FIXED_TIME)
    document = result_document(scenario, evaluation, "A")
    report = aggregate([document])
    assert report["average_required_evidence_completeness"] == 1.0
    assert "healthy-run" in render_markdown(report)


def test_cli_benchmark_scenario(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "sys.argv",
        [
            "evidence-packets",
            "benchmark",
            "scenario",
            "healthy-run",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert main() == 0
    assert (
        json.loads((tmp_path / "benchmark-results.json").read_text())["aggregate"][
            "scenarios_executed"
        ]
        == 1
    )


def test_level_b_mutation_accepts_real_sanitized_packet_template() -> None:
    fixture_root = Path(__file__).parents[2] / "tests/fixtures/corpus/v0.2.0"
    context = build_context(
        load_snapshot_from_fixtures(fixture_root),
        collection_run_id="00000000-0000-0000-0000-000000000001",
    )
    packet = Assembler().assemble(context=context, adapters=[DbtSourceAdapter()])
    mutated = mutate_packet(packet, "remove_required")
    assert packet.evidence != mutated.evidence
    assert len(mutated.evidence) == len(packet.evidence) - 1
