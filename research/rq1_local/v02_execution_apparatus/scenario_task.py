#!/usr/bin/env python3
"""Scenario-aware Airflow task controller; ground truth never enters captures."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.resolve()


def append_event(execution_id: str, event: dict) -> None:
    path = ROOT / "work" / execution_id / "task-events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as stream:
        stream.write(json.dumps(event, sort_keys=True) + "\n")


def preflight(scenario_id: str, execution_id: str) -> int:
    marker = ROOT / "work" / execution_id / "preflight-attempted"
    if scenario_id == "rq1l-008":
        append_event(execution_id, {"task_id": "preflight", "state": "failed"})
        return 1
    if scenario_id == "rq1l-010" and not marker.exists():
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch(exist_ok=False)
        append_event(execution_id, {"task_id": "preflight", "state": "failed"})
        return 1
    append_event(execution_id, {"task_id": "preflight", "state": "success"})
    return 0


def dbt(scenario_id: str, execution_id: str, subject_host: str) -> int:
    modes = {
        "rq1l-004": "invalid_sql",
        "rq1l-009": "timeout",
        "rq1l-011": "numeric_error",
    }
    persisted_target = ROOT / "work" / execution_id / "target"
    isolated_root = Path("/tmp/rq1-local-subject") / execution_id
    project = isolated_root / "project"
    target = isolated_root / "target"
    if isolated_root.exists():
        shutil.rmtree(isolated_root)
    shutil.copytree(ROOT / "dbt_project", project)
    env = os.environ.copy()
    env.update(
        {
            "RQ1_SUBJECT_HOST": subject_host,
            "RQ1_SUBJECT_USER": "rq1_restricted" if scenario_id == "rq1l-012" else "rq1_subject",
            "RQ1_SUBJECT_PASSWORD": "rq1-restricted" if scenario_id == "rq1l-012" else "rq1-local-only",
            "RQ1_TARGET_PATH": str(target),
        }
    )
    if scenario_id == "rq1l-003":
        subprocess.run(["docker", "stop", subject_host], check=True, capture_output=True)
    if scenario_id == "rq1l-009":
        env["PGOPTIONS"] = "-c statement_timeout=100ms"
    command = [
        "dbt",
        "build",
        "--project-dir",
        str(project),
        "--profiles-dir",
        str(project),
        "--select",
        "subject_model",
        "--vars",
        json.dumps({"fixture_mode": modes.get(scenario_id, "nominal")}),
    ]
    result = subprocess.run(command, env=env, text=True, capture_output=True, check=False)
    if persisted_target.exists():
        raise FileExistsError(persisted_target)
    if target.exists():
        shutil.copytree(target, persisted_target)
    (ROOT / "work" / execution_id / "dbt-output.log").write_text(
        result.stdout + result.stderr
    )
    append_event(
        execution_id,
        {"task_id": "transform", "state": "success" if result.returncode == 0 else "failed", "returncode": result.returncode},
    )
    return result.returncode


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("preflight", "dbt"))
    parser.add_argument("--scenario-id", required=True)
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--subject-host")
    args = parser.parse_args()
    if args.action == "preflight":
        raise SystemExit(preflight(args.scenario_id, args.execution_id))
    raise SystemExit(dbt(args.scenario_id, args.execution_id, args.subject_host))


if __name__ == "__main__":
    main()
