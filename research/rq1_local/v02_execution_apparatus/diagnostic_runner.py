#!/usr/bin/env python3
"""Binding-gated diagnostic runner for the execution-complete revision."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
PRIOR = ROOT.parent / "v02/freeze_candidate"
STATE = ROOT / "study_state"

runner_spec = importlib.util.spec_from_file_location("frozen_study_runner", PRIOR / "study_runner.py")
frozen = importlib.util.module_from_spec(runner_spec)
assert runner_spec.loader is not None
runner_spec.loader.exec_module(frozen)

apparatus_spec = importlib.util.spec_from_file_location("subject_apparatus", ROOT / "subject_apparatus.py")
apparatus = importlib.util.module_from_spec(apparatus_spec)
assert apparatus_spec.loader is not None
apparatus_spec.loader.exec_module(apparatus)

MAX_REQUESTS = frozen.MAX_REQUESTS


def eligibility_gate(manifest: dict, state: Path = STATE) -> dict:
    bindings = []
    for pair in manifest["pairs"]:
        path = state / "bindings" / f"{pair['pair_id']}.json"
        if not path.is_file():
            raise FileNotFoundError(f"subject execution binding not ready: {pair['pair_id']}")
        bindings.append(apparatus.validate_binding(path, pair))
    if len(bindings) != 60:
        raise RuntimeError("all 60 valid bindings are required before diagnostic inference")
    return {"eligible_pairs": 60, "status": "PASS"}


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--resume", action="store_true")
    parser.add_argument("--endpoint", default="http://127.0.0.1:28179")
    args = parser.parse_args()
    manifest = frozen.load("trial-manifest.json")
    frozen.validate_manifest(manifest)
    STATE.mkdir(parents=True, exist_ok=True)
    if args.status:
        result = frozen.status(manifest, STATE)
    elif args.preflight:
        frozen.validate_loopback(args.endpoint)
        frozen.verify_runtime()
        result = {**eligibility_gate(manifest), **frozen.status(manifest, STATE)}
    else:
        eligibility_gate(manifest)
        result = frozen.run_resume(manifest, STATE, args.endpoint)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
