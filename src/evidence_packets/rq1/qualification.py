from __future__ import annotations

import json
import re
import secrets
import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from evidence_packets.util import canonical_json, sha256_bytes

from .canonical import SourceArtifact
from .collector import CollectionRequest, ScenarioBlindCollector, SourceCapture
from .equivalence import EquivalenceResult, verify_equivalence
from .leakage import LeakageResult, scan_artifacts
from .presentations import build_conventional, build_packet

WATERMARK = "PRE-FREEZE QUALIFICATION — NOT RQ1 DATA"
DRIVER_VERSION = "rq1-real-stack-drivers-v1"
REFERENCE_ROOT = Path(__file__).parents[3] / "research/rq1/reference"
CONTAINER_ROOT = "/opt/airflow/evidence-packets/research/rq1/reference"
DAG_FILE = CONTAINER_ROOT + "/dags/rq1_qualification.py"


@dataclass(frozen=True)
class DriverDefinition:
    implementation_id: str
    sql: str
    schema_yaml: str
    setup_sql: str = ""
    ready: bool = True
    database_host: str = "postgres_db"


BASE_SCHEMA = "version: 2\nmodels:\n  - name: unit_01\n"
UNIQUE_SCHEMA = (
    BASE_SCHEMA + "    columns:\n      - name: id\n        data_tests: [unique]\n"
)
NOT_NULL_SCHEMA = (
    BASE_SCHEMA + "    columns:\n      - name: value\n        data_tests: [not_null]\n"
)
DRIVERS = (
    DriverDefinition(
        "impl-001", "select id, value from operations_source.unit_input\n", BASE_SCHEMA
    ),
    DriverDefinition(
        "impl-002", "select * from operations_source.unit_02\n", BASE_SCHEMA
    ),
    DriverDefinition(
        "impl-003",
        "select id, value from operations_source.unit_input\n",
        BASE_SCHEMA,
        database_host="203.0.113.1",
    ),
    DriverDefinition(
        "impl-004", "select definitely_invalid_syntax from\n", BASE_SCHEMA
    ),
    DriverDefinition(
        "impl-005",
        "select id, value from operations_source.unit_input\n",
        BASE_SCHEMA,
        "alter table operations_source.unit_input rename column value to payload;",
    ),
    DriverDefinition(
        "impl-006",
        "select 1::integer as id union all select 1::integer as id\n",
        UNIQUE_SCHEMA,
    ),
    DriverDefinition("impl-007", "select 1 / 0 as id\n", BASE_SCHEMA),
    DriverDefinition(
        "impl-008",
        "select id, value from operations_source.unit_input\n",
        BASE_SCHEMA,
        ready=False,
    ),
    DriverDefinition(
        "impl-009",
        "{{ config(pre_hook=\"set statement_timeout = '1000ms'\") }}\nselect pg_sleep(3), 1 as id\n",
        BASE_SCHEMA,
    ),
    DriverDefinition(
        "impl-010",
        "select operations_source.unit_retry() as id\n",
        BASE_SCHEMA,
        "create sequence operations_source.unit_seq start 1; create function operations_source.unit_retry() returns integer language plpgsql as $$ begin if nextval('operations_source.unit_seq') = 1 then raise exception 'transient execution error'; end if; return 1; end $$;",
    ),
    DriverDefinition(
        "impl-011",
        "select id, value from operations_source.unit_input\n",
        BASE_SCHEMA,
        "alter table operations_source.unit_input rename column value to payload;",
    ),
    DriverDefinition(
        "impl-012",
        "select id, value from operations_source.unit_input\n",
        NOT_NULL_SCHEMA,
        "update operations_source.unit_input set value = null where id = 2;",
    ),
)
PRIVATE_TOKENS = {
    "impl-001": {"impl-001", "nominal-no-known-defect"},
    "impl-002": {"impl-002", "missing-relation"},
    "impl-003": {"impl-003", "database-unavailable"},
    "impl-004": {"impl-004", "invalid-sql"},
    "impl-005": {"impl-005", "schema-incompatibility"},
    "impl-006": {"impl-006", "data-quality-failure"},
    "impl-007": {"impl-007", "model-execution-failure"},
    "impl-008": {"impl-008", "airflow-pre-dbt"},
    "impl-009": {"impl-009", "execution-time-limit"},
    "impl-010": {"impl-010", "retry-success"},
    "impl-011": {"impl-011", "source-column-change"},
    "impl-012": {"impl-012", "source-data-anomaly"},
}


@dataclass(frozen=True)
class QualificationResult:
    implementation_id: str
    experiment_run_id: str
    logical_date: str
    airflow_returncode: int
    dbt_invocation_id: str | None
    capture_hash: str
    equivalence: EquivalenceResult
    leakage: LeakageResult
    relationships: int
    artifact_path: str


class _CapturedSource:
    name = "qualification-sources"

    def __init__(self, artifacts: tuple[SourceArtifact, ...]):
        self._artifacts = artifacts

    def capture(self, request: CollectionRequest) -> SourceCapture:
        return SourceCapture(self._artifacts)


class QualificationEnvironment:
    def __init__(self, repository: Path, output_root: Path):
        self.repository, self.output_root = repository, output_root
        self.password = secrets.token_urlsafe(24)

    def setup(self) -> None:
        admin = [
            "docker",
            "exec",
            "postgres_db",
            "psql",
            "-U",
            "homeuser",
            "-d",
            "postgres",
        ]
        roles = self._run(
            admin + ["-Atqc", "select 1 from pg_roles where rolname='rq1_operator'"]
        ).stdout.strip()
        if not roles:
            self._run(
                admin
                + [
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-c",
                    f"create role rq1_operator login password '{self.password}';",
                ],
                check=True,
            )
        else:
            self._run(
                admin
                + [
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-c",
                    f"alter role rq1_operator password '{self.password}';",
                ],
                check=True,
            )
        databases = self._run(
            admin
            + ["-Atqc", "select 1 from pg_database where datname='rq1_qualification'"]
        ).stdout.strip()
        if not databases:
            self._run(
                admin
                + [
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-c",
                    "create database rq1_qualification owner rq1_operator;",
                ],
                check=True,
            )
        for key, value in (
            ("rq1_pg_host", "postgres_db"),
            ("rq1_pg_user", "rq1_operator"),
            ("rq1_pg_password", self.password),
        ):
            self._run(
                [
                    "docker",
                    "exec",
                    "airflow-airflow-worker-1",
                    "airflow",
                    "variables",
                    "set",
                    key,
                    value,
                ],
                check=True,
            )

    def qualify(
        self, driver: DriverDefinition, repetition: int = 0
    ) -> QualificationResult:
        run_id = secrets.token_hex(16)
        logical = (
            (datetime.now(UTC) + timedelta(seconds=repetition))
            .replace(microsecond=0)
            .isoformat()
        )
        self._prepare_database(driver)
        (REFERENCE_ROOT / "models/unit_01.sql").write_text(driver.sql)
        (REFERENCE_ROOT / "models/schema.yml").write_text(driver.schema_yaml)
        shutil.rmtree(REFERENCE_ROOT / "target", ignore_errors=True)
        ready_command = [
            "docker",
            "exec",
            "airflow-airflow-worker-1",
            "sh",
            "-lc",
            "touch /tmp/rq1_ready" if driver.ready else "rm -f /tmp/rq1_ready",
        ]
        self._run(ready_command)
        self._run(
            [
                "docker",
                "exec",
                "airflow-airflow-worker-1",
                "airflow",
                "variables",
                "set",
                "rq1_pg_host",
                driver.database_host,
            ],
            check=True,
        )
        command = [
            "docker",
            "exec",
            "airflow-airflow-worker-1",
            "sh",
            "-lc",
            f"AIRFLOW__CORE__DAGS_FOLDER={CONTAINER_ROOT}/dags airflow dags test -f {DAG_FILE} rq1_qualification {logical}",
        ]
        completed = self._run(command, timeout=120)
        observed_at = datetime.now(UTC).isoformat()
        airflow_run_id = _airflow_run_id(completed.stdout)
        artifacts = [
            SourceArtifact(
                "airflow-log",
                "airflow",
                "text/plain",
                observed_at,
                "dag-run.log",
                completed.stdout,
            )
        ]
        artifacts.append(
            SourceArtifact(
                "airflow-state",
                "airflow",
                "application/json",
                observed_at,
                "dag-run-state.json",
                {
                    "dag_id": "rq1_qualification",
                    "dag_run_id": airflow_run_id,
                    "logical_date": logical,
                    "returncode": completed.returncode,
                },
            )
        )
        invocation_id = None
        for name in ("manifest.json", "run_results.json"):
            path = REFERENCE_ROOT / "target" / name
            if path.exists():
                content = json.loads(path.read_text())
                artifacts.append(
                    SourceArtifact(
                        "dbt-" + name.removesuffix(".json"),
                        "dbt",
                        "application/json",
                        observed_at,
                        name,
                        content,
                    )
                )
                if name == "run_results.json":
                    invocation_id = content.get("metadata", {}).get("invocation_id")
        pg = self._run(
            [
                "docker",
                "exec",
                "postgres_db",
                "psql",
                "-U",
                "homeuser",
                "-d",
                "rq1_qualification",
                "-Atqc",
                "select json_build_object('observed_at', clock_timestamp(), 'database', current_database(), 'schema_exists', exists(select 1 from information_schema.schemata where schema_name='operations_source'), 'relation_exists', to_regclass('operations_source.unit_input') is not null, 'backend_pid', pg_backend_pid())::text",
            ]
        )
        artifacts.append(
            SourceArtifact(
                "postgres-probe",
                "postgresql",
                "application/json",
                observed_at,
                "runtime-observation.json",
                json.loads(pg.stdout),
            )
        )
        request = CollectionRequest(
            run_id,
            airflow_run_id,
            "transform:1",
            invocation_id,
            "rq1-qualification",
            logical,
            observed_at,
        )
        inventory = ScenarioBlindCollector(
            (_CapturedSource(tuple(artifacts)),)
        ).collect(request)
        conventional, packet = build_conventional(inventory), build_packet(inventory)
        equivalence = verify_equivalence(inventory, conventional, packet)
        public = {
            "inventory": inventory,
            "conventional": conventional,
            "packet": packet,
        }
        leakage = scan_artifacts(public, PRIVATE_TOKENS[driver.implementation_id])
        capture_hash = sha256_bytes(canonical_json([asdict(x) for x in artifacts]))
        target = self.output_root / driver.implementation_id / f"run-{repetition + 1}"
        target.mkdir(parents=True, exist_ok=False)
        documents = {
            "source-artifacts.json": artifacts,
            "factual-inventory.json": inventory,
            "conventional-presentation.json": conventional,
            "packet-presentation.json": packet,
            "equivalence-report.json": equivalence,
            "leakage-scan.json": leakage,
            "reproducibility.json": {
                "watermark": WATERMARK,
                "excluded_from_study": True,
                "driver_version": DRIVER_VERSION,
                "logical_date": logical,
                "airflow_returncode": completed.returncode,
                "experiment_run_id": run_id,
                "dbt_invocation_id": invocation_id,
                "capture_hash": capture_hash,
            },
        }
        for name, value in documents.items():
            (target / name).write_text(
                json.dumps(value, default=lambda x: asdict(x), indent=2, sort_keys=True)
                + "\n"
            )
        return QualificationResult(
            driver.implementation_id,
            run_id,
            logical,
            completed.returncode,
            invocation_id,
            capture_hash,
            equivalence,
            leakage,
            len(packet.relationships),
            str(target),
        )

    def _prepare_database(self, driver: DriverDefinition) -> None:
        sql = (
            "drop schema if exists operations_source cascade; create schema operations_source authorization rq1_operator; "
            "create table operations_source.unit_input(id integer, value text); "
            "insert into operations_source.unit_input values (1, 'alpha'), (2, 'beta'); "
            "grant usage on schema operations_source to rq1_operator; grant all on all tables in schema operations_source to rq1_operator; "
            + driver.setup_sql
            + " grant usage, select on all sequences in schema operations_source to rq1_operator;"
            " grant execute on all functions in schema operations_source to rq1_operator;"
        )
        self._run(
            [
                "docker",
                "exec",
                "postgres_db",
                "psql",
                "-U",
                "homeuser",
                "-d",
                "rq1_qualification",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                sql,
            ],
            check=True,
        )

    @staticmethod
    def _run(
        command: list[str], check: bool = False, timeout: int = 30
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command, check=check, capture_output=True, text=True, timeout=timeout
        )


def _airflow_run_id(log_text: str) -> str:
    matches = re.findall(r"run_id=(manual__[^,\s]+)", log_text)
    if not matches:
        raise ValueError("Airflow output did not expose a source-native run ID")
    return matches[-1]


def reprocess_qualification(target: Path, driver: DriverDefinition) -> None:
    artifacts_data = json.loads((target / "source-artifacts.json").read_text())
    artifacts = [SourceArtifact(**item) for item in artifacts_data]
    airflow_log = next(item for item in artifacts if item.artifact_id == "airflow-log")
    actual_run_id = _airflow_run_id(airflow_log.content)
    corrected = []
    for artifact in artifacts:
        if artifact.artifact_id == "airflow-state":
            content = dict(artifact.content)
            content["dag_run_id"] = actual_run_id
            artifact = SourceArtifact(
                artifact.artifact_id,
                artifact.source,
                artifact.media_type,
                artifact.captured_at,
                artifact.native_name,
                content,
            )
        corrected.append(artifact)
    old_inventory = json.loads((target / "factual-inventory.json").read_text())
    request = CollectionRequest(
        old_inventory["experiment_run_id"],
        actual_run_id,
        "transform:1",
        None,
        "rq1-qualification",
        old_inventory["collected_at"],
        max(item.captured_at for item in corrected),
    )
    preserved_collection_time = datetime.fromisoformat(old_inventory["collected_at"])
    inventory = ScenarioBlindCollector(
        (_CapturedSource(tuple(corrected)),), lambda: preserved_collection_time
    ).collect(request)
    conventional, packet = build_conventional(inventory), build_packet(inventory)
    equivalence = verify_equivalence(inventory, conventional, packet)
    leakage = scan_artifacts(
        {"inventory": inventory, "conventional": conventional, "packet": packet},
        PRIVATE_TOKENS[driver.implementation_id],
    )
    values = {
        "source-artifacts.json": corrected,
        "factual-inventory.json": inventory,
        "conventional-presentation.json": conventional,
        "packet-presentation.json": packet,
        "equivalence-report.json": equivalence,
        "leakage-scan.json": leakage,
    }
    for name, value in values.items():
        (target / name).write_text(
            json.dumps(value, default=lambda x: asdict(x), indent=2, sort_keys=True)
            + "\n"
        )
    reproducibility = json.loads((target / "reproducibility.json").read_text())
    reproducibility.update(
        {
            "experiment_run_id": inventory.experiment_run_id,
            "airflow_run_id": actual_run_id,
            "dbt_invocation_id": next(
                (
                    item.content.get("metadata", {}).get("invocation_id")
                    for item in corrected
                    if item.artifact_id == "dbt-run_results"
                ),
                None,
            ),
            "capture_hash": sha256_bytes(
                canonical_json([asdict(item) for item in corrected])
            ),
            "reprocessed_with": DRIVER_VERSION,
        }
    )
    (target / "reproducibility.json").write_text(
        json.dumps(reproducibility, indent=2, sort_keys=True) + "\n"
    )
