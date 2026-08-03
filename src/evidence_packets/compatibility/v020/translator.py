from __future__ import annotations

from ...adapters.dbt import DbtSourceAdapter
from ...assembly import Assembler, AssemblyContext
from ...domain import EvidencePacketV030

_ASSEMBLER = Assembler()
_DBT_ADAPTER = DbtSourceAdapter()


def translate_legacy_context(context: AssemblyContext) -> EvidencePacketV030:
    """Assemble a version 0.3.0 Evidence Packet from a version 0.2.0 (or
    0.1.0) collection context using the dbt adapter.

    This is a thin, explicit compatibility entry point over the general
    :class:`~evidence_packets.assembly.Assembler`, kept separate so callers
    that specifically want "translate today's only source/format" do not
    need to know about the general multi-adapter assembly API.
    """
    return _ASSEMBLER.assemble(context=context, adapters=[_DBT_ADAPTER])
