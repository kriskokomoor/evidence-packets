# Source rules

| Source | Inclusion rule | Fixed bound | Intentionally excluded | Provenance/audit |
|---|---|---|---|---|
| dbt run results | Exact invocation artifact; all returned results | Native artifact size | Other invocations | invocation ID, path/hash/bytes |
| dbt manifest | Executed/tested result IDs plus one direct parent/source hop | parent depth 1; child depth 0 | macros, docs, unrelated nodes, grandparents, children | original hash/bytes, captured and excluded node counts; clearly labeled slice |
| compiled SQL | Fields/path on executed selected nodes | selected nodes only | compiled code for unrelated nodes | unique ID and original/compiled path |
| Airflow state | Exact DAG run and its task instances/attempts | one run ID | other DAG runs/history | run/task/attempt IDs and timestamps |
| Airflow logs | Exact run-ID matches in start/end ±60 seconds | 400 lines and 32,768 bytes, deterministic head/tail | nonmatching history and overflow | original/matching/captured counts, hash, truncation flag |
| PostgreSQL | Objects named by captured dbt nodes/parents | referenced objects only | full catalog, unrelated relations/data | qualified relation names, observation time, explicit gaps |
| runtime/config | Versions, target, thread/deployment identifiers needed to interpret execution | compact allowlist | secrets and unrelated environment dump | source identity and capture timestamp |
| derived metadata | Canonical paths, hashes, counts, coverage | deterministic derivation only | diagnosis/ground truth | policy ID and derivation rules |

An absent artifact produces `{source, artifact, status: unavailable, reason}` in both treatments. Absence is not itself interpreted as an incident.

