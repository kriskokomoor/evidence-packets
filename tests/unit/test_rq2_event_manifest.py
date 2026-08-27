from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from evidence_packets.rq2.event_manifest import (
    BundleCandidate,
    build_manifest,
    select_disjoint,
    write_manifest,
)


def test_current_corpus_produces_25_disjoint_events_from_50_bundles():
    result = build_manifest()
    assert result["eligible_complete_bundles"] == 50
    assert result["event_count"] == 25
    assert result["unique_source_captures"] == 50
    assert result["unique_t0_captures"] == 25
    assert result["unique_tn_captures"] == 25
    assert result["unique_invocation_ids"] == 50
    assert result["ambiguous_order_ties"] == 0
    assert result["unused_eligible_bundles"] == 0
    assert result["temporal_scope"] == {
        "minimum_gap_seconds": 29.820765,
        "median_gap_seconds": 110.711816,
        "maximum_gap_seconds": 408196.276879,
        "events_under_180_seconds": 24,
        "events_total": 25,
        "capture_batches": {
            "2026-08-21": {"source_captures": 25, "span_seconds": 2967.303856},
            "2026-08-26": {"source_captures": 25, "span_seconds": 1722.098293},
        },
        "cross_batch_events": 1,
        "claim_limit": "source-native artifact replacement, predominantly within minutes; not long-delay decay or retention",
    }


def test_events_are_strictly_ordered_coherent_and_never_reuse_captures():
    events = build_manifest()["events"]
    captures, invocations = [], []
    for event in events:
        assert event["t0"]["bundle_time"] < event["tn"]["bundle_time"]
        assert event["t0"]["project_id"] == event["tn"]["project_id"]
        assert event["t0"]["project_dir"] == event["tn"]["project_dir"]
        assert {x["artifact_id"] for x in event["t0"]["artifact_identities"]} == {
            "dbt-manifest", "dbt-run_results"
        }
        assert {x["artifact_id"] for x in event["tn"]["artifact_identities"]} == {
            "dbt-manifest", "dbt-run_results"
        }
        captures.extend((event["t0"]["capture_id"], event["tn"]["capture_id"]))
        invocations.extend((event["t0"]["invocation_id"], event["tn"]["invocation_id"]))
    assert len(captures) == len(set(captures)) == 50
    assert len(invocations) == len(set(invocations)) == 50


def _candidate(**changes) -> BundleCandidate:
    base = BundleCandidate(
        "capture", "0" * 32, "impl", 1, "invocation", "2026-01-01T00:00:00+00:00",
        "2026-01-01T00:00:01+00:00", "project", "name", "postgres", "1.0",
        "/project", "/profiles", ("unit_01",), (), "sha256:inventory",
    )
    return replace(base, **changes)


def test_selector_rejects_duplicate_invocations_and_ambiguous_time():
    first = _candidate()
    with pytest.raises(ValueError, match="duplicate"):
        select_disjoint((first, replace(first, capture_id="1" * 32)))
    second = replace(first, capture_id="1" * 32, invocation_id="second")
    with pytest.raises(ValueError, match="ambiguous"):
        select_disjoint((first, second))


def test_selector_rejects_logical_role_change():
    first = _candidate()
    second = replace(
        first,
        capture_id="1" * 32,
        invocation_id="second",
        bundle_time="2026-01-01T00:00:02+00:00",
        project_id="other-project",
    )
    with pytest.raises(ValueError, match="project_id"):
        select_disjoint((first, second))


def test_selector_partitions_without_rolling_overlap():
    candidates = tuple(
        _candidate(
            capture_id=f"{index:032x}",
            invocation_id=f"invocation-{index}",
            bundle_time=f"2026-01-01T00:00:0{index}+00:00",
        )
        for index in range(5)
    )
    pairs = select_disjoint(candidates)
    assert [(a.invocation_id, b.invocation_id) for a, b in pairs] == [
        ("invocation-0", "invocation-1"),
        ("invocation-2", "invocation-3"),
    ]


def test_manifest_generation_is_deterministic_and_refuses_overwrite(tmp_path: Path):
    assert build_manifest() == build_manifest()
    target = tmp_path / "manifest.json"
    write_manifest(target)
    with pytest.raises(FileExistsError):
        write_manifest(target)
