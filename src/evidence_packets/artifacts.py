from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .redaction import redact_message, sanitize_artifact
from .util import canonical_json, sha256_bytes


@dataclass(frozen=True)
class CapturedArtifact:
    logical_name: str
    source_artifact_type: str
    artifact_schema_version: str | None
    media_type: str
    content_hash: str | None
    byte_size: int | None
    content_json: dict[str, Any] | None
    capture_status: str
    event_time: str | None = None
    error_code: str | None = None
    error_message_redacted: str | None = None
    redaction_applied: bool = False


def capture_json_artifact(path: Path, *, required: bool) -> CapturedArtifact:
    logical_name = path.name
    if not path.exists():
        return CapturedArtifact(
            logical_name,
            logical_name,
            None,
            "application/json",
            None,
            None,
            None,
            "missing",
            error_code="REQUIRED_ARTIFACT_MISSING" if required else None,
            error_message_redacted="Required artifact is missing."
            if required
            else "Optional artifact is missing.",
        )
    try:
        raw = path.read_bytes()
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise TypeError("artifact root must be a JSON object")
        sanitized, redacted = sanitize_artifact(parsed, logical_name)
        sanitized_bytes = canonical_json(sanitized)
        metadata = (
            sanitized.get("metadata")
            if isinstance(sanitized.get("metadata"), dict)
            else {}
        )
        return CapturedArtifact(
            logical_name=logical_name,
            source_artifact_type=logical_name,
            artifact_schema_version=metadata.get("dbt_schema_version"),
            media_type="application/json",
            content_hash=sha256_bytes(sanitized_bytes),
            byte_size=len(sanitized_bytes),
            content_json=sanitized,
            capture_status="captured",
            event_time=metadata.get("generated_at"),
            redaction_applied=redacted,
        )
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        return CapturedArtifact(
            logical_name,
            logical_name,
            None,
            "application/json",
            None,
            path.stat().st_size,
            None,
            "invalid",
            error_code="INVALID_JSON",
            error_message_redacted=redact_message(exc),
        )
