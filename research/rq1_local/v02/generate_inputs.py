#!/usr/bin/env python3
import hashlib
import json
from pathlib import Path

from protocol import MARK, capture, leakage_scan, presentations

ROOT = Path(__file__).parent
INPUTS = ROOT / "qualification-inputs"
CASES = [
    (
        "q-a7f3",
        "run-8f14e45f",
        {"execution_outcome": "nominal-execution", "root_cause": "none-identified"},
        "success",
        None,
        True,
        True,
    ),
    (
        "q-b91c",
        "run-45c48cce",
        {"execution_outcome": "dbt-sql-execution-failure", "root_cause": "invalid-sql"},
        "error",
        "syntax error at or near FROM; compiled SQL contains FROM FROM",
        True,
        False,
    ),
    (
        "q-c28d",
        "run-d3d94468",
        {
            "execution_outcome": "dbt-sql-execution-failure",
            "root_cause": "missing-postgresql-relation",
        },
        "error",
        "relation raw.customer_events does not exist",
        False,
        False,
    ),
]
SQL = "select customer_id, date_trunc('day', event_at) event_day, count(*) event_count from raw.customer_events group by 1,2"


def bundle(run, status, message, source_exists, target_exists):
    model_sql = (
        SQL.replace(" from ", " from from ") if message and "syntax" in message else SQL
    )
    nodes = {
        "model.ops.customer_daily": {
            "unique_id": "model.ops.customer_daily",
            "resource_type": "model",
            "name": "customer_daily",
            "database": "qualification",
            "schema": "analytics",
            "identifier": "customer_daily",
            "compiled_code": model_sql,
            "depends_on": {"nodes": ["model.ops.customer_events_int"]},
        },
        "model.ops.customer_events_int": {
            "unique_id": "model.ops.customer_events_int",
            "resource_type": "model",
            "name": "customer_events_int",
            "database": "qualification",
            "schema": "intermediate",
            "identifier": "customer_events_int",
            "compiled_code": "select * from {{ ref('customer_events_stg') }}",
            "depends_on": {"nodes": ["model.ops.customer_events_stg"]},
        },
        "model.ops.customer_events_stg": {
            "unique_id": "model.ops.customer_events_stg",
            "resource_type": "model",
            "name": "customer_events_stg",
            "database": "qualification",
            "schema": "staging",
            "identifier": "customer_events_stg",
            "compiled_code": "select * from {{ source('raw','customer_events') }}",
            "depends_on": {"nodes": ["source.ops.customer_events"]},
        },
        "model.ops.unrelated": {
            "unique_id": "model.ops.unrelated",
            "resource_type": "model",
            "name": "unrelated",
            "database": "qualification",
            "schema": "other",
            "identifier": "unrelated",
            "depends_on": {"nodes": []},
        },
    }
    manifest = {
        "metadata": {"dbt_version": "1.11.5", "project_name": "qualification"},
        "nodes": nodes,
        "sources": {
            "source.ops.customer_events": {
                "unique_id": "source.ops.customer_events",
                "resource_type": "source",
                "name": "customer_events",
                "database": "qualification",
                "schema": "raw",
                "identifier": "customer_events",
                "columns": {
                    "customer_id": {"data_type": "bigint"},
                    "event_at": {"data_type": "timestamp"},
                },
                "depends_on": {"nodes": []},
            }
        },
        "macros": {
            f"macro.pkg.{i}": {"macro_sql": "{% macro x() %}select 1{% endmacro %}"}
            for i in range(50)
        },
    }
    rr = {
        "metadata": {"invocation_id": run, "dbt_version": "1.11.5"},
        "args": {
            "which": "build",
            "select": ["customer_daily"],
            "target": "qualification",
        },
        "results": [
            {
                "unique_id": "model.ops.customer_daily",
                "status": status,
                "message": message,
                "execution_time": 2.1,
                "adapter_response": {"rows_affected": 1842 if target_exists else -1},
            }
        ],
    }
    state = "success" if status == "success" else "failed"
    event = (
        "Completed successfully PASS=1 ERROR=0"
        if status == "success"
        else "Database Error: " + message
    )
    log = (
        "\n".join(
            [
                f"2026-08-25T00:00:0{i}Z run_id={run} task=dbt_build {x}"
                for i, x in enumerate(
                    [
                        "state=running",
                        "Found 1 model",
                        event,
                        f"returncode={0 if status == 'success' else 1} state={state}",
                    ]
                )
            ]
        )
        + "\n"
    )
    obs = {}
    for ref, exists in [
        ("qualification.raw.customer_events", source_exists),
        ("qualification.staging.customer_events_stg", source_exists),
        ("qualification.intermediate.customer_events_int", target_exists),
        ("qualification.analytics.customer_daily", target_exists),
    ]:
        obs[ref] = {
            "exists": exists,
            "catalog_lookup_rows": 1 if exists else 0,
            "observed_at": "2026-08-25T00:00:06Z",
        }
    return {
        "execution": {
            "run_id": run,
            "started_at": "2026-08-25T00:00:00Z",
            "ended_at": "2026-08-25T00:00:06Z",
            "command": "dbt build --select customer_daily --target qualification",
        },
        "dbt_manifest": manifest,
        "dbt_run_results": rr,
        "airflow_run": {
            "dag_id": "qualification_pipeline",
            "run_id": run,
            "state": state,
        },
        "airflow_task_instances": [
            {
                "task_id": "dbt_build",
                "state": state,
                "try_number": 1,
                "returncode": 0 if status == "success" else 1,
            }
        ],
        "airflow_log": log,
        "postgres_observations": obs,
        "runtime_metadata": {
            "dbt": "1.11.5",
            "adapter": "postgres=1.10.0",
            "postgres": "16",
            "threads": 1,
        },
    }


def main():
    INPUTS.mkdir(exist_ok=True)
    visible = []
    for folder, run, truth, status, msg, se, te in CASES:
        d = INPUTS / folder
        d.mkdir(exist_ok=True)
        bounded = capture(bundle(run, status, msg, se, te))
        conv, packet, eq = presentations(bounded)
        for name, value in [
            ("canonical.json", bounded),
            ("conventional.json", conv),
            ("packet.json", packet),
            ("equivalence.json", eq),
        ]:
            p = d / name
            model_visible = name in {"conventional.json", "packet.json"}
            rendered = (
                json.dumps(value, sort_keys=True, separators=(",", ":"))
                if model_visible
                else json.dumps(value, indent=2, sort_keys=True)
            )
            p.write_text(rendered + "\n")
            visible.append(p)
        (d / ".truth.json").write_text(
            json.dumps({"designation": MARK, **truth}, indent=2) + "\n"
        )
    ontology = json.loads((ROOT / "ontology-v0.2.json").read_text())
    (ROOT / "leakage-report.json").write_text(
        json.dumps(leakage_scan(visible, ontology), indent=2) + "\n"
    )
    config = [
        ROOT / x
        for x in (
            "diagnostic-prompt-v0.2.txt",
            "diagnostic-schema-v0.2.json",
            "ontology-v0.2.json",
            "policy-v0.2.json",
            "grader-v0.2.json",
            "protocol.py",
            "run_qualification.py",
            "PACKET_TREATMENT_V02.md",
            "RELATIONSHIP_RULES_V02.md",
            "resource-preflight.json",
        )
    ]
    hashes = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(visible + config)
    }
    (ROOT / "qualification-input-hashes.json").write_text(
        json.dumps(
            {
                "status": "INPUTS_FROZEN_FOR_ONE_QUALIFICATION_RUN_NOT_EXPERIMENT_FREEZE",
                "sha256": hashes,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
