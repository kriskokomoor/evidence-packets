"""Safe Level C launcher for the isolated repository-local reference DAG."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

SAFE_SCENARIOS = (
    "healthy-run",
    "dbt-model-sql-failure",
    "dbt-test-failure",
    "missing-source-relation",
    "airflow-pre-dbt-failure",
)
DAG_FILE = "/opt/airflow/evidence-packets/research/benchmark/level_c/reference/dags/evidence_benchmark_level_c.py"


@dataclass(frozen=True)
class ReferenceConfig:
    pg_user: str
    pg_password: str
    pg_database: str
    dsn: str
    worker_container: str = "airflow-airflow-worker-1"

    @classmethod
    def from_environment(cls) -> ReferenceConfig:
        names = (
            "EVIDENCE_BENCHMARK_PG_USER",
            "EVIDENCE_BENCHMARK_PG_PASSWORD",
            "EVIDENCE_BENCHMARK_PG_DATABASE",
            "EVIDENCE_PACKETS_DSN",
        )
        missing = [name for name in names if not os.getenv(name)]
        if missing:
            raise ValueError("Missing runtime configuration: " + ", ".join(missing))
        return cls(*(os.environ[name] for name in names))


def airflow_command(scenario: str, config: ReferenceConfig) -> list[str]:
    if scenario not in SAFE_SCENARIOS:
        raise ValueError(f"Unsupported Level C scenario: {scenario}")
    conf = json.dumps(
        {
            "scenario": scenario,
            "dsn": config.dsn,
            "pg_user": config.pg_user,
            "pg_password": config.pg_password,
            "pg_database": config.pg_database,
        }
    )
    command = (
        f"AIRFLOW__CORE__DAGS_FOLDER={Path(DAG_FILE).parent} airflow dags test "
        f"-f {DAG_FILE} -c '{conf}' evidence_benchmark_level_c"
    )
    return ["docker", "exec", config.worker_container, "sh", "-lc", command]


def reserve_artifact(path: Path) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite preserved artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=SAFE_SCENARIOS)
    parser.add_argument("--phase", choices=("baseline", "improved"), required=True)
    parser.add_argument("--log-output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    config = ReferenceConfig.from_environment()
    command = airflow_command(args.scenario, config)
    if not args.execute:
        print(
            json.dumps(
                {
                    "scenario_id": args.scenario,
                    "phase": args.phase,
                    "executed": False,
                    "command": command[:3] + ["<redacted>"],
                }
            )
        )
        return 2
    reserve_artifact(args.log_output)
    with args.log_output.open("w", encoding="utf-8") as output:
        completed = subprocess.run(
            command, stdout=output, stderr=subprocess.STDOUT, check=False
        )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
