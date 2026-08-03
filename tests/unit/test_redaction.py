import json
from pathlib import Path

from evidence_packets.artifacts import capture_json_artifact
from evidence_packets.redaction import (
    REDACTED,
    is_sensitive_key,
    redact_recursive,
    sanitize_command,
    sanitize_dbt_args,
)


def test_redaction_is_recursive_allowlisted_and_avoids_substring_false_positives() -> (
    None
):
    value, changed = redact_recursive(
        {
            "password": "no",
            "nested": [{"access-token": "no"}],
            "monkey": "safe",
            "keyboard": "safe",
        }
    )
    assert changed
    assert value["password"] == REDACTED
    assert value["nested"][0]["access-token"] == REDACTED
    assert value["monkey"] == "safe"
    assert value["keyboard"] == "safe"
    assert is_sensitive_key("private-key")
    assert not is_sensitive_key("primary_key")

    args, keys = sanitize_dbt_args(
        {
            "target": "dev",
            "select": ["tag:daily"],
            "vars": {"token": "no"},
            "password": "no",
            "unknown_future_arg": "no",
        }
    )
    assert args["target"] == "dev"
    assert args["vars"] == REDACTED
    assert args["password"] == REDACTED
    assert args["unknown_future_arg"] == REDACTED
    assert keys == ["password", "unknown_future_arg", "vars"]
    assert sanitize_command("dbt build --vars x --token=abc") == (
        "dbt build --vars [REDACTED] --token=[REDACTED]"
    )


def test_artifact_capture_missing_invalid_and_sanitized(tmp_path: Path) -> None:
    missing = capture_json_artifact(tmp_path / "manifest.json", required=True)
    assert missing.capture_status == "missing"
    (tmp_path / "manifest.json").write_text("{bad")
    invalid = capture_json_artifact(tmp_path / "manifest.json", required=True)
    assert invalid.capture_status == "invalid"
    (tmp_path / "manifest.json").write_text(
        json.dumps({"password": "no", "monkey": "yes"})
    )
    captured = capture_json_artifact(tmp_path / "manifest.json", required=True)
    assert captured.capture_status == "captured"
    assert captured.content_json == {"password": REDACTED, "monkey": "yes"}
    assert captured.redaction_applied

    (tmp_path / "run_results.json").write_text(
        json.dumps(
            {
                "args": {"vars": {"ordinary_name": "still-sensitive"}, "target": "dev"},
                "results": [],
            }
        )
    )
    run_results = capture_json_artifact(tmp_path / "run_results.json", required=True)
    assert run_results.content_json["args"]["vars"] == REDACTED
