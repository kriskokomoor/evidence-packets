# Level C reference stack and reruns

This experiment uses the existing Docker Airflow 3.2.2 and PostgreSQL 16.2 services,
isolated by the `evidence_benchmark` database/role, `evidence_benchmark_source` schema,
repository-local dbt project, and `evidence_benchmark_level_c` DAG. The Airflow worker
runs dbt Core 1.11.5 with dbt-postgres 1.10.0 and Python 3.12.13. No existing application
schema or DAG is modified.

## Configuration and secrets

Create a disposable database role and database using a locally chosen password. Pass it
only at runtime as `EVIDENCE_BENCHMARK_PG_PASSWORD`; do not commit it. The dbt profile
contains environment-variable references only. Required variables are:

```text
EVIDENCE_BENCHMARK_PG_HOST
EVIDENCE_BENCHMARK_PG_PORT
EVIDENCE_BENCHMARK_PG_USER
EVIDENCE_BENCHMARK_PG_PASSWORD
EVIDENCE_BENCHMARK_PG_DATABASE
EVIDENCE_PACKETS_DSN
```

Apply `sql/001_evidence_packets.sql`, `002_evidence_ingestion_foundation.sql`, and
`003_rename_legacy_packet_objects.sql` to the disposable database. Create
`evidence_benchmark_source.input_rows` with two non-sensitive rows and ensure
`evidence_benchmark_source.intentionally_absent` does not exist.

Run an individual experiment with Airflow's real task lifecycle:

```text
AIRFLOW__CORE__DAGS_FOLDER=/opt/airflow/evidence-packets/research/benchmark/level_c/reference/dags \
airflow dags test -f /opt/airflow/evidence-packets/research/benchmark/level_c/reference/dags/evidence_benchmark_level_c.py \
  -c '<runtime JSON configuration>' evidence_benchmark_level_c
```

Then assemble the new dbt collection run, invoke `build_artifacts.py`, and retain the
phase-specific packet/result. Baseline must be captured before using the bounded
cross-source collector.

Teardown drops only the `evidence_benchmark` database and role after terminating its
sessions. Generated dbt targets are disposable. Approximate resources are one Airflow
task slot, one dbt thread, under 100 MB of benchmark database storage, and about 30–40
seconds per scenario on the observed host.

The harness establishes faults and launches normal collection. It does not read expected
evidence, insert observations, or repair packets. `build_artifacts.py` reads preserved dbt
packets, terminal Airflow task states from bounded logs, and a direct bounded PostgreSQL
probe captured in `collector_inputs/postgres-observation.json`.

