from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from .freeze import FreezeComponent, ResolutionStatus, validate_freeze_components

ROOT = Path(__file__).resolve().parents[3]
RQ1 = ROOT / "research/rq1"
CANDIDATE = RQ1 / "freeze_candidate"

COMPONENTS = {
    "protocol": ("rq1-protocol-v0.3.0", "METHODOLOGY.md"),
    "scenario_corpus": ("rq1-scenarios-v0.2.0", "../../src/evidence_packets/rq1/scenarios.py"),
    "scenario_drivers": ("rq1-real-stack-drivers-v1", "../../src/evidence_packets/rq1/qualification.py"),
    "collector": ("rq1-collector-v0.3.0", "../../src/evidence_packets/rq1/collector.py"),
    "factual_decomposition": ("json-pointer-leaves-v0.3.0", "../../src/evidence_packets/rq1/canonical.py"),
    "conventional_builder": ("rq1-view-v0.3.0", "../../src/evidence_packets/rq1/presentations.py"),
    "packet_builder": ("rq1-view-v0.3.0", "../../src/evidence_packets/rq1/presentations.py"),
    "relationship_rules": ("equal-source-native-id-v0.3.0", "../../src/evidence_packets/rq1/canonical.py"),
    "equivalence_verifier": ("rq1-lossless-equivalence-v0.3.0", "../../src/evidence_packets/rq1/equivalence.py"),
    "leakage_scanner": ("rq1-leakage-v0.2.0", "../../src/evidence_packets/rq1/leakage.py"),
    "diagnostic_provider_model_config": ("openai-responses-gpt-5.4-2026-03-05-rq1-v1", "freeze_candidate/diagnostic-config.json"),
    "system_prompt": ("rq1-system-prompt-v1", "freeze_candidate/system-prompt.txt"),
    "task_prompt": ("rq1-neutral-task-v1", "freeze_candidate/task-prompt.txt"),
    "context_isolation": ("rq1-stateless-context-v1", "freeze_candidate/PROVIDER_QUALIFICATION.json"),
    "grader": ("rq1-grader-v0.2.0", "../../src/evidence_packets/rq1/grading.py"),
    "reference_resolver": ("rq1-reference-resolver-v1", "../../src/evidence_packets/rq1/references.py"),
    "ontology": ("rq1-ontology-v1", "freeze_candidate/ONTOLOGY.json"),
    "ambiguity_adjudication": ("rq1-blinded-human-adjudication-v1", "freeze_candidate/ADJUDICATION.md"),
    "metrics": ("rq1-metrics-v0.3.0", "METHODOLOGY.md"),
    "effect_threshold": ("symmetric-absolute-0.10-v1", "METHODOLOGY.md"),
    "repetition_policy": ("rq1-five-real-repetitions-v1", "METHODOLOGY.md"),
    "seed_policy": ("rq1-recorded-seed-v1", "EXPERIMENT_MANIFEST.md"),
    "invalidation_rules": ("rq1-invalidation-v0.3.0", "METHODOLOGY.md"),
    "software_versions": ("rq1-software-stack-v1", "freeze_candidate/software-versions.json"),
    "git_commit": ("working-tree-content-v1", "freeze_candidate/git-state.json"),
}


def _source(reference: str) -> Path:
    return (RQ1 / reference).resolve()


def _hash(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> dict:
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    dirty_all = subprocess.run(
        ["git", "status", "--porcelain", "--", "research/rq1", "src/evidence_packets/rq1", "tests/unit/test_rq1.py"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    generated = {
        "research/rq1/freeze_candidate/FREEZE_CANDIDATE.json",
        "research/rq1/freeze_candidate/FREEZE_GATE_VALIDATION.json",
        "research/rq1/freeze_candidate/git-state.json",
    }
    dirty = [
        line for line in dirty_all
        if line[3:] not in generated
    ]
    git_state = {"head": commit, "rq1_worktree_clean": not dirty, "entries": dirty}
    git_path = CANDIDATE / "git-state.json"
    git_path.write_text(json.dumps(git_state, indent=2) + "\n")
    components = []
    for name, (version, reference) in COMPONENTS.items():
        if name == "git_commit":
            version = commit
        status = ResolutionStatus.RESOLVED
        if name == "context_isolation":
            qualification = json.loads(
                (CANDIDATE / "PROVIDER_QUALIFICATION.json").read_text()
            )
            if qualification.get("status") != "PASS":
                status = ResolutionStatus.UNRESOLVED
        if name == "git_commit" and dirty:
            status = ResolutionStatus.UNRESOLVED
        components.append(
            FreezeComponent(name, version, _hash(_source(reference)), status, reference)
        )
    validation = "PASS"
    error = None
    try:
        validate_freeze_components(tuple(components))
    except ValueError as exc:
        validation, error = "FAIL", str(exc)
    return {
        "freeze_schema_version": "rq1-freeze-candidate-v1",
        "status": (
            "FREEZE_CANDIDATE_READY_NOT_FROZEN"
            if validation == "PASS"
            else "FREEZE_CANDIDATE_INCOMPLETE_NOT_FROZEN"
        ),
        "study_executed": False,
        "validation": validation,
        "validation_error": error,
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


if __name__ == "__main__":
    record = build()
    (CANDIDATE / "FREEZE_CANDIDATE.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    (CANDIDATE / "FREEZE_GATE_VALIDATION.json").write_text(
        json.dumps(
            {"validation": record["validation"], "error": record["validation_error"]},
            indent=2,
        ) + "\n"
    )
