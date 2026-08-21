from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from .equivalence import EquivalenceResult


class ResolutionStatus(StrEnum):
    RESOLVED = "RESOLVED"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class FreezeComponent:
    component_name: str
    version: str | None
    content_hash: str | None
    status: ResolutionStatus
    source_reference: str | None


REQUIRED_COMPONENTS = {
    "protocol",
    "scenario_corpus",
    "scenario_drivers",
    "collector",
    "factual_decomposition",
    "conventional_builder",
    "packet_builder",
    "relationship_rules",
    "equivalence_verifier",
    "leakage_scanner",
    "diagnostic_provider_model_config",
    "system_prompt",
    "task_prompt",
    "context_isolation",
    "grader",
    "reference_resolver",
    "ontology",
    "ambiguity_adjudication",
    "metrics",
    "effect_threshold",
    "repetition_policy",
    "seed_policy",
    "invalidation_rules",
    "software_versions",
    "git_commit",
}
HASH_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")


def validate_freeze_components(components: tuple[FreezeComponent, ...]) -> None:
    by_name = {item.component_name: item for item in components}
    if len(by_name) != len(components):
        raise ValueError("freeze gate failed: duplicate component names")
    missing = REQUIRED_COMPONENTS - by_name.keys()
    invalid = sorted(
        name
        for name, item in by_name.items()
        if item.status is not ResolutionStatus.RESOLVED
        or not item.version
        or not item.source_reference
        or not item.content_hash
        or not HASH_PATTERN.fullmatch(item.content_hash)
    )
    if missing or invalid:
        raise ValueError(
            f"freeze gate failed: missing={sorted(missing)} invalid={invalid}"
        )
    provider = by_name["diagnostic_provider_model_config"]
    if (
        "latest" in provider.version.casefold()
        or "alias" in provider.version.casefold()
    ):
        raise ValueError("freeze gate failed: diagnostic model must be snapshot-pinned")


def validate_component_hashes(
    components: tuple[FreezeComponent, ...], content_by_reference: dict[str, bytes]
) -> None:
    stale = [
        item.component_name
        for item in components
        if item.source_reference in content_by_reference
        and item.content_hash
        != "sha256:" + hashlib.sha256(
            content_by_reference[item.source_reference]
        ).hexdigest()
    ]
    if stale:
        raise ValueError(f"freeze gate failed: stale hashes={sorted(stale)}")


def validate_study_scope_status(porcelain_lines: tuple[str, ...]) -> None:
    if porcelain_lines:
        raise ValueError(
            "freeze gate failed: study-critical worktree is not clean: "
            + repr(porcelain_lines)
        )


def validate_attestation_commit(
    root: Path,
    attestation_commit: str,
    study_content_commit: str,
    required_paths: tuple[str, ...],
) -> None:
    parent = subprocess.run(
        ["git", "rev-parse", f"{attestation_commit}^"], cwd=root, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    changed = tuple(
        sorted(
            subprocess.run(
                [
                    "git", "diff-tree", "--no-commit-id", "--name-only", "-r",
                    attestation_commit,
                ],
                cwd=root, check=True, capture_output=True, text=True,
            ).stdout.splitlines()
        )
    )
    if parent != study_content_commit or changed != tuple(sorted(required_paths)):
        raise ValueError("freeze gate failed: invalid two-stage attestation topology")
    for path in required_paths:
        subprocess.run(
            ["git", "cat-file", "-e", f"{attestation_commit}:{path}"],
            cwd=root, check=True, capture_output=True,
        )


def validate_equivalence_gate(results: tuple[EquivalenceResult, ...]) -> None:
    if not results or any(
        not item.valid
        or item.source_to_packet_coverage != 1.0
        or item.packet_to_source_coverage != 1.0
        or item.duplicate_mappings
        or item.untraceable_packet_facts
        for item in results
    ):
        raise ValueError("freeze gate failed: qualification equivalence is not 100%")


def create_freeze_record(
    root: Path,
    components: tuple[FreezeComponent, ...],
    manifest_version: str,
    equivalence_results: tuple[EquivalenceResult, ...],
) -> dict:
    validate_freeze_components(components)
    validate_equivalence_gate(equivalence_results)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return {
        "freeze_schema_version": "rq1-freeze-candidate-v1",
        "status": "FREEZE_CANDIDATE_NOT_FROZEN",
        "generated_at": datetime.now(UTC).isoformat(),
        "git_commit": commit,
        "experiment_manifest_version": manifest_version,
        "components": [asdict(item) for item in components],
        "change_policy": "Version, invalidate affected trials, rerun both treatments.",
    }


def write_freeze_record(path: Path, record: dict) -> None:
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
