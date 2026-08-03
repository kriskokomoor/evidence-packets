from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

from .redaction import redact_message
from .util import sha256_text


def _git(project_dir: Path, *args: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(project_dir), *args],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def _safe_repository_identity(value: str | None) -> str | None:
    if not value:
        return None
    # Remove URL userinfo while preserving scheme/host/path identity.
    value = re.sub(r"(https?://)[^/@\s]+@", r"\1", value)
    value = redact_message(value)
    return None if "[REDACTED]" in value else value


def collect_git_context(project_dir: Path) -> dict[str, Any]:
    sha = _git(project_dir, "rev-parse", "HEAD")
    branch = _git(project_dir, "branch", "--show-current")
    status = _git(project_dir, "status", "--porcelain")
    configured_repository = os.getenv("EVIDENCE_REPOSITORY_ID")
    remote = _git(project_dir, "config", "--get", "remote.origin.url")
    diff = _git(project_dir, "diff", "--no-ext-diff", "--binary")
    repository = _safe_repository_identity(
        configured_repository
    ) or _safe_repository_identity(remote)
    dirty = bool(status) if status is not None else None
    return {
        "repository": repository,
        "repository_identity_source": (
            "EVIDENCE_REPOSITORY_ID"
            if configured_repository and repository
            else "git.remote.origin.url"
            if repository
            else None
        ),
        "git_commit_sha": sha,
        "git_branch": branch,
        "git_dirty": dirty,
        "dirty_diff_hash": sha256_text(diff) if dirty and diff is not None else None,
        "source_reconstructable": bool(sha and not dirty),
        "provenance_limitation": (
            "Dirty working tree is not reconstructable from commit and diff hash alone."
            if dirty
            else "No Git repository identity was available."
            if sha is None
            else None
        ),
    }
