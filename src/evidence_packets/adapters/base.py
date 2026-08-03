from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from ..assembly.context import AssemblyContext
from ..domain import CorrelationKey, EvidenceItem, ExpectedEvidence, SubjectEvent


@runtime_checkable
class EvidenceSourceAdapter(Protocol):
    """A source-specific translator from collection substrate into the
    source-neutral packet model.

    An adapter never decides packet identity, final schema version, final
    packet integrity, cross-adapter deduplication, or completeness
    aggregation — those are the assembler's responsibility so that behavior
    is consistent no matter how many adapters contribute to a packet.
    """

    source_type: str
    adapter_version: str

    def supports(self, context: AssemblyContext) -> bool:
        """Whether this adapter can interpret the given context."""
        ...

    def build_subject(self, context: AssemblyContext) -> SubjectEvent: ...

    def build_evidence(self, context: AssemblyContext) -> Sequence[EvidenceItem]: ...

    def build_expected_evidence(
        self, context: AssemblyContext
    ) -> Sequence[ExpectedEvidence]: ...

    def build_correlation_keys(
        self, context: AssemblyContext
    ) -> Sequence[CorrelationKey]: ...
