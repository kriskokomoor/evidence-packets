import subprocess
from pathlib import Path

import pytest

from evidence_packets.git_context import collect_git_context


def test_git_context_no_repo_clean_dirty_and_missing_remote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    no_repo = collect_git_context(tmp_path)
    assert no_repo["git_commit_sha"] is None
    assert no_repo["source_reconstructable"] is False

    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.email", "fixture@example.invalid"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.name", "Fixture"],
        check=True,
    )
    tracked = tmp_path / "model.sql"
    tracked.write_text("select 1\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "model.sql"], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-q", "-m", "fixture"], check=True
    )
    clean = collect_git_context(tmp_path)
    assert clean["git_dirty"] is False
    assert clean["repository"] is None
    assert clean["source_reconstructable"] is True

    tracked.write_text("select 2\n")
    dirty = collect_git_context(tmp_path)
    assert dirty["git_dirty"] is True
    assert dirty["dirty_diff_hash"].startswith("sha256:")
    assert dirty["source_reconstructable"] is False

    monkeypatch.setenv(
        "EVIDENCE_REPOSITORY_ID", "https://user:password@example.invalid/repo.git"
    )
    configured = collect_git_context(tmp_path)
    assert configured["repository"] == "https://example.invalid/repo.git"
    assert configured["repository_identity_source"] == "EVIDENCE_REPOSITORY_ID"
