from __future__ import annotations

import json
from pathlib import Path

from .models import ScenarioDefinition


def default_corpus_root() -> Path:
    return Path(__file__).resolve().parents[3] / "research" / "benchmark" / "scenarios"


def load_scenarios(root: Path | None = None) -> tuple[ScenarioDefinition, ...]:
    location = root or default_corpus_root()
    scenarios = [
        ScenarioDefinition.from_dict(json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(location.glob("*.json"))
    ]
    ids = [x.scenario_id for x in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario corpus contains duplicate scenario_id values")
    return tuple(scenarios)


def load_scenario(scenario_id: str, root: Path | None = None) -> ScenarioDefinition:
    for scenario in load_scenarios(root):
        if scenario.scenario_id == scenario_id:
            return scenario
    raise KeyError(f"Unknown benchmark scenario: {scenario_id}")
