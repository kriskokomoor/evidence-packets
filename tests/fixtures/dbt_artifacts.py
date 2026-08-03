from __future__ import annotations

import json
from pathlib import Path

SCHEMA = (
    Path(__file__).parents[2]
    / "src/evidence_packets/schemas/evidence-packet.schema.json"
)


def artifact_pair(
    invocation_id: str = "fixture-invocation",
    *,
    statuses: tuple[str, ...] = ("success", "pass"),
    databases: tuple[str, ...] = ("analytics",),
    schemas: tuple[str, ...] = ("marts",),
    secret: str = "fixture-secret-never-store",
) -> tuple[dict, dict]:
    nodes = {}
    results = []
    for index, status in enumerate(statuses):
        resource_type = "test" if status in {"pass", "fail", "warn"} else "model"
        unique_id = f"{resource_type}.fixture.node_{index}"
        database = databases[min(index, len(databases) - 1)]
        schema = schemas[min(index, len(schemas) - 1)]
        nodes[unique_id] = {
            "unique_id": unique_id,
            "resource_type": resource_type,
            "name": f"node_{index}",
            "package_name": "fixture",
            "database": database,
            "schema": schema,
            "alias": f"node_{index}",
            "relation_name": f'"{database}"."{schema}"."node_{index}"',
            "original_file_path": f"models/node_{index}.sql",
            "compiled_code": "select 1",
            "config": {"severity": "warn" if status == "warn" else "error"},
            "depends_on": {"nodes": []},
        }
        results.append(
            {
                "unique_id": unique_id,
                "status": status,
                "message": None,
                "execution_time": 0.1,
                "thread_id": "Thread-1",
                "timing": [
                    {
                        "name": "compile",
                        "started_at": "2026-01-01T00:00:00Z",
                        "completed_at": "2026-01-01T00:00:00.010Z",
                    },
                    {
                        "name": "execute",
                        "started_at": "2026-01-01T00:00:00.010Z",
                        "completed_at": "2026-01-01T00:00:00.100Z",
                    },
                ],
                "adapter_response": {
                    "code": "SELECT",
                    "rows_affected": 1,
                    "_message": "SELECT 1",
                },
                "failures": (
                    1
                    if status in {"fail", "warn"}
                    else 0
                    if resource_type == "test"
                    else None
                ),
            }
        )
    manifest = {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
            "dbt_version": "1.11.5",
            "project_name": "fixture_project",
            "adapter_type": "postgres",
        },
        "nodes": nodes,
    }
    run_results = {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/run-results/v6.json",
            "dbt_version": "1.11.5",
            "invocation_id": invocation_id,
            "generated_at": "2026-01-01T00:00:00.100Z",
        },
        "args": {
            "which": "build",
            "target": "fixture_dev",
            "select": ["fixture"],
            "vars": {"password": secret},
            "password": secret,
            "printer_width": 80,
        },
        "elapsed_time": 0.1,
        "results": results,
    }
    return manifest, run_results


def write_artifacts(target: Path, *args, optional: str = "missing", **kwargs) -> None:
    manifest, run_results = artifact_pair(*args, **kwargs)
    target.mkdir(parents=True, exist_ok=True)
    (target / "manifest.json").write_text(json.dumps(manifest))
    (target / "run_results.json").write_text(json.dumps(run_results))
    if optional == "captured":
        (target / "catalog.json").write_text(
            json.dumps({"metadata": {"dbt_schema_version": "catalog-v1"}})
        )
        (target / "sources.json").write_text(
            json.dumps({"metadata": {"dbt_schema_version": "sources-v3"}})
        )
    elif optional == "invalid":
        (target / "catalog.json").write_text("{invalid")
