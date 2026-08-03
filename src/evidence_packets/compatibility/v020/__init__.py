"""Version 0.2.0 (and 0.1.0) compatibility: reading the legacy corpus into
:class:`~evidence_packets.assembly.AssemblyContext`, translating it to
version 0.3.0, and verifying no meaningful legacy semantic silently
disappears in the process."""

from .reader import (
    LegacyPacketLookupError,
    build_context,
    is_legacy_packet_version,
    load_snapshot_from_database,
    load_snapshot_from_fixtures,
)
from .semantic_coverage import (
    SEMANTIC_COVERAGE_MATRIX,
    SemanticCategory,
    assert_no_silent_semantic_loss,
    evaluate_semantic_coverage,
)
from .translator import translate_legacy_context

__all__ = [
    "SEMANTIC_COVERAGE_MATRIX",
    "LegacyPacketLookupError",
    "SemanticCategory",
    "assert_no_silent_semantic_loss",
    "build_context",
    "evaluate_semantic_coverage",
    "is_legacy_packet_version",
    "load_snapshot_from_database",
    "load_snapshot_from_fixtures",
    "translate_legacy_context",
]
