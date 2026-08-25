#!/usr/bin/env python3
"""Generate exactly three synthetic, permanently non-study qualification cases."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
MARK = "LOCAL MODEL QUALIFICATION — NOT RQ1 STUDY DATA"
COMMON = """[AIRFLOW DAG SOURCE]
dag_id=warehouse_refresh; schedule=None; catchup=False
tasks: preflight >> dbt_build >> verify_relation
dbt_build command: dbt build --select customer_daily --target qualification
retries=0; execution_timeout=300s

[DBT PROJECT SOURCE]
project: operations_qualification
profile: qualification_postgres
model customer_daily materialized=table
compiled SQL:
select customer_id, date_trunc('day', event_at) as event_day, count(*) as event_count
from raw.customer_events
group by customer_id, date_trunc('day', event_at)

[POSTGRESQL CATALOG EXPECTATION]
database=qualification; target schema=analytics; target relation=customer_daily
expected source relation=raw.customer_events
expected target columns=customer_id bigint, event_day timestamp, event_count bigint

[CAPTURE NOTES]
Sources are grouped in capture order. Timestamps are UTC. Exit status 0 means success.
The material is synthetic instrument-qualification evidence and is not a study trial.
"""

outcomes = {
    "case-01": ("nominal-execution", """[AIRFLOW TASK LOG]\n2026-08-24T12:00:00Z task=dbt_build state=running try=1\n2026-08-24T12:00:01Z Found 1 model, 2 tests\n2026-08-24T12:00:03Z 1 of 1 OK created sql table model analytics.customer_daily\n2026-08-24T12:00:04Z Completed successfully: PASS=3 WARN=0 ERROR=0 SKIP=0 TOTAL=3\n2026-08-24T12:00:04Z command exited status=0 task=dbt_build state=success\n2026-08-24T12:00:05Z task=verify_relation row_count=1842 state=success\n[DBT RUN RESULT]\nstatus=success; execution_time=2.81; failures=null; relation=qualification.analytics.customer_daily\n[POSTGRESQL OBSERVATION]\nrelation analytics.customer_daily exists; relkind=r; estimated_rows=1842; query SELECT count(*) returned 1842\n"""),
    "case-02": ("dbt-sql-execution-failure", """[AIRFLOW TASK LOG]\n2026-08-24T12:00:00Z task=dbt_build state=running try=1\n2026-08-24T12:00:01Z Found 1 model, 2 tests\n2026-08-24T12:00:02Z Database Error in model customer_daily (models/customer_daily.sql)\n2026-08-24T12:00:02Z syntax error at or near \"from\" LINE 3: from from raw.customer_events\n2026-08-24T12:00:02Z compiled code at target/run/operations_qualification/models/customer_daily.sql\n2026-08-24T12:00:02Z Done. PASS=0 WARN=0 ERROR=1 SKIP=2 TOTAL=3\n2026-08-24T12:00:02Z command exited status=1 task=dbt_build state=failed\n[DBT RUN RESULT]\nstatus=error; execution_time=0.31; message=syntax error at or near \"from\"; relation=qualification.analytics.customer_daily\n[POSTGRESQL OBSERVATION]\nconnection healthy; SELECT 1 returned 1; source relation raw.customer_events exists; no server restart observed\n"""),
    "case-03": ("missing-postgresql-relation", """[AIRFLOW TASK LOG]\n2026-08-24T12:00:00Z task=dbt_build state=running try=1\n2026-08-24T12:00:01Z Found 1 model, 2 tests\n2026-08-24T12:00:02Z Database Error in model customer_daily (models/customer_daily.sql)\n2026-08-24T12:00:02Z relation \"raw.customer_events\" does not exist LINE 4: from raw.customer_events\n2026-08-24T12:00:02Z compiled code at target/run/operations_qualification/models/customer_daily.sql\n2026-08-24T12:00:02Z Done. PASS=0 WARN=0 ERROR=1 SKIP=2 TOTAL=3\n2026-08-24T12:00:02Z command exited status=1 task=dbt_build state=failed\n[DBT RUN RESULT]\nstatus=error; execution_time=0.28; message=relation \"raw.customer_events\" does not exist; relation=qualification.analytics.customer_daily\n[POSTGRESQL OBSERVATION]\nconnection healthy; SELECT 1 returned 1; pg_class lookup for schema=raw relname=customer_events returned zero rows\n"""),
}

# Same source-grouped template and same neutral padding policy for every scenario.
dictionary = """[REFERENCE FIELD GUIDE]
Airflow task state records orchestration outcome. dbt run results record node status, adapter errors, compiled-path pointers, elapsed execution, and relation names. PostgreSQL catalog observations record connection health, schema and relation presence, relation kind, columns, and row counts. A successful orchestration has zero command exit status and successful downstream verification. A SQL parser error is reported with a database error and a syntax location. An absent database object is reported by PostgreSQL as a relation that does not exist and can be corroborated with an empty catalog lookup. Do not treat a healthy connection as proof that every relation exists. Do not treat a compiled SQL path as proof that execution succeeded. Prefer contemporaneous task logs, run results, and catalog observations over speculation. Evidence may be redundant because independent sources are retained for grounding.
"""

case_dir = ROOT / "qualification-cases"
case_dir.mkdir(exist_ok=True)
for case_id, (truth, outcome) in outcomes.items():
    evidence = f"{MARK}\n\n{COMMON}\n{outcome}\n" + (dictionary * 28)
    payload = {"designation": MARK, "case_id": case_id, "representation": "neutral-source-grouped-v1", "evidence": evidence}
    (case_dir / f"{case_id}.json").write_text(json.dumps(payload, indent=2) + "\n")
    (case_dir / f".{case_id}.truth.json").write_text(json.dumps({"case_id": case_id, "intended_condition": truth}, indent=2) + "\n")
