# Capture policy v0.2

Executed `run_results.results[].unique_id` values seed a lexically sorted breadth-first walk over dbt `depends_on.nodes`. Walking stops at `resource_type=source`, a visited-ID cycle guard, depth 8, or 64 captured nodes. Source boundaries are operationally meaningful terminal inputs; the two safety limits bound malformed/extreme graphs. Missing nodes and either exhausted limit emit diagnostic-visible neutral traversal notices and audit counts. No descendants or unrelated branches are added.

Airflow and PostgreSQL bounds remain run-ID and captured-relation scoped. Logs retain at most 400 matching lines/32 KiB with explicit truncation. Selection receives no scenario, truth, diagnosis, treatment, or case identity.

Every expected top-level artifact is absence-tolerant. An unavailable artifact is omitted from canonical evidence and represented by `{source, artifact, status: unavailable, reason}`. A present empty object/list/string remains materialized as an empty artifact and has no absence gap. Truncation is separate capture state; collection failure uses a distinct `reason`. No empty placeholder is manufactured for a missing observation.
