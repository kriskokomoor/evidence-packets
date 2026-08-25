#!/usr/bin/env python3
"""Generate three fresh synthetic capture-policy qualification cases, never study data."""

from __future__ import annotations

import json
from pathlib import Path

from capture import QUALIFICATION_MARK, capture, presentations

ROOT = Path(__file__).parent
OUT = ROOT / "qualification"
RUN_ID = "local-capture-qualification-2026-08-24"


def manifest(sql: str) -> dict:
    return {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
            "dbt_version": "1.11.5",
            "project_name": "local_capture_qualification",
        },
        "nodes": {
            "model.local_capture.customer_daily": {
                "unique_id": "model.local_capture.customer_daily",
                "resource_type": "model",
                "name": "customer_daily",
                "database": "qualification",
                "schema": "analytics",
                "identifier": "customer_daily",
                "original_file_path": "models/customer_daily.sql",
                "compiled_path": "target/compiled/local_capture/models/customer_daily.sql",
                "compiled_code": sql,
                "config": {"materialized": "table"},
                "depends_on": {"nodes": ["source.local_capture.customer_events"]},
            },
            "model.local_capture.unrelated_history": {
                "unique_id": "model.local_capture.unrelated_history",
                "resource_type": "model",
                "name": "unrelated_history",
                "database": "qualification",
                "schema": "analytics",
                "identifier": "unrelated_history",
                "compiled_code": "select * from archive.unrelated",
                "depends_on": {"nodes": []},
            },
        },
        "sources": {
            "source.local_capture.customer_events": {
                "unique_id": "source.local_capture.customer_events",
                "resource_type": "source",
                "source_name": "raw",
                "name": "customer_events",
                "database": "qualification",
                "schema": "raw",
                "identifier": "customer_events",
                "columns": {
                    "customer_id": {"name": "customer_id", "data_type": "bigint"},
                    "event_at": {"name": "event_at", "data_type": "timestamp"},
                },
                "depends_on": {"nodes": []},
            }
        },
        "macros": {
            f"macro.package.unrelated_{i}": {
                "unique_id": f"macro.package.unrelated_{i}",
                "macro_sql": "{% macro helper() %} select 1 {% endmacro %}",
            }
            for i in range(40)
        },
    }


SQL = "select customer_id, date_trunc('day', event_at) event_day, count(*) event_count from raw.customer_events group by 1, 2"
CASES = {
    "case-01": {
        "truth": "nominal/no-known-defect",
        "status": "success",
        "message": None,
        "exit": 0,
        "state": "success",
        "source_exists": True,
        "target_exists": True,
        "event": "Completed successfully PASS=3 WARN=0 ERROR=0 SKIP=0 TOTAL=3",
    },
    "case-02": {
        "truth": "dbt SQL/execution failure",
        "status": "error",
        "message": "syntax error at or near FROM; LINE 3: FROM FROM raw.customer_events",
        "exit": 1,
        "state": "failed",
        "source_exists": True,
        "target_exists": False,
        "event": "Database Error in model customer_daily: syntax error at or near FROM; compiled code target/run/local_capture/models/customer_daily.sql",
    },
    "case-03": {
        "truth": "missing PostgreSQL relation",
        "status": "error",
        "message": "relation raw.customer_events does not exist",
        "exit": 1,
        "state": "failed",
        "source_exists": False,
        "target_exists": False,
        "event": "Database Error in model customer_daily: relation raw.customer_events does not exist",
    },
}


def make_bundle(case_id: str, c: dict) -> dict:
    run_id = f"{RUN_ID}-{case_id}"
    lines = [
        f"2026-08-24T12:00:{i:02d}Z run_id={run_id} task_id=dbt_build try_number=1 {text}"
        for i, text in enumerate(
            [
                "state=running command='dbt build --select customer_daily --target qualification'",
                "Found 1 model, 2 tests",
                c["event"],
                f"command exited returncode={c['exit']} state={c['state']}",
            ]
        )
    ]
    lines += [
        f"2026-08-24T11:00:{i:02d}Z run_id=unrelated-history ignored line {i}"
        for i in range(80)
    ]
    run_result = {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/run-results/v6.json",
            "dbt_version": "1.11.5",
            "invocation_id": run_id,
        },
        "elapsed_time": 4.2,
        "args": {
            "which": "build",
            "select": ["customer_daily"],
            "target": "qualification",
        },
        "results": [
            {
                "unique_id": "model.local_capture.customer_daily",
                "status": c["status"],
                "message": c["message"],
                "execution_time": 0.31 if c["exit"] else 2.81,
                "failures": None,
                "adapter_response": {
                    "code": c["status"],
                    "rows_affected": 1842 if c["target_exists"] else -1,
                },
                "timing": [
                    {
                        "name": "compile",
                        "started_at": "2026-08-24T12:00:01Z",
                        "completed_at": "2026-08-24T12:00:02Z",
                    },
                    {
                        "name": "execute",
                        "started_at": "2026-08-24T12:00:02Z",
                        "completed_at": "2026-08-24T12:00:04Z",
                    },
                ],
            }
        ],
    }
    observations = {
        "qualification.raw.customer_events": {
            "exists": c["source_exists"],
            "catalog_lookup_rows": 1 if c["source_exists"] else 0,
            "columns": [
                {"name": "customer_id", "type": "bigint"},
                {"name": "event_at", "type": "timestamp without time zone"},
            ],
            "observed_at": "2026-08-24T12:00:06Z",
        },
        "qualification.analytics.customer_daily": {
            "exists": c["target_exists"],
            "catalog_lookup_rows": 1 if c["target_exists"] else 0,
            "columns": [
                {"name": "customer_id", "type": "bigint"},
                {"name": "event_day", "type": "timestamp without time zone"},
                {"name": "event_count", "type": "bigint"},
            ]
            if c["target_exists"]
            else [],
            "observed_at": "2026-08-24T12:00:06Z",
        },
    }
    return {
        "designation": QUALIFICATION_MARK,
        "execution": {
            "run_id": run_id,
            "started_at": "2026-08-24T12:00:00Z",
            "ended_at": "2026-08-24T12:00:06Z",
            "command": "dbt build --select customer_daily --target qualification",
        },
        "dbt_manifest": manifest(
            SQL if case_id != "case-02" else SQL.replace(" from ", " from from ")
        ),
        "dbt_run_results": run_result,
        "airflow_run": {
            "dag_id": "local_capture_qualification",
            "run_id": run_id,
            "state": c["state"],
            "start_date": "2026-08-24T12:00:00Z",
            "end_date": "2026-08-24T12:00:06Z",
        },
        "airflow_task_instances": [
            {
                "task_id": "dbt_build",
                "state": c["state"],
                "try_number": 1,
                "max_tries": 0,
                "duration_seconds": 6,
                "returncode": c["exit"],
            }
        ],
        "airflow_log": "\n".join(lines) + "\n",
        "postgres_observations": observations,
        "runtime_metadata": {
            "dbt_version": "1.11.5",
            "adapter": "postgres=1.10.0",
            "postgres_server_version": "16",
            "threads": 1,
            "target": "qualification",
        },
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for case_id, c in CASES.items():
        case_dir = OUT / case_id
        case_dir.mkdir(exist_ok=True)
        bundle = make_bundle(case_id, c)
        bounded = capture(bundle, "2026-08-24T12:00:07Z")
        conventional, packet, equivalence = presentations(bounded)
        for name, value in (
            ("source-bundle.json", bundle),
            ("bounded-capture.json", bounded),
            ("conventional.json", conventional),
            ("packet.json", packet),
            ("equivalence.json", equivalence),
        ):
            (case_dir / name).write_text(
                json.dumps(value, indent=2, sort_keys=True) + "\n"
            )
        (case_dir / ".truth.json").write_text(
            json.dumps(
                {"designation": QUALIFICATION_MARK, "intended_condition": c["truth"]},
                indent=2,
            )
            + "\n"
        )


if __name__ == "__main__":
    main()
