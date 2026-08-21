from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NeutralScenarioFixture:
    implementation_id: str
    fixture_path: str
    operation: str
    primary: bool = True


CORPUS_VERSION = "rq1-scenarios-v0.2.0"
FIXTURES = tuple(
    NeutralScenarioFixture(
        f"impl-{i:03d}",
        f"fixtures/unit_{i:02d}/step.sql",
        "control" if i == 1 else f"variant-{i:02d}",
        i != 13,
    )
    for i in range(1, 14)
)


@dataclass(frozen=True)
class ExecutionMetadata:
    experiment_run_id: str
    started_at: str
    dag_run_id: str
    dbt_invocation_id: str | None
    postgres_session_id: str | None
    capture_hash: str
    fixture_replay: bool


def check_repetition_independence(
    rows: tuple[ExecutionMetadata, ...],
) -> tuple[str, ...]:
    failures = []
    for field in ("experiment_run_id", "started_at", "dag_run_id", "capture_hash"):
        values = [getattr(row, field) for row in rows]
        if len(values) != len(set(values)):
            failures.append(f"repeated {field}")
    if any(row.fixture_replay for row in rows):
        failures.append("fixture replay is not an independent execution")
    return tuple(failures)
