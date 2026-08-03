from __future__ import annotations

import json
from pathlib import Path

import pytest

from evidence_packets.cli import main

REPO_ROOT = Path(__file__).parents[2]
FIXTURE_ROOT = REPO_ROOT / "tests/fixtures/corpus/v0.2.0"


def test_assemble_packet_writes_validated_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "packet.json"
    monkeypatch.setattr(
        "sys.argv",
        [
            "evidence-packets",
            "assemble-packet",
            "--fixtures-root",
            str(FIXTURE_ROOT),
            "--collection-run-id",
            "00000000-0000-0000-0000-000000000001",
            "--validate",
            "--output",
            str(output),
        ],
    )
    assert main() == 0
    document = json.loads(output.read_text(encoding="utf-8"))
    assert document["schema_version"] == "0.3.0"
    assert document["subject"]["event_type"] == "pipeline.execution"


def test_assemble_packet_requires_exactly_one_selector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "sys.argv",
        ["evidence-packets", "assemble-packet", "--fixtures-root", str(FIXTURE_ROOT)],
    )
    with pytest.raises(SystemExit, match="requires exactly one"):
        main()


def test_assemble_packet_rejects_dsn_and_fixtures_root_together(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "sys.argv",
        [
            "evidence-packets",
            "assemble-packet",
            "--fixtures-root",
            str(FIXTURE_ROOT),
            "--dsn",
            "postgresql://example/db",
            "--collection-run-id",
            "00000000-0000-0000-0000-000000000001",
        ],
    )
    with pytest.raises(SystemExit, match="only one of"):
        main()


def test_assemble_packet_unknown_collection_run_id_fails_clearly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "sys.argv",
        [
            "evidence-packets",
            "assemble-packet",
            "--fixtures-root",
            str(FIXTURE_ROOT),
            "--collection-run-id",
            "does-not-exist",
        ],
    )
    with pytest.raises(SystemExit, match="No collection run found"):
        main()


def test_assemble_packet_without_dsn_or_fixtures_root_fails_clearly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("EVIDENCE_PACKETS_DSN", raising=False)
    monkeypatch.setattr(
        "sys.argv",
        [
            "evidence-packets",
            "assemble-packet",
            "--collection-run-id",
            "00000000-0000-0000-0000-000000000001",
        ],
    )
    with pytest.raises(SystemExit, match="requires a PostgreSQL DSN"):
        main()


def test_assemble_packet_by_packet_id(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        "sys.argv",
        [
            "evidence-packets",
            "assemble-packet",
            "--fixtures-root",
            str(FIXTURE_ROOT),
            "--packet-id",
            "00000000-0000-0000-0000-000000000202",
            "--validate",
        ],
    )
    assert main() == 0
    document = json.loads(capsys.readouterr().out)
    assert document["schema_version"] == "0.3.0"
