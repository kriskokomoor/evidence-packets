from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from .freeze import FreezeComponent, ResolutionStatus, validate_freeze_components

ROOT = Path(__file__).resolve().parents[3]
CANDIDATE = ROOT / "research/rq1/freeze_candidate"
ATTESTATION_PATHS = (
    "research/rq1/freeze_candidate/FREEZE_CANDIDATE.json",
    "research/rq1/freeze_candidate/FREEZE_GATE_VALIDATION.json",
    "research/rq1/freeze_candidate/git-state.json",
)
SCOPE = ("research/rq1", "src/evidence_packets/rq1", "tests/unit/test_rq1.py")

COMPONENTS = {
    "protocol": ("rq1-protocol-v0.4.0", "research/rq1/METHODOLOGY.md"),
    "scenario_corpus": ("rq1-scenarios-v0.2.0", "src/evidence_packets/rq1/scenarios.py"),
    "scenario_drivers": ("rq1-real-stack-drivers-v1", "src/evidence_packets/rq1/qualification.py"),
    "collector": ("rq1-collector-v0.3.0", "src/evidence_packets/rq1/collector.py"),
    "factual_decomposition": ("json-pointer-leaves-v0.3.0", "src/evidence_packets/rq1/canonical.py"),
    "conventional_builder": ("rq1-view-v0.3.0", "src/evidence_packets/rq1/presentations.py"),
    "packet_builder": ("rq1-view-v0.4.0-grouped", "src/evidence_packets/rq1/presentations.py"),
    "relationship_rules": ("equal-source-native-id-v0.3.0", "src/evidence_packets/rq1/canonical.py"),
    "equivalence_verifier": ("rq1-lossless-equivalence-v0.3.0", "src/evidence_packets/rq1/equivalence.py"),
    "leakage_scanner": ("rq1-leakage-v0.2.0", "src/evidence_packets/rq1/leakage.py"),
    "diagnostic_provider_model_config": ("openai-responses-gpt-5.4-2026-03-05-rq1-v1", "research/rq1/freeze_candidate/diagnostic-config.json"),
    "system_prompt": ("rq1-system-prompt-v1", "research/rq1/freeze_candidate/system-prompt.txt"),
    "task_prompt": ("rq1-neutral-task-v1", "research/rq1/freeze_candidate/task-prompt.txt"),
    "context_isolation": ("rq1-stateless-context-v04", "research/rq1/freeze_candidate/PROVIDER_QUALIFICATION.json"),
    "grader": ("rq1-grader-v0.2.0", "src/evidence_packets/rq1/grading.py"),
    "reference_resolver": ("rq1-reference-resolver-v1", "src/evidence_packets/rq1/references.py"),
    "ontology": ("rq1-ontology-v1", "research/rq1/freeze_candidate/ONTOLOGY.json"),
    "ambiguity_adjudication": ("rq1-blinded-human-adjudication-v1", "research/rq1/freeze_candidate/ADJUDICATION.md"),
    "metrics": ("rq1-metrics-v0.4.0-size-disclosed", "research/rq1/METHODOLOGY.md"),
    "effect_threshold": ("symmetric-absolute-0.10-v1", "research/rq1/METHODOLOGY.md"),
    "repetition_policy": ("rq1-five-real-repetitions-v1", "research/rq1/METHODOLOGY.md"),
    "seed_policy": ("rq1-recorded-seed-v1", "research/rq1/EXPERIMENT_MANIFEST.md"),
    "invalidation_rules": ("rq1-invalidation-v0.3.0", "research/rq1/METHODOLOGY.md"),
    "software_versions": ("rq1-software-stack-v1", "research/rq1/freeze_candidate/software-versions.json"),
    "git_commit": ("derived", "git-object"),
}


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout


def _blob(commit: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=ROOT, check=True,
        capture_output=True,
    ).stdout


def _sha(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def build(study_content_commit: str | None = None) -> dict:
    commit = study_content_commit or _git("rev-parse", "HEAD").strip()
    head = _git("rev-parse", "HEAD").strip()
    if head != commit:
        raise ValueError("freeze candidate must be generated with study content at HEAD")
    status = _git("status", "--porcelain", "--", *SCOPE).splitlines()
    if status:
        raise ValueError(f"study-critical scope is not clean: {status}")

    components = []
    for name, (version, source) in COMPONENTS.items():
        if name == "git_commit":
            component = FreezeComponent(
                name, commit, _sha(commit.encode()), ResolutionStatus.RESOLVED,
                f"git-object:{commit}",
            )
        else:
            component = FreezeComponent(
                name, version, _sha(_blob(commit, source)),
                ResolutionStatus.RESOLVED, source,
            )
        components.append(component)
    provider = json.loads(
        _blob(commit, "research/rq1/freeze_candidate/PROVIDER_QUALIFICATION.json")
    )
    if provider.get("status") != "PASS":
        raise ValueError("corrected provider qualification is not resolved")
    validate_freeze_components(tuple(components))

    git_state = {
        "schema_version": "rq1-two-stage-git-attestation-v1",
        "study_content_commit": commit,
        "study_scope": list(SCOPE),
        "pre_attestation_porcelain": status,
        "pre_attestation_study_scope_clean": True,
        "attestation_parent_required": commit,
        "attestation_paths_required": list(ATTESTATION_PATHS),
        "attestation_identity_rule": "The attestation commit is the commit containing this file; it must have study_content_commit as its sole parent and change exactly attestation_paths_required.",
    }
    (CANDIDATE / "git-state.json").write_text(
        json.dumps(git_state, indent=2, sort_keys=True) + "\n"
    )
    record = {
        "freeze_schema_version": "rq1-freeze-candidate-v2-two-stage",
        "status": "FREEZE_CANDIDATE_READY_NOT_FROZEN",
        "study_executed": False,
        "experiment_frozen": False,
        "study_content_commit": commit,
        "attestation_commit_identity": "commit-containing-this-record",
        "validation": "PASS",
        "validation_error": None,
        "components": [
            {
                "component_name": item.component_name,
                "version": item.version,
                "content_hash": item.content_hash,
                "status": item.status.value,
                "source_reference": item.source_reference,
            }
            for item in components
        ],
    }
    (CANDIDATE / "FREEZE_CANDIDATE.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    gate = {
        "validation": "PASS",
        "error": None,
        "required_components": len(components),
        "resolved_components": len(components),
        "component_hashes_verified_from_study_commit": True,
        "study_content_commit": commit,
        "study_scope_clean_before_attestation": True,
        "attestation_commit_check": "Verify containing commit parent and exact path diff using git-state.json.",
    }
    (CANDIDATE / "FREEZE_GATE_VALIDATION.json").write_text(
        json.dumps(gate, indent=2, sort_keys=True) + "\n"
    )
    return record


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, sort_keys=True))
