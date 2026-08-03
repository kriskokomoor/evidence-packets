from __future__ import annotations

import re
from dataclasses import dataclass

_NAMESPACE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


class DomainValidationError(ValueError):
    """Raised when a source-neutral domain value violates its invariants."""


def _require_namespace(namespace: str, *, label: str) -> str:
    if not _NAMESPACE_PATTERN.match(namespace):
        raise DomainValidationError(
            f"{label} namespace {namespace!r} must be at least two "
            "dot-separated lowercase segments, e.g. 'dbt.invocation_id'."
        )
    return namespace


def _require_nonempty(value: str, *, label: str) -> str:
    if not value:
        raise DomainValidationError(f"{label} must not be empty.")
    return value


@dataclass(frozen=True)
class SourceIdentifier:
    """An identity asserted by a source system, e.g. ``dbt.invocation_id``."""

    namespace: str
    value: str

    def __post_init__(self) -> None:
        _require_namespace(self.namespace, label="SourceIdentifier")
        _require_nonempty(self.value, label="SourceIdentifier.value")


CorrelationMethod = str
"""One of: exact, propagated, derived, temporal, heuristic."""

_CORRELATION_METHODS = {"exact", "propagated", "derived", "temporal", "heuristic"}


@dataclass(frozen=True)
class CorrelationKey:
    """A value used to associate evidence across sources.

    ``method`` distinguishes identifiers a source directly asserted
    (``exact``, ``propagated``) from correlations this codebase inferred
    (``derived``, ``temporal``, ``heuristic``); the two must never be treated
    as equally authoritative by downstream consumers.
    """

    namespace: str
    value: str
    method: CorrelationMethod
    confidence: float | None = None

    def __post_init__(self) -> None:
        _require_namespace(self.namespace, label="CorrelationKey")
        _require_nonempty(self.value, label="CorrelationKey.value")
        if self.method not in _CORRELATION_METHODS:
            raise DomainValidationError(
                f"CorrelationKey.method {self.method!r} must be one of "
                f"{sorted(_CORRELATION_METHODS)}."
            )
        if self.confidence is not None and not (0.0 <= self.confidence <= 1.0):
            raise DomainValidationError(
                f"CorrelationKey.confidence {self.confidence!r} must be between "
                "0.0 and 1.0 inclusive."
            )
        if self.method == "exact" and self.confidence not in (None, 1.0):
            raise DomainValidationError(
                "CorrelationKey.method 'exact' must not carry a confidence "
                "below 1.0; use an inferred method instead."
            )
