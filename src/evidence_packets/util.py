from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def sha256_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def sha256_text(value: str) -> str:
    return sha256_bytes(value.encode("utf-8"))


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def packet_hash(packet_without_hash: dict[str, Any]) -> str:
    value = json.loads(json.dumps(packet_without_hash))
    identity = value.get("identity", {})
    if isinstance(identity, dict) and identity.get("packet_schema_version") == "0.2.0":
        identity["packet_id"] = ""
        identity["packet_created_at"] = ""
    integrity = value.get("integrity", {})
    if isinstance(integrity, dict):
        integrity["packet_content_hash"] = ""
    return sha256_bytes(canonical_json(value))
