from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg

from .service import collect


def _schema_path() -> Path:
    return Path(__file__).resolve().parent / "schemas" / "evidence-packet.schema.json"


def _extract_option(argv: list[str], option: str) -> str | None:
    for index, value in enumerate(argv):
        if value == option and index + 1 < len(argv):
            return argv[index + 1]
        prefix = option + "="
        if value.startswith(prefix):
            return value[len(prefix) :]
    return None


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        print("usage: ep-dbt [dbt arguments...]", file=sys.stderr)
        return 2

    project_dir = Path(_extract_option(argv, "--project-dir") or Path.cwd()).resolve()
    target_dir_arg = _extract_option(argv, "--target-path")
    target_dir = (
        Path(target_dir_arg).resolve() if target_dir_arg else project_dir / "target"
    )
    output = target_dir / "evidence_packet.json"
    dsn = os.getenv("EVIDENCE_PACKETS_DSN")
    source_key = os.getenv("EVIDENCE_SOURCE_KEY") or project_dir.name

    completed = subprocess.run(["dbt", *argv], check=False)

    try:
        packet, inserted = collect(
            project_dir=project_dir,
            target_dir=target_dir,
            schema_path=_schema_path(),
            dsn=dsn,
            output_path=output,
            command="dbt " + " ".join(argv),
            command_args=argv,
            dbt_exit_code=completed.returncode,
            source_key=source_key,
        )
        suffix = ""
        if inserted is True:
            suffix = " and inserted into PostgreSQL"
        elif inserted is False:
            suffix = "; invocation already exists"
        print(f"Collected Evidence Packet {packet['identity']['packet_id']}{suffix}")
    except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
        # Never hide the original dbt result. Collection failure is reported
        # separately and only becomes the process result when dbt succeeded.
        print(f"Evidence Packet collection failed: {exc}", file=sys.stderr)
        return completed.returncode if completed.returncode != 0 else 3

    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
