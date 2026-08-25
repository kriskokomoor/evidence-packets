#!/usr/bin/env python3
"""Assemble hashes for Stage-A freeze content. Does not attest or execute."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).parent
STUDY_CONTENT_COMMIT = "d9fb034d3b0321fd63bec090255f02ac6328879f"
PATHS = [
    "protocol.py",
    "CAPTURE_POLICY_V02.md",
    "PACKET_TREATMENT_V02.md",
    "RELATIONSHIP_RULES_V02.md",
    "DIAGNOSTIC_CONTRACT_V02.md",
    "ontology-v0.2.json",
    "diagnostic-prompt-v0.2.txt",
    "diagnostic-schema-v0.2.json",
    "grader-v0.2.json",
    "leakage-report.json",
    "policy-v0.2.json",
    "qualification-results/qualification-results.json",
    "freeze_candidate/runtime-pin.json",
    "freeze_candidate/scenarios.json",
    "freeze_candidate/trial-manifest.json",
    "freeze_candidate/randomization.json",
    "freeze_candidate/diagnostic-config.json",
    "freeze_candidate/invalidation-rules.json",
    "freeze_candidate/resource-guardrails.json",
    "freeze_candidate/software-environment.json",
    "freeze_candidate/study_runner.py",
    "freeze_candidate/freeze_gate.py",
    "freeze_candidate/build_freeze_content.py",
    "freeze_candidate/assemble_candidate.py",
    "freeze_candidate/STUDY_DESIGN.md",
]
ROLES = {
    "capture_implementation": "protocol.py",
    "canonicalization": "protocol.py",
    "conventional_presentation": "protocol.py",
    "packet_presentation": "protocol.py",
    "relationship_derivation": "protocol.py",
    "reference_resolver": "protocol.py",
    "equivalence_implementation": "protocol.py",
    "leakage_validator": "protocol.py",
    "diagnostic_contract": "DIAGNOSTIC_CONTRACT_V02.md",
    "ontology": "ontology-v0.2.json",
    "prompt": "diagnostic-prompt-v0.2.txt",
    "output_schema": "diagnostic-schema-v0.2.json",
    "grader": "grader-v0.2.json",
    "runtime_pin": "freeze_candidate/runtime-pin.json",
    "scenario_definitions": "freeze_candidate/scenarios.json",
    "trial_manifest": "freeze_candidate/trial-manifest.json",
    "randomization": "freeze_candidate/randomization.json",
    "invalidation_rules": "freeze_candidate/invalidation-rules.json",
    "resource_guardrails": "freeze_candidate/resource-guardrails.json",
    "study_runner": "freeze_candidate/study_runner.py",
    "freeze_gate": "freeze_candidate/freeze_gate.py",
    "study_content_builder": "freeze_candidate/build_freeze_content.py",
    "freeze_candidate_assembler": "freeze_candidate/assemble_candidate.py",
    "checkpoint_resume": "freeze_candidate/study_runner.py",
    "software_environment": "freeze_candidate/software-environment.json",
    "qualification_status": "qualification-results/qualification-results.json",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    components = {
        role: {"status": "RESOLVED", "path": path, "sha256": sha(ROOT / path)}
        for role, path in ROLES.items()
    }
    pin = json.loads((OUT / "runtime-pin.json").read_text())
    manifest = json.loads((OUT / "trial-manifest.json").read_text())
    config = json.loads((OUT / "diagnostic-config.json").read_text())
    candidate = {
        "schema_version": "rq1-local-freeze-candidate-v0.2",
        "status": "READY_FOR_FINAL_ATTESTATION_AUDIT_NOT_FROZEN",
        "study_content_commit": STUDY_CONTENT_COMMIT,
        "required_component_count": len(components),
        "resolved_component_count": sum(
            x["status"] == "RESOLVED" for x in components.values()
        ),
        "components": components,
        "component_files": {p: sha(ROOT / p) for p in PATHS},
        "runtime": {
            "model_sha256": pin["model"]["sha256"],
            "llama_server_sha256": pin["llama_cpp"]["sha256"],
            "llama_cpp_build": pin["llama_cpp"]["build"],
            "llama_cpp_commit": pin["llama_cpp"]["commit_full"],
            "server_arguments": [
                "--host",
                "127.0.0.1",
                "--threads",
                "4",
                "--threads-batch",
                "4",
                "--ctx-size",
                "24576",
                "--parallel",
                "1",
                "--seed",
                "42",
                "--no-webui",
            ],
            "diagnostic_configuration": config,
        },
        "study": {
            "scenarios": 12,
            "repetitions_per_scenario": 5,
            "pairs": manifest["planned_pairs"],
            "trials": manifest["planned_requests"],
            "randomization": manifest["randomization"],
            "maximum_requests": 120,
            "automatic_retries": 0,
            "endpoint": "loopback-only",
        },
        "cost": {"external_inference_requests": 0, "paid_inference_requests": 0},
        "study_execution_status": "NOT_EXECUTED",
        "experiment_frozen": False,
    }
    (OUT / "FREEZE_CANDIDATE.json").write_text(
        json.dumps(candidate, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
