"""Experimental isolation apparatus for RQ1 representation-utility studies.

This package deliberately has no dependency on :mod:`evidence_packets.benchmark`.
Specification-conformance results from that package are not diagnostic outcomes.
"""

from .canonical import CanonicalEvidenceSet, FactualRecord, SourceArtifact
from .collector import CollectionRequest, ScenarioBlindCollector
from .controller import ExperimentController, TrialPlan
from .diagnosis import DiagnosticInput, DiagnosticOutput, DiagnosticProcess
from .equivalence import EquivalenceResult, verify_equivalence
from .presentations import EvidencePacketPresentation, RawPresentation

__all__ = [
    "CanonicalEvidenceSet",
    "CollectionRequest",
    "DiagnosticInput",
    "DiagnosticOutput",
    "DiagnosticProcess",
    "EquivalenceResult",
    "EvidencePacketPresentation",
    "ExperimentController",
    "FactualRecord",
    "RawPresentation",
    "ScenarioBlindCollector",
    "SourceArtifact",
    "TrialPlan",
    "verify_equivalence",
]
