"""Private answer-key storage.

Only the controller and grader receive the unexported capability needed to read this
registry. Collection, presentation, and diagnosis modules do not import this module.
"""

from __future__ import annotations

from dataclasses import dataclass


class _GroundTruthCapability:
    pass


@dataclass(frozen=True)
class GroundTruth:
    classification: str
    acceptable_alternatives: tuple[str, ...] = ()


class GroundTruthRegistry:
    def __init__(self, capability: _GroundTruthCapability):
        self._capability = capability
        self._records: dict[str, GroundTruth] = {}

    def record(
        self, capability: _GroundTruthCapability, run_id: str, truth: GroundTruth
    ) -> None:
        self._authorize(capability)
        self._records[run_id] = truth

    def read(self, capability: _GroundTruthCapability, run_id: str) -> GroundTruth:
        self._authorize(capability)
        return self._records[run_id]

    def _authorize(self, capability: _GroundTruthCapability) -> None:
        if capability is not self._capability:
            raise PermissionError("ground truth capability required")


def _new_registry() -> tuple[GroundTruthRegistry, _GroundTruthCapability]:
    capability = _GroundTruthCapability()
    return GroundTruthRegistry(capability), capability
