from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).parents[2]
ALLOWED_FILES = {
    Path("docs/development/2026-07-lossless-dbt-evidence-ingestion.md"),
    Path("docs/research/current-evidence-inventory.json"),
    Path("docs/research/current-state-and-gap-analysis.md"),
    Path("sql/003_rename_legacy_packet_objects.sql"),
    Path("tests/unit/test_terminology.py"),
}
DEPRECATED_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"execution packet",
        r"execution packets",
        r"executionpacket",
        r"executionpackets",
        r"execution_packet",
        r"execution_packets",
        r"execution-packet",
        r"execution-packets",
        r"packet execution",
    )
]


def test_deprecated_execution_packet_terms_are_confined_to_historical_or_compatibility_files() -> (
    None
):
    unexpected: list[str] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(REPO_ROOT)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if relative in ALLOWED_FILES:
            continue
        if path.suffix in {".pyc", ".pyo"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pattern in DEPRECATED_PATTERNS:
            if pattern.search(text):
                unexpected.append(f"{relative}: {pattern.pattern}")
                break
    assert unexpected == []
