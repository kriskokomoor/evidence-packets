from __future__ import annotations

from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .util import read_json


def validate_json_document(document: Any, schema_path: Path, *, label: str) -> None:
    schema = read_json(schema_path)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(document), key=lambda error: list(error.path))
    if errors:
        details = "\n".join(
            f"- {'/'.join(map(str, error.path)) or '<root>'}: {error.message}"
            for error in errors
        )
        raise ValueError(f"{label} failed schema validation:\n{details}")


def validate_evidence_packet(packet: dict[str, Any], schema_path: Path) -> None:
    validate_json_document(packet, schema_path, label="Evidence Packet")
