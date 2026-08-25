#!/usr/bin/env python3
"""Machine gate for the execution-complete re-freeze candidate."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
REPO = ROOT.parents[2]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate() -> dict:
    candidate = json.loads((ROOT / "NEW_FREEZE_CANDIDATE.json").read_text())
    corpus = json.loads((ROOT / "EXECUTION_CORPUS.json").read_text())
    stale = [path for path, expected in candidate["component_files"].items() if not (REPO / path).is_file() or sha(REPO / path) != expected]
    completions = list((ROOT / "study_state/completions").glob("*.json")) if (ROOT / "study_state/completions").exists() else []
    prior_diff = subprocess.run(
        ["git", "diff", "--exit-code", "7579364120859cb6090199299ec1570da47904ec", "--", "research/rq1_local/v02/freeze_candidate", "tests/unit/test_rq1_local_freeze.py"],
        cwd=REPO,
        capture_output=True,
        check=False,
    )
    checks = {
        "prior_freeze_preserved": prior_diff.returncode == 0,
        "component_hashes_current": not stale,
        "complete_execution_corpus": corpus["all_ready"] and corpus["valid_bindings"] == 60,
        "unique_execution_identities": corpus["unique_execution_ids"],
        "diagnostic_study_not_executed": not completions,
        "candidate_not_frozen": candidate["experiment_frozen"] is False,
        "required_components_resolved": candidate["required_components_resolved"] is True,
    }
    return {
        "schema_version": "rq1-local-execution-apparatus-gate-v0.2.1",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "stale_components": stale,
        "diagnostic_completion_records": len(completions),
        "experiment_frozen": False,
    }


def main() -> None:
    result = validate()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
