from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

import evidence_packets.rq2.finalization_compat as compat
from evidence_packets.rq2.finalization_compat import compatibility_payload_hash
from evidence_packets.rq2.finalize_primary import _markdown, analyze, finalize
from evidence_packets.util import canonical_json, sha256_bytes


def _manifest(count: int = 5) -> dict:
    events = [
        {
            "event_id": f"event-{index}",
            "t0": {"capture_id": f"{index * 2:032x}"},
            "tn": {"capture_id": f"{index * 2 + 1:032x}"},
        }
        for index in range(count)
    ]
    result = {
        "schema_version": "test",
        "selection_rule": "DBT-NEXT-DISJOINT-v1",
        "event_count": count,
        "events": events,
        "temporal_scope": {
            "minimum_gap_seconds": 29.820765,
            "median_gap_seconds": 110.711816,
            "maximum_gap_seconds": 408196.276879,
            "events_under_180_seconds": 24,
            "events_total": 25,
            "capture_batches": {"2026-08-21": {}, "2026-08-26": {}},
            "cross_batch_events": 1,
        },
    }
    result["manifest_sha256"] = sha256_bytes(canonical_json(result))
    return result


def _instrument() -> dict:
    return compat._instrument(
        compat._load(compat.STAGE_B_CONTRACT), "3.1-flash-lite-test"
    )


def _observation(
    event_id: str,
    arm: str,
    correct: bool,
    unsupported: float = 0,
    abstention: bool = False,
) -> dict:
    instrument = _instrument()
    return {
        "event_id": event_id,
        "arm": arm,
        "completion_status": "COMPLETED",
        "provider_response_id": f"response-{event_id}-{arm}",
        "context_id": f"context-{event_id}-{arm}",
        "structured_output_valid": True,
        "grader_executed": True,
        "resolver_executed": True,
        "stateless_request": True,
        "tools": [],
        **{
            key: instrument[key]
            for key in (
                "provider",
                "requested_model_identifier",
                "returned_model_version",
                "provider_api_surface",
                "renderer_identity",
                "grader_identity",
                "grader_version",
                "diagnostic_adapter_identity",
                "hashes",
            )
        },
        "retry_count": 0,
        "input_tokens": 100,
        "output_tokens": 10,
        "latency_seconds": 1.0,
        "provider_cost_usd": 0.01,
        "pricing_status": "ESTIMATED",
        "pricing_source_id": "synthetic-price",
        "grader_result": {
            "correct": correct,
            "justified_abstention": abstention,
            "unsupported_assertions": unsupported,
        },
    }


def _manipulation(event_id: str, manifest_hash: str) -> dict:
    return {
        "event_id": event_id,
        "event_manifest_sha256": manifest_hash,
        "valid": True,
        "t0_equivalent": True,
        "durable_equals_t0": True,
        "reconstruction_only_expected_changes": True,
        "unrelated_artifacts_unchanged": True,
        "same_renderer_schema": True,
        "ground_truth_isolated": True,
        "fixture_metadata_isolated": True,
        "deterministic_replay": True,
        "provenance_preserved": True,
    }


def _dataset(durable: list[bool], reconstruction: list[bool]):
    manifest = _manifest(len(durable))
    instrument = _instrument()
    observations = []
    for index, (left, right) in enumerate(zip(durable, reconstruction, strict=True)):
        observations.extend(
            (
                _observation(f"event-{index}", "durable", left),
                _observation(f"event-{index}", "reconstruction", right),
            )
        )
    manipulations = [
        _manipulation(f"event-{index}", manifest["manifest_sha256"])
        for index in range(len(durable))
    ]
    execution = {
        "event_manifest_sha256": manifest["manifest_sha256"],
        "instrument_contract_sha256": instrument["contract_sha256"],
        "provider": instrument["provider"],
        "requested_model_identifier": instrument["requested_model_identifier"],
        "provider_api_surface": instrument["provider_api_surface"],
        "provider_configuration": instrument["provider_configuration"],
        "execution_complete": True,
        "requests_completed": len(observations),
        "requests_failed": 0,
        "pricing": {
            "source": "provider official price schedule",
            "effective_date": "2026-08-27",
            "input_usd_per_million_tokens": 0.10,
            "output_usd_per_million_tokens": 0.40,
        },
    }
    return manifest, instrument, execution, observations, manipulations


def test_durable_advantage_verdict_and_exact_test():
    args = _dataset([True] * 5, [False, False, True, True, True])
    result = analyze(*args)
    primary = result["frozen_primary_results"]
    assert primary["durable_minus_reconstruction_correctness"] == 0.4
    assert primary["matched_pair_counts"]["durable_only_correct"] == 2
    assert primary["exact_paired_test"]["two_sided_p_value"] == 0.5
    assert (
        primary["verdict"] == "RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE"
    )


def test_reconstruction_advantage_and_null_verdicts():
    args = _dataset([False, False, True, True, True], [True] * 5)
    assert (
        analyze(*args)["frozen_primary_results"]["verdict"]
        == "RQ2_PRIMARY_COMPLETE_FAVORS_RECONSTRUCTION"
    )
    args = _dataset([True, False, True, False, True], [True, False, True, False, True])
    assert (
        analyze(*args)["frozen_primary_results"]["verdict"]
        == "RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"
    )


def test_25_pair_materiality_boundary_requires_net_three_pairs():
    two = _dataset([True] * 25, [False, False] + [True] * 23)
    result = analyze(*two)["frozen_primary_results"]
    assert result["durable_minus_reconstruction_correctness"] == 0.08
    assert result["verdict"] == "RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"
    three = _dataset([True] * 25, [False, False, False] + [True] * 22)
    result = analyze(*three)["frozen_primary_results"]
    assert result["durable_minus_reconstruction_correctness"] == 0.12
    assert (
        result["verdict"] == "RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE"
    )


def test_guardrail_blocks_apparent_durable_advantage():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [False, False, True, True, True]
    )
    for item in observations:
        if item["arm"] == "durable":
            item["grader_result"]["unsupported_assertions"] = 1
    result = analyze(manifest, instrument, execution, observations, manipulations)
    assert not result["frozen_primary_results"]["durable_guardrails_pass"]
    assert (
        result["frozen_primary_results"]["verdict"]
        == "RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"
    )


def test_abstention_heavy_degraded_arm_does_not_veto_durable_advantage():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True, True, True, False, False], [False] * 5
    )
    for item in observations:
        if item["arm"] == "reconstruction" and item["event_id"] != "event-4":
            item["grader_result"]["justified_abstention"] = True
    result = analyze(manifest, instrument, execution, observations, manipulations)[
        "frozen_primary_results"
    ]
    assert result["justified_abstention_durable_minus_reconstruction"] == -0.8
    assert result["durable_guardrails_pass"]
    assert (
        result["verdict"] == "RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE"
    )


def test_mirror_abstention_case_does_not_veto_reconstruction_advantage():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [False] * 5, [True, True, True, False, False]
    )
    for item in observations:
        if item["arm"] == "durable" and item["event_id"] != "event-4":
            item["grader_result"]["justified_abstention"] = True
    result = analyze(manifest, instrument, execution, observations, manipulations)[
        "frozen_primary_results"
    ]
    assert result["justified_abstention_durable_minus_reconstruction"] == 0.8
    assert result["reconstruction_guardrails_pass"]
    assert result["verdict"] == "RQ2_PRIMARY_COMPLETE_FAVORS_RECONSTRUCTION"


def test_abstention_guardrail_vetoes_only_credited_arm_worsening():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True, True, True, False, False], [False] * 5
    )
    for item in observations:
        if item["arm"] == "durable" and item["event_id"] != "event-4":
            item["grader_result"]["justified_abstention"] = True
    primary = analyze(manifest, instrument, execution, observations, manipulations)[
        "frozen_primary_results"
    ]
    assert primary["justified_abstention_durable_minus_reconstruction"] == 0.8
    assert not primary["durable_guardrails_pass"]
    assert primary["verdict"] == "RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"


def test_incomplete_run_with_wrong_identity_fails_closed():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [True] * 5
    )
    execution.update({"execution_complete": False, "requests_failed": 1})
    observations[0]["returned_model_version"] = "wrong-version"
    with pytest.raises(ValueError, match="returned_model_version"):
        analyze(manifest, instrument, execution, observations[:-1], manipulations[:-1])


@pytest.mark.parametrize(
    "mutation,match",
    [
        ("wrong_model", "model identity"),
        ("mixed_model", "requested_model_identifier"),
        ("wrong_prompt", "instrument hash mismatch"),
        ("wrong_schema", "instrument hash mismatch"),
        ("missing_identity", "returned_model_version"),
    ],
)
def test_instrument_identity_fails_closed(mutation: str, match: str):
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [True] * 5
    )
    if mutation == "wrong_model":
        execution["requested_model_identifier"] = "wrong-model"
    elif mutation == "mixed_model":
        observations[0]["requested_model_identifier"] = "wrong-model"
    elif mutation == "wrong_prompt":
        observations[0]["hashes"] = {
            **observations[0]["hashes"],
            "system_prompt": "sha256:wrong",
        }
    elif mutation == "wrong_schema":
        observations[0]["hashes"] = {
            **observations[0]["hashes"],
            "structured_output_schema": "sha256:wrong",
        }
    else:
        observations[0].pop("returned_model_version")
    with pytest.raises(ValueError, match=match):
        analyze(manifest, instrument, execution, observations, manipulations)


def test_correct_instrument_identity_passes():
    assert analyze(*_dataset([True] * 5, [True] * 5))["execution_validation"]["valid"]


def test_pricing_is_reported_but_does_not_affect_scientific_verdict():
    first = _dataset([True] * 5, [False, False, True, True, True])
    second = _dataset([True] * 5, [False, False, True, True, True])
    second[2]["pricing"] = {
        "source": "provider official price schedule",
        "effective_date": "2027-01-01",
        "input_usd_per_million_tokens": 99.0,
        "output_usd_per_million_tokens": 199.0,
    }
    result_a = analyze(*first)
    result_b = analyze(*second)
    assert (
        result_a["frozen_primary_results"]["verdict"]
        == result_b["frozen_primary_results"]["verdict"]
    )
    assert (
        result_a["operational_results"]["pricing"]
        != result_b["operational_results"]["pricing"]
    )
    assert result_b["operational_results"]["total_provider_cost_usd"] == pytest.approx(
        0.1
    )


def test_unavailable_pricing_is_null_and_non_gating():
    dataset = _dataset([True] * 5, [False, False, True, True, True])
    dataset[2]["pricing"] = {"status": "UNAVAILABLE", "source_id": None}
    for item in dataset[3]:
        item.update(
            pricing_status="UNAVAILABLE",
            pricing_source_id=None,
            provider_cost_usd=None,
        )
    result = analyze(*dataset)
    assert result["operational_results"]["total_provider_cost_usd"] is None
    assert result["frozen_primary_results"]["verdict"].startswith(
        "RQ2_PRIMARY_COMPLETE"
    )
    assert "evidence_completeness" not in result["secondary_results"]


@pytest.mark.parametrize(
    "mutation,match",
    [
        ("missing_pair", "missing or duplicate"),
        ("duplicate_pair", "missing or duplicate"),
        ("invalid_manipulation", "failed manipulation"),
    ],
)
def test_invalid_primary_data_is_rejected(mutation: str, match: str):
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [True] * 5
    )
    if mutation == "missing_pair":
        observations.pop()
    elif mutation == "duplicate_pair":
        observations.append(dict(observations[-1]))
    elif mutation == "invalid_manipulation":
        manipulations[0]["deterministic_replay"] = False
    with pytest.raises(ValueError, match=match):
        analyze(manifest, instrument, execution, observations, manipulations)


def test_terminal_incomplete_run_is_inconclusive_without_treatment_estimate():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [True] * 5
    )
    execution.update({"execution_complete": False, "requests_failed": 1})
    result = analyze(
        manifest, instrument, execution, observations[:-1], manipulations[:-1]
    )
    assert result["frozen_primary_results"] == {
        "computed": False,
        "verdict": "RQ2_PRIMARY_INCONCLUSIVE_EXECUTION_FAILURE",
    }
    markdown = _markdown(result)
    assert "## Limitations and scope" in markdown
    assert "minimum 29.821 seconds" in markdown
    assert "## Manipulation checks" in markdown
    assert "## Final frozen verdict" in markdown


def test_duplicate_capture_in_manifest_is_rejected():
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [True] * 5
    )
    manifest["events"][1]["t0"]["capture_id"] = manifest["events"][0]["t0"][
        "capture_id"
    ]
    document = dict(manifest)
    document.pop("manifest_sha256")
    manifest["manifest_sha256"] = sha256_bytes(canonical_json(document))
    execution["event_manifest_sha256"] = manifest["manifest_sha256"]
    for item in manipulations:
        item["event_manifest_sha256"] = manifest["manifest_sha256"]
    with pytest.raises(ValueError, match="reuses a capture"):
        analyze(manifest, instrument, execution, observations, manipulations)


def test_sql_case_is_separate_from_primary():
    args = _dataset([True] * 5, [True] * 5)
    sql = [
        _observation("sql-case", "durable", True),
        _observation("sql-case", "reconstruction", False),
    ]
    result = analyze(*args, sql)
    assert (
        result["frozen_primary_results"]["durable_minus_reconstruction_correctness"]
        == 0
    )
    assert result["sql_case_study"]["included_in_primary"] is False
    assert result["sql_case_study"]["durable_correct"] is True


def _write_run(root: Path):
    manifest, instrument, execution, observations, manipulations = _dataset(
        [True] * 5, [False, False, True, True, True]
    )
    (root / "observations").mkdir(parents=True)
    (root / "manipulations").mkdir()
    (root / "EVENT_MANIFEST.json").write_text(json.dumps(manifest))
    (root / "INSTRUMENT_CONTRACT.json").write_text(json.dumps(instrument))
    (root / "EXECUTION_RECORD.json").write_text(json.dumps(execution))
    for index, item in enumerate(observations):
        target = root / "observations" / f"{index:03d}"
        target.mkdir()
        (target / "completion.json").write_text(json.dumps(item))
    for item in manipulations:
        (root / "manipulations" / f"{item['event_id']}.json").write_text(
            json.dumps(item)
        )
    authoritative = root.parent / "authoritative.json"
    authoritative.write_text(json.dumps(manifest))
    authoritative_instrument = root.parent / "authoritative-instrument.json"
    authoritative_instrument.write_text(json.dumps(instrument))
    _write_provenance(root)
    return authoritative, authoritative_instrument


def _write_provenance(root: Path) -> None:
    path = root / "VIEW_PROVENANCE.json"
    path.unlink(missing_ok=True)
    stage_b = compat._load(compat.STAGE_B_CONTRACT)
    path.write_text(
        json.dumps(
            {
                "compatibility_payload_hash": compatibility_payload_hash(root),
                "contract_payload_sha256": compat.contract_identity(),
                "source_stage_b_instrument_sha256": compat.stage_b_identity(stage_b),
            }
        )
    )


def test_filesystem_finalizer_is_read_only_and_refuses_overwrite(tmp_path: Path):
    run = tmp_path / "run"
    authoritative, authoritative_instrument = _write_run(run)
    before = {
        path.relative_to(run / "observations"): path.read_bytes()
        for path in (run / "observations").rglob("*")
        if path.is_file()
    }
    result = finalize(
        run,
        authoritative,
        authoritative_instrument,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
    )
    after = {
        path.relative_to(run / "observations"): path.read_bytes()
        for path in (run / "observations").rglob("*")
        if path.is_file()
    }
    assert before == after
    assert result["observation_tree"]["unchanged"]
    assert (run / "results/RQ2_PRIMARY_RESULT.json").exists()
    assert (run / "results/RQ2_PRIMARY_RESULT.md").exists()
    with pytest.raises(FileExistsError):
        finalize(
            run,
            authoritative,
            authoritative_instrument,
            lambda: datetime(2026, 1, 1, tzinfo=UTC),
        )


@pytest.mark.parametrize(
    "durable,reconstruction,verdict",
    [
        (
            [True] * 5,
            [False, False, True, True, True],
            "RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE",
        ),
        (
            [False, False, True, True, True],
            [True] * 5,
            "RQ2_PRIMARY_COMPLETE_FAVORS_RECONSTRUCTION",
        ),
        (
            [True, False, True, False, True],
            [True, False, True, False, True],
            "RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE",
        ),
    ],
)
def test_markdown_contract_and_timing_limitation_for_every_verdict(
    tmp_path: Path, durable: list[bool], reconstruction: list[bool], verdict: str
):
    run = tmp_path / "run"
    authoritative, authoritative_instrument = _write_run(run)
    manifest, instrument, execution, observations, manipulations = _dataset(
        durable, reconstruction
    )
    (run / "EVENT_MANIFEST.json").write_text(json.dumps(manifest))
    (run / "INSTRUMENT_CONTRACT.json").write_text(json.dumps(instrument))
    (run / "EXECUTION_RECORD.json").write_text(json.dumps(execution))
    authoritative.write_text(json.dumps(manifest))
    authoritative_instrument.write_text(json.dumps(instrument))
    for path in (run / "observations").glob("*/completion.json"):
        path.unlink()
    for index, item in enumerate(observations):
        target = run / "observations" / f"{index:03d}"
        target.mkdir(exist_ok=True)
        (target / "completion.json").write_text(json.dumps(item))
    for path in (run / "manipulations").glob("*.json"):
        path.unlink()
    for item in manipulations:
        (run / "manipulations" / f"{item['event_id']}.json").write_text(
            json.dumps(item)
        )
    _write_provenance(run)

    result = finalize(
        run,
        authoritative,
        authoritative_instrument,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
    )
    markdown = (run / "results/RQ2_PRIMARY_RESULT.md").read_text()
    required_sections = (
        "## Execution validity and completeness",
        "## Manipulation checks",
        "## Frozen primary result",
        "## Paired and matched outcome summary",
        "## Secondary outcomes",
        "## Operational results",
        "## Statistical descriptive exact-test result",
        "## Bounded SQL case-study result",
        "## Limitations and scope",
        "## Exploratory findings",
        "## Integrity, immutability, and provenance",
        "## Final frozen verdict",
    )
    assert all(section in markdown for section in required_sections)
    assert "minimum 29.821 seconds" in markdown
    assert "median 110.712 seconds" in markdown
    assert "maximum 408196.277 seconds (~4.72 days)" in markdown
    assert "24/25 events under 180 seconds" in markdown
    assert "2 capture batches; 1 cross-batch event" in markdown
    assert "does not establish long-term durability" in markdown
    assert (
        "does not test retention expiration, log loss, PostgreSQL drift, or external-reference decay"
        in markdown
    )
    assert "pricing metadata:" in markdown
    assert f"Final verdict: `{verdict}`" in markdown
    assert result["frozen_primary_results"]["verdict"] == verdict


def test_nonprimary_qualification_artifacts_are_not_consumed(tmp_path: Path):
    run = tmp_path / "run"
    authoritative, authoritative_instrument = _write_run(run)
    excluded = run / "observations" / "qualification-foreign"
    excluded.mkdir(parents=True)
    foreign = _observation("qualification-event", "durable", True)
    (excluded / "completion.json").write_text(json.dumps(foreign))
    with pytest.raises(ValueError, match="compatibility payload hash mismatch"):
        finalize(
            run,
            authoritative,
            authoritative_instrument,
            lambda: datetime(2026, 1, 1, tzinfo=UTC),
        )
