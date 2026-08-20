from __future__ import annotations

import os
import subprocess

import pytest


@pytest.mark.level_c
@pytest.mark.skipif(
    not os.getenv("RUN_EVIDENCE_LEVEL_C"),
    reason="set RUN_EVIDENCE_LEVEL_C=1 for isolated infrastructure",
)
def test_level_c_reference_stack_is_reachable() -> None:
    result = subprocess.run(
        ["docker", "ps", "--format", "{{.Names}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "airflow-airflow-worker-1" in result.stdout
    assert "postgres_db" in result.stdout
