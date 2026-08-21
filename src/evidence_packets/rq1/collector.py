from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from .canonical import (
    CanonicalEvidenceSet,
    CorrelationDerivation,
    FactualRecord,
    SourceArtifact,
    decompose_artifacts,
)


@dataclass(frozen=True)
class CollectionRequest:
    experiment_run_id: str
    dag_run_id: str
    task_instance_id: str
    dbt_invocation_id: str | None
    workload_id: str
    observation_window_start: str
    observation_window_end: str


@dataclass(frozen=True)
class SourceCapture:
    artifacts: tuple[SourceArtifact, ...]


class EvidenceSource(Protocol):
    name: str

    def capture(self, request: CollectionRequest) -> SourceCapture: ...


class ScenarioBlindCollector:
    VERSION = "rq1-collector-v0.3.0"

    def __init__(
        self,
        sources: Iterable[EvidenceSource],
        clock: Callable[[], datetime] | None = None,
    ):
        self._sources = tuple(sources)
        self._clock = clock or (lambda: datetime.now(UTC))

    def collect(self, request: CollectionRequest) -> CanonicalEvidenceSet:
        artifacts, notices = [], []
        for source in self._sources:
            try:
                capture = source.capture(request)
                artifacts.extend(capture.artifacts)
            except Exception as error:  # noqa: BLE001 - preserve degraded capture
                notices.append(
                    {
                        "source": source.name,
                        "outcome": "unavailable",
                        "detail": type(error).__name__,
                    }
                )
        facts = decompose_artifacts(artifacts)
        return CanonicalEvidenceSet.create(
            request.experiment_run_id,
            self._clock().isoformat(),
            self.VERSION,
            artifacts,
            facts,
            _derive_correlations(tuple(facts)),
            notices,
        )


def _derive_correlations(
    facts: tuple[FactualRecord, ...],
) -> tuple[CorrelationDerivation, ...]:
    values: dict[str, list[str]] = {}
    for fact in facts:
        if fact.pointer.endswith(("run_id", "invocation_id", "trace_id")):
            values.setdefault(str(fact.semantic_value), []).append(fact.fact_id)
    return tuple(
        CorrelationDerivation(
            f"rel-{i:04d}", tuple(ids), "equal-source-native-id", value
        )
        for i, (value, ids) in enumerate(sorted(values.items()))
        if len(ids) > 1
    )


class PostgreSQLProbe:
    name = "postgresql"

    def __init__(self, query: Callable[[CollectionRequest], SourceCapture]):
        self._query = query

    def capture(self, request: CollectionRequest) -> SourceCapture:
        return self._query(request)
