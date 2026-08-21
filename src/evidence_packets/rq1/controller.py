from __future__ import annotations

import json
import random
import secrets
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from .ground_truth import GroundTruth, GroundTruthRegistry, _new_registry


@dataclass(frozen=True)
class ScenarioImplementation:
    implementation_id: str
    classification: str
    acceptable_alternatives: tuple[str, ...] = ()


class FaultGenerator(Protocol):
    def initiate(self, implementation_id: str, experiment_run_id: str) -> None: ...


@dataclass(frozen=True)
class TrialPlan:
    experiment_run_id: str
    implementation_id: str
    repetition: int
    ordinal: int
    randomization_seed: int
    presentation_order: tuple[str, str]


class ExperimentController:
    """The sole bridge between fault implementation and private answer key."""

    def __init__(self) -> None:
        self._registry, self._capability = _new_registry()

    @property
    def registry_for_grader(self) -> tuple[GroundTruthRegistry, object]:
        return self._registry, self._capability

    def schedule(
        self, scenarios: Iterable[ScenarioImplementation], repetitions: int, seed: int
    ) -> tuple[TrialPlan, ...]:
        if repetitions < 1:
            raise ValueError("repetitions must be positive")
        rows = [
            (scenario, repetition)
            for scenario in scenarios
            for repetition in range(repetitions)
        ]
        random.Random(seed).shuffle(rows)
        plans = []
        for ordinal, (scenario, repetition) in enumerate(rows):
            run_id = secrets.token_hex(16)
            self._registry.record(
                self._capability,
                run_id,
                GroundTruth(scenario.classification, scenario.acceptable_alternatives),
            )
            conditions = ["raw", "packet"]
            random.Random(f"{seed}:{ordinal}").shuffle(conditions)
            plans.append(
                TrialPlan(
                    run_id,
                    scenario.implementation_id,
                    repetition,
                    ordinal,
                    seed,
                    (conditions[0], conditions[1]),
                )
            )
        return tuple(plans)

    def write_trial_manifest(
        self, path: Path, plans: Iterable[TrialPlan], protocol_version: str
    ) -> None:
        """Persist the public schedule without the private classification mapping."""
        document = {
            "schema_version": "rq1-trials-v0.1.0",
            "protocol_version": protocol_version,
            "trials": [asdict(plan) for plan in plans],
        }
        path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")

    def initiate(self, plan: TrialPlan, generator: FaultGenerator) -> None:
        """Start a condition without disclosing its private diagnostic label."""
        generator.initiate(plan.implementation_id, plan.experiment_run_id)
