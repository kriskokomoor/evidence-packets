from __future__ import annotations

import hashlib
import re
from typing import Any

REDACTION_POLICY_VERSION = "dbt-safe-args-v1"
REDACTED = "[REDACTED]"

_SENSITIVE_KEYS = {
    "access_token",
    "connection_string",
    "credential",
    "credentials",
    "dsn",
    "key",
    "password",
    "private",
    "private_key",
    "refresh_token",
    "secret",
    "token",
}
_SAFE_DBT_ARGS = {
    "defer",
    "exclude",
    "favor_state",
    "indirect_selection",
    "log_format",
    "log_level",
    "partial_parse",
    "printer_width",
    "project_dir",
    "quiet",
    "resource_types",
    "select",
    "show",
    "state",
    "target",
    "threads",
    "use_colors",
    "version_check",
    "warn_error",
    "which",
    "write_json",
}


def _normalized_key(key: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def is_sensitive_key(key: object) -> bool:
    return _normalized_key(key) in _SENSITIVE_KEYS


def redact_recursive(value: Any) -> tuple[Any, bool]:
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        changed = False
        for key, item in value.items():
            if is_sensitive_key(key):
                result[str(key)] = REDACTED
                changed = True
            else:
                result[str(key)], nested = redact_recursive(item)
                changed = changed or nested
        return result, changed
    if isinstance(value, list):
        result = []
        changed = False
        for item in value:
            clean, nested = redact_recursive(item)
            result.append(clean)
            changed = changed or nested
        return result, changed
    return value, False


def sanitize_dbt_args(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    sanitized: dict[str, Any] = {}
    redacted: list[str] = []
    for key, value in args.items():
        normalized = _normalized_key(key)
        if normalized == "vars" or is_sensitive_key(key):
            sanitized[str(key)] = REDACTED
            redacted.append(str(key))
        elif normalized in _SAFE_DBT_ARGS:
            sanitized[str(key)], changed = redact_recursive(value)
            if changed:
                redacted.append(str(key))
        else:
            # Preserve the field name and the fact that a value existed without
            # persisting an unreviewed argument value.
            sanitized[str(key)] = REDACTED
            redacted.append(str(key))
    return sanitized, sorted(redacted)


def sanitize_artifact(
    value: dict[str, Any], logical_name: str
) -> tuple[dict[str, Any], bool]:
    sanitized, changed = redact_recursive(value)
    if logical_name == "run_results.json":
        args = sanitized.get("args")
        if isinstance(args, dict):
            sanitized_args, redacted_keys = sanitize_dbt_args(args)
            sanitized["args"] = sanitized_args
            if redacted_keys:
                sanitized["_evidence_redaction"] = {
                    "policy": REDACTION_POLICY_VERSION,
                    "redacted_argument_keys": redacted_keys,
                }
                changed = True

    def redact_sql(item: Any) -> Any:
        nonlocal changed
        if isinstance(item, dict):
            result = {}
            for key, nested in item.items():
                if _normalized_key(key) in {
                    "compiled_code",
                    "compiled_sql",
                    "raw_code",
                    "raw_sql",
                }:
                    digest = hashlib.sha256(str(nested).encode("utf-8")).hexdigest()
                    result[key] = f"[REDACTED_SQL sha256:{digest}]"
                    changed = True
                else:
                    result[key] = redact_sql(nested)
            return result
        if isinstance(item, list):
            return [redact_sql(nested) for nested in item]
        return item

    return redact_sql(sanitized), changed


def redact_message(message: object, limit: int = 1000) -> str:
    text = str(message)
    text = re.sub(
        r"(?i)\\b(password|secret|token|credential|dsn|connection_string)\\b"
        r"\\s*[:=]\\s*[^\\s,;]+",
        lambda match: match.group(1) + "=" + REDACTED,
        text,
    )
    text = re.sub(r"(?i)postgres(?:ql)?://[^\\s]+", "postgresql://" + REDACTED, text)
    return text[:limit]


def sanitize_command(command: str | None) -> str | None:
    if command is None:
        return None
    tokens = command.split()
    result: list[str] = []
    redact_next = False
    for token in tokens:
        if redact_next:
            result.append(REDACTED)
            redact_next = False
            continue
        if token.startswith("--"):
            option, separator, _value = token.partition("=")
            normalized = _normalized_key(option.removeprefix("--"))
            if normalized == "vars" or is_sensitive_key(normalized):
                result.append(option + ("=" + REDACTED if separator else ""))
                redact_next = not separator
                continue
        result.append(token)
    return redact_message(" ".join(result))
