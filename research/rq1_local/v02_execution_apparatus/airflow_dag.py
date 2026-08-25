"""Airflow subject-execution DAG; never performs diagnostic inference."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

ROOT = "/opt/airflow/evidence-packets/research/rq1_local/v02_execution_apparatus"

with DAG(
    dag_id="rq1_local_v02_subject_execution",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule=None,
    catchup=False,
    params={"scenario_id": "", "execution_id": "", "subject_host": ""},
    tags=["rq1-local", "subject-input-generation", "no-diagnostic-inference"],
) as dag:
    preflight = BashOperator(
        task_id="preflight",
        bash_command=(
            "python " + ROOT + "/scenario_task.py preflight "
            "--scenario-id '{{ params.scenario_id }}' "
            "--execution-id '{{ params.execution_id }}'"
        ),
        retries=1,
        retry_delay=timedelta(seconds=1),
    )
    transform = BashOperator(
        task_id="transform",
        bash_command=(
            "python " + ROOT + "/scenario_task.py dbt "
            "--scenario-id '{{ params.scenario_id }}' "
            "--execution-id '{{ params.execution_id }}' "
            "--subject-host '{{ params.subject_host }}'"
        ),
        execution_timeout=timedelta(seconds=45),
        retries=0,
    )
    preflight >> transform
