#!/usr/bin/env python3
"""Real local subject execution, scenario-blind capture, and immutable binding corpus."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
REPO = ROOT.parents[2]
PRIOR = REPO / "research/rq1_local/v02/freeze_candidate"
STATE = ROOT / "study_state"
AIRFLOW_WORKER = "airflow-airflow-worker-1"
NETWORK = "homeserver_default"
POSTGRES_IMAGE = "postgres:16.2-alpine3.19"

spec = importlib.util.spec_from_file_location("rq1_local_v02_protocol", ROOT.parent / "v02/protocol.py")
protocol = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(protocol)


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    fd, temporary = tempfile.mkstemp(prefix=".partial-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        os.unlink(temporary)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def run(command: list[str], *, check: bool = True, timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(command, text=True, capture_output=True, check=check, timeout=timeout)


def docker(*args: str, check: bool = True, timeout: int = 180):
    return run(["docker", *args], check=check, timeout=timeout)


def scenario_config(scenario_id: str) -> dict:
    configs = {
        "rq1l-001": {"fixture": "nominal", "expected_dbt": "success"},
        "rq1l-002": {"fixture": "missing_relation", "expected_dbt": "error"},
        "rq1l-003": {"fixture": "database_unavailable", "expected_dbt": "error"},
        "rq1l-004": {"fixture": "invalid_sql", "expected_dbt": "error"},
        "rq1l-005": {"fixture": "schema_change", "expected_dbt": "error"},
        "rq1l-006": {"fixture": "null_anomaly", "expected_dbt": "error"},
        "rq1l-007": {"fixture": "unique_anomaly", "expected_dbt": "error"},
        "rq1l-008": {"fixture": "preflight_stop", "expected_dbt": "not_run"},
        "rq1l-009": {"fixture": "timeout", "expected_dbt": "error"},
        "rq1l-010": {"fixture": "transient_retry", "expected_dbt": "success"},
        "rq1l-011": {"fixture": "numeric_error", "expected_dbt": "error"},
        "rq1l-012": {"fixture": "permission_denied", "expected_dbt": "error"},
    }
    if scenario_id not in configs:
        raise ValueError(f"unsupported or qualification scenario: {scenario_id}")
    return configs[scenario_id]


def setup_sql(scenario_id: str) -> str:
    statements = [
        "create user rq1_subject password 'rq1-local-only'",
        "create user rq1_restricted password 'rq1-restricted'",
        "create schema study_input authorization rq1_subject",
        "create schema study_output authorization rq1_subject",
        "create table study_input.observations(record_id bigint, required_value bigint)",
        "alter table study_input.observations owner to rq1_subject",
        "insert into study_input.observations values (1,10),(2,20),(3,30)",
        "grant usage on schema study_input, study_output to rq1_restricted",
        "grant create on schema study_output to rq1_restricted",
    ]
    if scenario_id == "rq1l-002":
        statements.append("drop table study_input.observations")
    elif scenario_id == "rq1l-005":
        statements.append("alter table study_input.observations rename column required_value to renamed_value")
    elif scenario_id == "rq1l-006":
        statements.append("insert into study_input.observations values (4,null)")
    elif scenario_id == "rq1l-007":
        statements.append("insert into study_input.observations values (1,40)")
    elif scenario_id == "rq1l-011":
        statements.append("insert into study_input.observations values (4,0)")
    elif scenario_id == "rq1l-012":
        statements.extend([
            "revoke all on study_input.observations from public",
            "revoke select on study_input.observations from rq1_restricted",
        ])
    return ";\n".join(statements) + ";\n"


class ScenarioDriver:
    """Scenario-aware controller. It emits raw operational artifacts, never presentations."""

    def __init__(self, state: Path = STATE):
        self.state = state

    def execute(self, pair: dict) -> dict:
        scenario_id = pair["scenario_id"]
        scenario_config(scenario_id)
        execution_id = pair["execution_id"]
        container = "rq1-subject-" + execution_id.replace("_", "-").lower()
        work = ROOT / "work" / execution_id
        if work.exists() or (self.state / "bindings" / f"{pair['pair_id']}.json").exists():
            raise FileExistsError(f"execution or binding already exists: {pair['pair_id']}")
        work.mkdir(parents=True)
        started = datetime.now(UTC).isoformat()
        try:
            docker(
                "run", "--detach", "--name", container, "--network", NETWORK,
                "--env", "POSTGRES_DB=rq1_subject", "--env", "POSTGRES_USER=postgres",
                "--env", "POSTGRES_PASSWORD=rq1-admin-local", POSTGRES_IMAGE,
            )
            for _ in range(60):
                ready = docker("exec", container, "pg_isready", "-U", "postgres", check=False)
                if ready.returncode == 0:
                    break
                time.sleep(0.5)
            else:
                raise RuntimeError("isolated PostgreSQL did not become ready")
            sql_path = work / "setup.sql"
            sql_path.write_text(setup_sql(scenario_id))
            for _ in range(20):
                setup = docker(
                    "exec", container, "psql", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "rq1_subject",
                    "-c", setup_sql(scenario_id), check=False,
                )
                if setup.returncode == 0:
                    break
                transient_startup = (
                    "starting up",
                    "shutting down",
                    "administrator command",
                    "server closed the connection unexpectedly",
                    'database "rq1_subject" does not exist',
                )
                if not any(message in setup.stderr for message in transient_startup):
                    raise RuntimeError("fixture setup failed: " + setup.stderr)
                time.sleep(0.5)
            else:
                raise RuntimeError("fixture setup failed after readiness retries: " + setup.stderr)
            logical_date = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00")
            conf = json.dumps({"scenario_id": scenario_id, "execution_id": execution_id, "subject_host": container})
            airflow = docker(
                "exec", "--env", "AIRFLOW__CORE__DAGS_FOLDER=/opt/airflow/evidence-packets/research/rq1_local/v02_execution_apparatus",
                AIRFLOW_WORKER, "airflow", "dags", "test", "rq1_local_v02_subject_execution", logical_date, "--conf", conf,
                check=False, timeout=180,
            )
            (work / "airflow-output.log").write_text(airflow.stdout + airflow.stderr)
            return {
                "pair": pair,
                "container": container,
                "started_at": started,
                "ended_at": datetime.now(UTC).isoformat(),
                "airflow_returncode": airflow.returncode,
                "airflow_output": airflow.stdout + airflow.stderr,
                "work": work,
            }
        finally:
            docker("rm", "--force", container, check=False)


def load_json(path: Path):
    return json.loads(path.read_text()) if path.is_file() else None


def collect_raw_execution(result: dict) -> dict:
    """Scenario-blind collector: its only input is raw execution output."""
    pair = result["pair"]
    work = result["work"]
    target = work / "target"
    events = []
    event_path = work / "task-events.jsonl"
    if event_path.is_file():
        events = [json.loads(line) for line in event_path.read_text().splitlines() if line]
    match = re.search(r"run_id=(manual__[^,\s]+)", result["airflow_output"])
    observed_run_id = match.group(1) if match else pair["execution_id"]
    bundle = {
        "execution": {
            "run_id": observed_run_id,
            "execution_id": pair["execution_id"],
            "started_at": result["started_at"],
            "ended_at": result["ended_at"],
            "command": "Airflow DAG rq1_local_v02_subject_execution",
        },
        "airflow_run": {
            "dag_id": "rq1_local_v02_subject_execution",
            "run_id": observed_run_id,
            "state": "success" if result["airflow_returncode"] == 0 else "failed",
        },
        "airflow_task_instances": events,
        "airflow_log": result["airflow_output"] + (work / "dbt-output.log").read_text() if (work / "dbt-output.log").is_file() else result["airflow_output"],
        "runtime_metadata": {
            "airflow": "3.2.2",
            "dbt_core": "1.11.5",
            "dbt_postgres": "1.10.0",
            "postgresql": "16.2",
            "threads": 1,
        },
    }
    manifest = load_json(target / "manifest.json")
    run_results = load_json(target / "run_results.json")
    if manifest is not None:
        bundle["dbt_manifest"] = manifest
    if run_results is not None:
        bundle["dbt_run_results"] = run_results
    # Fixed, scenario-blind observation surface. Absence is represented as an observation/gap.
    bundle["postgres_observations"] = {}
    return bundle


def validate_operational_condition(result: dict) -> tuple[bool, str]:
    """Scenario-aware truth check kept outside the scenario-blind collector."""
    scenario_id = result["pair"]["scenario_id"]
    work = result["work"]
    events_path = work / "task-events.jsonl"
    events = [json.loads(line) for line in events_path.read_text().splitlines()] if events_path.is_file() else []
    preflight_states = [e["state"] for e in events if e["task_id"] == "preflight"]
    transform_states = [e["state"] for e in events if e["task_id"] == "transform"]
    if scenario_id == "rq1l-008":
        valid = preflight_states == ["failed", "failed"] and not transform_states
        return valid, "preflight failed and downstream dbt did not start"
    if scenario_id == "rq1l-010":
        valid = preflight_states == ["failed", "success"] and transform_states == ["success"]
        return valid, "exactly one transient preflight failure followed by successful retry and dbt"
    expected = scenario_config(scenario_id)["expected_dbt"]
    actual = transform_states[-1] if transform_states else "not_run"
    valid = preflight_states == ["success"] and actual == ("success" if expected == "success" else "failed")
    return valid, f"preflight success; expected dbt {expected}; observed {actual}"


def validate_visible_files(paths: list[Path]) -> dict:
    ontology = json.loads((ROOT.parent / "v02/ontology-v0.2.json").read_text())
    return protocol.leakage_scan(paths, ontology)


def build_binding(result: dict, state: Path = STATE) -> dict:
    pair = result["pair"]
    bundle = collect_raw_execution(result)
    capture = protocol.capture(bundle)
    conventional, packet, equivalence = protocol.presentations(capture)
    base = state
    capture_path = base / "captures" / pair["pair_id"] / "canonical.json"
    conventional_path = base / "presentations" / pair["pair_id"] / "conventional.json"
    packet_path = base / "presentations" / pair["pair_id"] / "packet.json"
    equivalence_path = base / "validation" / pair["pair_id"] / "equivalence.json"
    for path, value in ((capture_path, capture), (conventional_path, conventional), (packet_path, packet), (equivalence_path, equivalence)):
        atomic_json(path, value)
    leakage = validate_visible_files([conventional_path, packet_path])
    leakage_path = base / "validation" / pair["pair_id"] / "leakage.json"
    atomic_json(leakage_path, leakage)
    equivalent = equivalence["source_to_packet_coverage"] == 1 and equivalence["packet_to_source_coverage"] == 1
    traceable = equivalence["relationships_traceable"] is True
    operational_valid, operational_detail = validate_operational_condition(result)
    valid = operational_valid and equivalent and traceable and leakage["passed"]
    binding = {
        "schema_version": "rq1-local-subject-binding-v0.2.1",
        "pair_id": pair["pair_id"],
        "scenario_id": pair["scenario_id"],
        "repetition": pair["repetition"],
        "execution_id": pair["execution_id"],
        "execution_timestamp": result["started_at"],
        "environment_identity_ref": "../../REFERENCE_STACK.json",
        "subject_execution_status": "VALID" if operational_valid else "INVALID",
        "fault_injection_status": "ESTABLISHED" if operational_valid else "FAILED",
        "operational_validation": operational_detail,
        "canonical_capture_ref": os.path.relpath(capture_path, PRIOR),
        "canonical_capture_hash": sha256_file(capture_path),
        "presentations": {
            "conventional": {"ref": os.path.relpath(conventional_path, PRIOR), "sha256": sha256_file(conventional_path)},
            "packet": {"ref": os.path.relpath(packet_path, PRIOR), "sha256": sha256_file(packet_path)},
        },
        "equivalence": {"passed": equivalent, "ref": os.path.relpath(equivalence_path, PRIOR), "sha256": sha256_file(equivalence_path)},
        "leakage": {"passed": leakage["passed"], "ref": os.path.relpath(leakage_path, PRIOR), "sha256": sha256_file(leakage_path)},
        "relationship_traceability": {"passed": traceable},
        "validity_status": "READY_FOR_DIAGNOSIS" if valid else "INVALID",
        "invalidation_reason": None if valid else "equivalence/leakage/traceability gate failed",
    }
    atomic_json(base / "bindings" / f"{pair['pair_id']}.json", binding)
    return binding


def validate_binding(binding_path: Path, expected_pair: dict) -> dict:
    binding = json.loads(binding_path.read_text())
    if binding["pair_id"] != expected_pair["pair_id"] or binding["execution_id"] != expected_pair["execution_id"]:
        raise ValueError("binding identity differs from frozen pair")
    if binding["scenario_id"].startswith("q-") or "research/rq1/" in json.dumps(binding):
        raise ValueError("qualification or hosted identity in binding")
    if binding["validity_status"] != "READY_FOR_DIAGNOSIS":
        raise ValueError("binding is not eligible")
    for ref, expected in [
        (binding["canonical_capture_ref"], binding["canonical_capture_hash"]),
        (binding["presentations"]["conventional"]["ref"], binding["presentations"]["conventional"]["sha256"]),
        (binding["presentations"]["packet"]["ref"], binding["presentations"]["packet"]["sha256"]),
        (binding["equivalence"]["ref"], binding["equivalence"]["sha256"]),
        (binding["leakage"]["ref"], binding["leakage"]["sha256"]),
    ]:
        path = PRIOR / ref
        if not path.is_file() or sha256_file(path) != expected:
            raise ValueError(f"binding artifact missing or stale: {ref}")
    if not binding["equivalence"]["passed"] or not binding["leakage"]["passed"] or not binding["relationship_traceability"]["passed"]:
        raise ValueError("binding eligibility validation failed")
    return binding


def manifest_pairs() -> list[dict]:
    return json.loads((PRIOR / "trial-manifest.json").read_text())["pairs"]


def generate_pair(pair_id: str, state: Path = STATE) -> dict:
    pair = next((p for p in manifest_pairs() if p["pair_id"] == pair_id), None)
    if pair is None:
        raise ValueError(f"pair not in frozen manifest: {pair_id}")
    result = ScenarioDriver(state).execute(pair)
    return build_binding(result, state)


def validate_corpus(state: Path = STATE) -> dict:
    pairs = manifest_pairs()
    bindings = []
    for pair in pairs:
        path = state / "bindings" / f"{pair['pair_id']}.json"
        if not path.is_file():
            continue
        bindings.append(validate_binding(path, pair))
    execution_ids = [b["execution_id"] for b in bindings]
    return {
        "schema_version": "rq1-local-execution-corpus-v0.2.1",
        "planned_pairs": 60,
        "valid_bindings": len(bindings),
        "unique_execution_ids": len(execution_ids) == len(set(execution_ids)),
        "all_ready": len(bindings) == 60,
        "diagnostic_requests_executed": 0,
        "bindings": {b["pair_id"]: {"sha256": sha256_file(state / "bindings" / f"{b['pair_id']}.json")} for b in bindings},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--generate-pair")
    mode.add_argument("--generate-all", action="store_true")
    mode.add_argument("--validate-corpus", action="store_true")
    args = parser.parse_args()
    if args.generate_pair:
        print(json.dumps(generate_pair(args.generate_pair), indent=2, sort_keys=True))
    elif args.generate_all:
        for pair in manifest_pairs():
            if not (STATE / "bindings" / f"{pair['pair_id']}.json").exists():
                generate_pair(pair["pair_id"])
        corpus = validate_corpus()
        if not corpus["all_ready"]:
            raise RuntimeError("corpus generation incomplete")
        atomic_json(ROOT / "EXECUTION_CORPUS.json", corpus)
        print(json.dumps(corpus, indent=2, sort_keys=True))
    else:
        print(json.dumps(validate_corpus(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
