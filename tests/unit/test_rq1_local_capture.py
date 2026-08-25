import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).parents[2] / "research/rq1_local/capture_policy/capture.py"
spec = importlib.util.spec_from_file_location("rq1_local_capture", MODULE_PATH)
capture_module = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(capture_module)


def bundle():
    run_id = "manual__qualification"
    return {
        "designation": capture_module.QUALIFICATION_MARK,
        "execution": {
            "run_id": run_id,
            "started_at": "2026-08-24T12:00:00Z",
            "ended_at": "2026-08-24T12:01:00Z",
        },
        "dbt_run_results": {
            "results": [{"unique_id": "model.p.child", "status": "success"}]
        },
        "dbt_manifest": {
            "metadata": {"dbt_version": "1.11.5"},
            "nodes": {
                "model.p.child": {
                    "name": "child",
                    "schema": "analytics",
                    "database": "q",
                    "depends_on": {"nodes": ["source.p.raw"]},
                },
                "model.p.unrelated": {
                    "name": "unrelated",
                    "schema": "analytics",
                    "database": "q",
                    "depends_on": {"nodes": []},
                },
            },
            "sources": {
                "source.p.raw": {
                    "name": "events",
                    "identifier": "events",
                    "schema": "raw",
                    "database": "q",
                    "depends_on": {"nodes": []},
                }
            },
        },
        "airflow_log": f"noise\n{run_id} task success\n",
        "airflow_run": {"run_id": run_id, "state": "success"},
        "postgres_observations": {
            "q.analytics.child": {"exists": True},
            "q.raw.events": {"exists": True},
        },
    }


def test_manifest_is_run_scoped_one_parent_hop():
    result = capture_module.capture(bundle(), "2026-08-24T12:02:00Z")
    entries = result["evidence"]["dbt_manifest_slice"]["entries"]
    assert set(entries) == {"model.p.child", "source.p.raw"}
    assert result["excluded_material_audit"][0]["excluded_nodes"] == 1


def test_same_bounded_set_has_bidirectional_coverage():
    result = capture_module.capture(bundle(), "2026-08-24T12:02:00Z")
    conventional, packet, report = capture_module.presentations(result)
    assert conventional["capture_hash"] == packet["capture_hash"]
    assert (
        report["source_to_packet_coverage"]
        == report["packet_to_source_coverage"]
        == 1.0
    )
    assert report["presentation_source_queries"] == {"conventional": 0, "packet": 0}


def test_gaps_and_truncation_are_explicit():
    data = bundle()
    data.pop("dbt_run_results")
    data["airflow_log"] = "\n".join(
        f"manual__qualification line {i}" for i in range(1000)
    )
    result = capture_module.capture(data, "2026-08-24T12:02:00Z")
    assert any(g["artifact"] == "run_results.json" for g in result["collection_gaps"])
    assert result["evidence"]["airflow_log"]["log_truncated"] is True


def test_policy_has_no_scenario_or_truth_branches():
    source = MODULE_PATH.read_text().lower()
    forbidden = [
        "scenario_id",
        "ground_truth",
        "fault_class",
        "missing_relation",
        "sql_failure",
        "nominal_case",
    ]
    assert not [term for term in forbidden if term in source]
