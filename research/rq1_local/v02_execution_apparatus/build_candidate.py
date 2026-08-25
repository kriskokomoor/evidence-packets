#!/usr/bin/env python3
"""Build the execution-complete candidate from already generated immutable corpus files."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
REPO = ROOT.parents[2]
PRIOR = REPO / "research/rq1_local/v02/freeze_candidate"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(REPO))


def main() -> None:
    corpus = json.loads((ROOT / "EXECUTION_CORPUS.json").read_text())
    if corpus["valid_bindings"] != 60 or not corpus["all_ready"]:
        raise RuntimeError("complete validated execution corpus required")
    apparatus_files = sorted(
        p for p in ROOT.rglob("*")
        if p.is_file()
        and p.name not in {"NEW_FREEZE_CANDIDATE.json"}
        and "__pycache__" not in p.parts
        and not ("work" in p.parts and "target" in p.parts)
        and not ("dbt_project" in p.parts and "logs" in p.parts)
    )
    prior_files = [
        PRIOR / "FREEZE_CANDIDATE.json",
        PRIOR / "trial-manifest.json",
        PRIOR / "runtime-pin.json",
        PRIOR / "diagnostic-config.json",
        PRIOR / "invalidation-rules.json",
        PRIOR / "study_runner.py",
        REPO / "research/rq1_local/v02/protocol.py",
        REPO / "research/rq1_local/v02/ontology-v0.2.json",
        REPO / "research/rq1_local/REFERENCE_STACK.json",
    ]
    candidate = {
        "schema_version": "rq1-local-execution-complete-freeze-candidate-v0.2.1",
        "status": "READY_FOR_INDEPENDENT_RE_FREEZE_REVIEW_NOT_FROZEN",
        "experiment_frozen": False,
        "diagnostic_requests_executed": 0,
        "prior_freeze": {
            "classification": "EXECUTION_INCOMPLETE_PRE_INFERENCE",
            "study_content_commit": "353443c62aacb61a0bb15a4a63c65624a89a6a4a",
            "freeze_attestation_commit": "6fb01836fc4699a3ae83e8529ea66f2fcde1a862",
            "formal_status_commit": "7579364120859cb6090199299ec1570da47904ec",
        },
        "preserved_design": {
            "scenarios": 12,
            "repetitions_per_scenario": 5,
            "matched_pairs": 60,
            "diagnostic_trials": 120,
            "randomization_seed": "rq1-local-v02-freeze-20260825-7f3c91d2",
            "request_hard_limit": 120,
            "external_inference": 0,
            "paid_inference": 0,
        },
        "execution_apparatus": {
            "generation_sequence": "all 60 validated and attested before diagnostic inference",
            "scenario_drivers": 12,
            "valid_bindings": 60,
            "canonical_captures": 60,
            "conventional_presentations": 60,
            "packet_presentations": 60,
            "equivalence_passed": 60,
            "leakage_passed": 60,
            "relationship_traceability_passed": 60,
            "unique_execution_ids": corpus["unique_execution_ids"],
            "collector_scenario_blind": True,
            "binding_eligibility_fail_closed": True,
        },
        "component_files": {rel(p): sha(p) for p in prior_files + apparatus_files},
        "required_components_resolved": True,
    }
    (ROOT / "NEW_FREEZE_CANDIDATE.json").write_text(json.dumps(candidate, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
