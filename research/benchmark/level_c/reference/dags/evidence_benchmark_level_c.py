from __future__ import annotations

from datetime import UTC, datetime

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

ROOT = "/opt/airflow/evidence-packets/research/benchmark/level_c/reference"
with DAG(
    dag_id="evidence_benchmark_level_c",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule=None,
    catchup=False,
    tags=["evidence-benchmark", "isolated"],
) as dag:
    dbt_workload = BashOperator(
        task_id="benchmark_workload",
        append_env=True,
        env={
            "EVIDENCE_PACKETS_DSN": "{{ dag_run.conf.get('dsn') }}",
            "EVIDENCE_SOURCE_KEY": "level-c-{{ dag_run.conf.get('scenario') }}",
            "EVIDENCE_BENCHMARK_PG_HOST": "postgres_db",
            "EVIDENCE_BENCHMARK_PG_PORT": "5432",
            "EVIDENCE_BENCHMARK_PG_USER": "{{ dag_run.conf.get('pg_user') }}",
            "EVIDENCE_BENCHMARK_PG_PASSWORD": "{{ dag_run.conf.get('pg_password') }}",
            "EVIDENCE_BENCHMARK_PG_DATABASE": "{{ dag_run.conf.get('pg_database') }}",
            "PYTHONPATH": "/opt/airflow/evidence-packets/src",
        },
        bash_command=(
            "set -o pipefail; cd " + ROOT + "; rm -rf target; "
            "{% if dag_run.conf.get('scenario') == 'airflow-pre-dbt-failure' %}"
            "echo 'controlled benchmark orchestration failure' >&2; exit 42; "
            "{% else %}"
            "python -m evidence_packets.wrapper "
            "{% if dag_run.conf.get('scenario') == 'healthy-run' %}run --select healthy"
            "{% elif dag_run.conf.get('scenario') == 'dbt-model-sql-failure' %}run --select sql_failure"
            "{% elif dag_run.conf.get('scenario') == 'dbt-test-failure' %}build --select test_failure"
            "{% elif dag_run.conf.get('scenario') == 'missing-source-relation' %}run --select missing_relation"
            "{% endif %} --project-dir "
            + ROOT
            + " --profiles-dir "
            + ROOT
            + "; {% endif %}"
        ),
    )
