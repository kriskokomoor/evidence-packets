import importlib.util
from pathlib import Path

import pytest

P = Path(__file__).parents[2] / "research/rq1_local/v02/protocol.py"
S = importlib.util.spec_from_file_location("v02", P)
m = importlib.util.module_from_spec(S)
S.loader.exec_module(m)


def topology(limit=64, depth=8):
    nodes = {
        "model.p.mart": {
            "unique_id": "model.p.mart",
            "resource_type": "model",
            "name": "mart",
            "schema": "a",
            "depends_on": {"nodes": ["model.p.int"]},
        },
        "model.p.int": {
            "unique_id": "model.p.int",
            "resource_type": "model",
            "name": "int",
            "schema": "a",
            "depends_on": {"nodes": ["model.p.stg"]},
        },
        "model.p.stg": {
            "unique_id": "model.p.stg",
            "resource_type": "model",
            "name": "stg",
            "schema": "a",
            "depends_on": {"nodes": ["source.p.raw"]},
        },
        "model.p.other": {
            "unique_id": "model.p.other",
            "resource_type": "model",
            "name": "other",
            "schema": "x",
            "depends_on": {"nodes": []},
        },
    }
    man = {
        "nodes": nodes,
        "sources": {
            "source.p.raw": {
                "unique_id": "source.p.raw",
                "resource_type": "source",
                "name": "raw",
                "schema": "r",
                "depends_on": {"nodes": []},
            }
        },
    }
    return m.manifest_slice(
        man,
        {"results": [{"unique_id": "model.p.mart"}]},
        max_nodes=limit,
        max_depth=depth,
    )


def test_two_level_grading_is_independent_and_not_prose_search():
    truth = {
        "execution_outcome": "dbt-sql-execution-failure",
        "root_cause": "missing-postgresql-relation",
    }
    out = {**truth, "reasoning_summary": "invalid-sql nominal-execution"}
    assert m.grade(truth, out) == {
        "execution_outcome_correct": True,
        "root_cause_correct": True,
        "contract_correct": True,
    }
    out["root_cause"] = "invalid-sql"
    assert (
        m.grade(truth, out)["execution_outcome_correct"]
        and not m.grade(truth, out)["root_cause_correct"]
    )


def test_multihop_deterministic_excludes_unrelated_and_notices_bound():
    a, _audit = topology()
    b, _ = topology()
    assert a == b
    assert set(a["entries"]) == {
        "model.p.mart",
        "model.p.int",
        "model.p.stg",
        "source.p.raw",
    }
    assert "model.p.other" not in a["entries"]
    bounded, _ = topology(limit=2)
    assert any(
        n["type"] == "manifest-traversal-truncated"
        for n in bounded["traversal_notices"]
    )
    depth_bounded, _ = topology(depth=1)
    notice = next(
        n for n in depth_bounded["traversal_notices"] if n["reason"] == "maximum_depth"
    )
    assert notice["limit"] == 1 and notice["at_unique_id"] == "model.p.int"
    assert "model.p.other" not in depth_bounded["entries"]


def complete_bundle():
    return {
        "execution": {"run_id": "opaque-run"},
        "dbt_run_results": {"metadata": {"invocation_id": "opaque-run"}, "results": []},
        "dbt_manifest": {"metadata": {}, "nodes": {}, "sources": {}},
        "airflow_log": "",
        "airflow_run": {"run_id": "opaque-run", "state": "failed"},
        "airflow_task_instances": [],
        "postgres_observations": {},
        "runtime_metadata": {},
    }


@pytest.mark.parametrize(
    "missing,artifact",
    [
        ("dbt_run_results", "run_results.json"),
        ("dbt_manifest", "manifest.json"),
        ("airflow_log", "task-log"),
        ("airflow_task_instances", "task-instances"),
    ],
)
def test_missing_top_level_artifacts_become_equivalent_gaps(missing, artifact):
    bundle = complete_bundle()
    bundle.pop(missing)
    captured = m.capture(bundle)
    conventional, packet, eq = m.presentations(captured)
    assert any(g["artifact"] == artifact for g in captured["capture_gaps"])
    assert (
        conventional["source_oriented_material"]["capture_gaps"]
        == packet["capture_state"]["gaps"]
    )
    assert eq["source_to_packet_coverage"] == eq["packet_to_source_coverage"] == 1


def test_configured_depth_exhaustion_is_visible_and_equivalent_in_both_views():
    bundle = complete_bundle()
    nodes = {}
    for index in range(11):
        uid = f"model.p.n{index}"
        parent = f"model.p.n{index + 1}" if index < 10 else "source.p.raw"
        nodes[uid] = {
            "unique_id": uid,
            "resource_type": "model",
            "name": f"n{index}",
            "schema": "s",
            "depends_on": {"nodes": [parent]},
        }
    nodes["model.p.unrelated"] = {
        "unique_id": "model.p.unrelated",
        "resource_type": "model",
        "name": "unrelated",
        "schema": "x",
        "depends_on": {"nodes": []},
    }
    bundle["dbt_manifest"] = {
        "nodes": nodes,
        "sources": {
            "source.p.raw": {
                "unique_id": "source.p.raw",
                "resource_type": "source",
                "name": "raw",
                "schema": "r",
                "depends_on": {"nodes": []},
            }
        },
    }
    bundle["dbt_run_results"] = {"results": [{"unique_id": "model.p.n0"}]}
    captured = m.capture(bundle)
    notices = captured["evidence"]["dbt"]["manifest_slice"]["traversal_notices"]
    notice = next(n for n in notices if n["reason"] == "maximum_depth")
    assert notice["limit"] == 8 and notice["at_unique_id"] == "model.p.n8"
    assert (
        "model.p.unrelated"
        not in captured["evidence"]["dbt"]["manifest_slice"]["entries"]
    )
    conventional, packet, eq = m.presentations(captured)
    assert notice in packet["capture_state"]["truncations"]
    assert (
        conventional["source_oriented_material"]["evidence"]["dbt"]["manifest_slice"][
            "traversal_notices"
        ]
        == notices
    )
    assert eq["source_to_packet_coverage"] == eq["packet_to_source_coverage"] == 1


def test_multiple_missing_preflight_artifacts_and_present_empty_are_distinct():
    preflight = {
        "execution": {"run_id": "opaque-run"},
        "airflow_run": {"run_id": "opaque-run", "state": "failed"},
        "airflow_task_instances": [],
        "airflow_log": "preflight stopped\n",
        "runtime_metadata": {},
    }
    captured = m.capture(preflight)
    assert (
        "run_results" not in captured["evidence"]["dbt"]
        and "manifest_slice" not in captured["evidence"]["dbt"]
    )
    assert {g["artifact"] for g in captured["capture_gaps"]} >= {
        "run_results.json",
        "manifest.json",
        "relation-observations",
    }
    assert captured["evidence"]["airflow"]["task_instances"] == []
    assert not any(g["artifact"] == "task-instances" for g in captured["capture_gaps"])
    conventional, packet, eq = m.presentations(captured)
    assert (
        conventional["source_oriented_material"]["capture_gaps"]
        == packet["capture_state"]["gaps"]
    )
    assert eq["source_to_packet_coverage"] == eq["packet_to_source_coverage"] == 1


def test_grouped_packet_preserves_identity_and_relationship_traceability():
    basis = {
        "evidence": {
            "execution": {"run_id": "opaque"},
            "airflow": {
                "dag_run": {"run_id": "opaque"},
                "task_instances": [],
                "task_log": {"log_truncated": False},
            },
            "dbt": {
                "run_results": {"metadata": {"invocation_id": "opaque"}, "results": []},
                "manifest_slice": {"entries": {}, "traversal_notices": []},
            },
            "postgresql": {"observations": []},
            "runtime": {
                "same": "x",
                "also": "x",
                "null": None,
                "false": False,
                "zero": 0,
                "empty": [],
                "escaped/~": 1,
            },
        },
        "capture_gaps": [],
    }
    c = {
        "evidence": basis["evidence"],
        "capture_gaps": [],
        "canonical_evidence_sha256": m.digest(basis),
    }
    conv, packet, eq = m.presentations(c)
    assert conv["canonical_evidence_sha256"] == packet["canonical_evidence_sha256"]
    assert (
        eq["source_to_packet_coverage"] == eq["packet_to_source_coverage"] == 1
        and eq["relationships_traceable"]
    )
    facts = [f for g in packet["materials"] for f in g["facts"]]
    assert len([f for f in facts if f["value"] == "x"]) == 2
    assert any("~0" in f["pointer"] and "~1" in f["pointer"] for f in facts)


def test_scenario_blind_and_no_visible_case_ids_and_fresh_context_config():
    source = P.read_text().lower()
    assert not any(x in source for x in ("case-01", "ground_truth", "fault_class"))
    runner = (P.parent / "run_qualification.py").read_text()
    assert (
        '"messages": [{"role": "user"' in runner
        and 'planned_requests": 6' not in runner
    )


def test_rss_telemetry_observes_process_tree():
    runner = (P.parent / "run_qualification.py").read_text()
    assert "rss_tree_bytes" in runner and 'Path("/proc")' in runner
