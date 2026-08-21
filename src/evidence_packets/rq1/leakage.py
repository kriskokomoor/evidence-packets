from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class LeakageFinding:
    token: str
    location: str


@dataclass(frozen=True)
class LeakageResult:
    valid: bool
    findings: tuple[LeakageFinding, ...]


def scan_artifacts(
    artifacts: dict[str, Any], private_tokens: set[str]
) -> LeakageResult:
    """Scan answer-key tokens, not natural operational words such as 'failure'."""
    findings = []
    for location, value in artifacts.items():
        rendered = json.dumps(
            value, default=lambda x: x.__dict__, sort_keys=True
        ).casefold()
        for token in private_tokens:
            if token.casefold() in rendered:
                findings.append(LeakageFinding(token, location))
    return LeakageResult(not findings, tuple(findings))


FORBIDDEN_FIXTURE_TERMS = {
    "missing_relation",
    "sql_failure",
    "test_failure",
    "ground_truth",
    "expected_evidence",
    "benchmark_scenario",
}


def lint_fixture_names(paths: list[Path]) -> tuple[str, ...]:
    return tuple(
        str(path)
        for path in paths
        if any(term in str(path).casefold() for term in FORBIDDEN_FIXTURE_TERMS)
    )
