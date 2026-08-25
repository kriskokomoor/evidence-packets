#!/usr/bin/env python3
"""Machine-verifiable Stage-A gate; emits no attestation unless explicitly invoked."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from study_runner import validate_loopback, validate_manifest, verify_runtime

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).parent
ATTESTATION = {
    "freeze_candidate/git-state.json",
    "freeze_candidate/FREEZE_GATE_VALIDATION.json",
    "freeze_candidate/freeze-attestation.json",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stale_components(candidate, root=ROOT):
    return [
        p
        for p, w in candidate["component_files"].items()
        if not (root / p).is_file() or sha(root / p) != w
    ]


def study_has_completions(out=OUT):
    return (
        bool(list((out / "study_state/completions").glob("*.json")))
        if (out / "study_state/completions").exists()
        else False
    )


def study_dirty():
    repo = ROOT.parents[2]
    prefix = str(ROOT.relative_to(repo)) + "/"
    dirty = []
    for args in (
        ["git", "diff", "--name-only"],
        ["git", "diff", "--cached", "--name-only"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ):
        for path in subprocess.check_output(args, cwd=repo, text=True).splitlines():
            if path.startswith(prefix):
                rel = path[len(prefix) :]
                if rel not in ATTESTATION:
                    dirty.append(path)
    return sorted(set(dirty))


def validate():
    checks = []

    def check(name, condition, detail=""):
        checks.append({"name": name, "passed": bool(condition), "detail": detail})

    candidate = json.loads((OUT / "FREEZE_CANDIDATE.json").read_text())
    manifest = json.loads((OUT / "trial-manifest.json").read_text())
    scenarios = json.loads((OUT / "scenarios.json").read_text())
    check(
        "all-required-components-resolved",
        candidate["resolved_component_count"] == candidate["required_component_count"],
    )
    stale = stale_components(candidate)
    check("component-hashes-current", not stale, str(stale))
    try:
        verify_runtime()
        runtime = True
        detail = ""
    except (OSError, RuntimeError, ValueError) as error:
        runtime = False
        detail = str(error)
    check("runtime-pin-current", runtime, detail)
    try:
        validate_manifest(manifest)
        valid_manifest = True
        detail = ""
    except (KeyError, TypeError, ValueError) as error:
        valid_manifest = False
        detail = str(error)
    check("trial-manifest-60-pairs-120-trials", valid_manifest, detail)
    check(
        "scenario-definitions-complete",
        len(scenarios["scenarios"]) == 12
        and all(s.get("repetitions") == 5 for s in scenarios["scenarios"]),
    )
    check("randomization-seed-present", bool(manifest["randomization"]["seed"]))
    check("loopback-endpoint", bool(validate_loopback("http://127.0.0.1:28179")))
    qualification = json.loads(
        (ROOT / "qualification-results/qualification-results.json").read_text()
    )
    check(
        "qualification-preserved", qualification["qualification"]["qualified"] is True
    )
    executed = study_has_completions()
    check("study-not-executed", not executed, str(executed))
    dirty = study_dirty()
    check("study-scope-clean", not dirty, str(dirty))
    check(
        "hosted-local-separation",
        all("research/rq1/" not in json.dumps(t) for t in manifest["ordered_trials"]),
    )
    return {
        "schema_version": "rq1-local-freeze-gate-v0.2",
        "status": "PASS" if all(x["passed"] for x in checks) else "FAIL",
        "checks": checks,
        "experiment_frozen": False,
        "study_executed": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = validate()
    if args.write:
        (OUT / "FREEZE_GATE_VALIDATION.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
