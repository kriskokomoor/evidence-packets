from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .service import collect


def _default_schema() -> Path:
    return Path(__file__).resolve().parent / "schemas" / "evidence-packet.schema.json"


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="evidence-packets")
    commands = root.add_subparsers(dest="subcommand", required=True)
    command = commands.add_parser("collect")
    command.add_argument("--project-dir", type=Path, default=Path.cwd())
    command.add_argument("--target-dir", type=Path)
    command.add_argument("--schema", type=Path, default=_default_schema())
    command.add_argument("--dsn", default=os.getenv("EVIDENCE_PACKETS_DSN"))
    command.add_argument("--output", type=Path)
    command.add_argument("--dbt-command")
    command.add_argument("--dbt-exit-code", type=int)
    command.add_argument("--source-key")
    return root


def main() -> int:
    args = parser().parse_args()
    project_dir = args.project_dir.resolve()
    target_dir = (args.target_dir or project_dir / "target").resolve()
    output = args.output or target_dir / "evidence_packet.json"

    packet, inserted = collect(
        project_dir=project_dir,
        target_dir=target_dir,
        schema_path=args.schema.resolve(),
        dsn=args.dsn,
        output_path=output,
        command=args.dbt_command,
        dbt_exit_code=args.dbt_exit_code,
        source_key=args.source_key,
    )
    state = "written"
    if inserted is True:
        state += " and inserted"
    elif inserted is False:
        state += "; invocation already existed"
    print(f"Evidence Packet {packet['identity']['packet_id']} {state}: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
