from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ...assembly.context import AssemblyContext
from ...domain import CorrelationKey, EvidenceItem, ExpectedEvidence, SubjectEvent
from . import mapping

ADAPTER_VERSION = "0.3.0"


@dataclass(frozen=True)
class DbtSourceAdapter:
    """The first source-specific adapter: translates the existing dbt
    collection substrate (``evidence_source`` / ``collection_run`` /
    ``evidence_artifact`` plus the current version 0.2.0 packet projection,
    when one exists) into the source-neutral packet model.

    Every dbt-specific concept required by the version 0.2.0 packet format —
    invocation IDs, node unique IDs, adapter responses, dbt exit codes,
    manifest/run-results/catalog/sources — is confined to
    :mod:`evidence_packets.adapters.dbt.mapping`. Nothing here or in the
    source-neutral packet core depends on dbt.
    """

    source_type: str = mapping.SOURCE_TYPE
    adapter_version: str = ADAPTER_VERSION

    def supports(self, context: AssemblyContext) -> bool:
        return context.source.source_type == self.source_type

    def build_subject(self, context: AssemblyContext) -> SubjectEvent:
        return mapping.build_subject(context)

    def build_evidence(self, context: AssemblyContext) -> Sequence[EvidenceItem]:
        return mapping.build_evidence(context)

    def build_expected_evidence(
        self, context: AssemblyContext
    ) -> Sequence[ExpectedEvidence]:
        return mapping.build_expected_evidence(context)

    def build_correlation_keys(
        self, context: AssemblyContext
    ) -> Sequence[CorrelationKey]:
        return mapping.build_correlation_keys(context)
