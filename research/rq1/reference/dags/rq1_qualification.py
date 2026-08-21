from __future__ import annotations

from datetime import UTC, datetime, timedelta

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

ROOT = "/opt/airflow/evidence-packets/research/rq1/reference"

with DAG(
    dag_id="rq1_qualification",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule=None,
    catchup=False,
    tags=["rq1", "qualification"],
) as dag:
    preflight = BashOperator(
        task_id="preflight",
        bash_command="test -f /tmp/rq1_ready",
        retries=1,
        retry_delay=timedelta(seconds=1),
    )
    transform = BashOperator(
        task_id="transform",
        append_env=True,
        env={
            "PYTHONPATH": "/opt/airflow/evidence-packets/src",
            "RQ1_PG_HOST": "{{ var.value.get('rq1_pg_host', 'postgres_db') }}",
            "RQ1_PG_PORT": "5432",
            "RQ1_PG_USER": "{{ var.value.get('rq1_pg_user', 'rq1_operator') }}",
            "RQ1_PG_PASSWORD": "{{ var.value.get('rq1_pg_password', '') }}",
            "RQ1_PG_DATABASE": "rq1_qualification",
        },
        bash_command=(
            "cd " + ROOT + "; rm -rf target; "
            "python -m evidence_packets.wrapper build --select unit_01 "
            "--vars '{\"operational_run_id\": \"{{ run_id }}\"}' "
            "--project-dir " + ROOT + " --profiles-dir " + ROOT
        ),
        retries=1,
        retry_delay=timedelta(seconds=1),
        execution_timeout=timedelta(seconds=30),
    )
    preflight >> transform
