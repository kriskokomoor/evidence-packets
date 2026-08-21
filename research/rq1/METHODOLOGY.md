# RQ1 methodology v0.3.0 — proposed, not frozen

V0.2 held artifacts constant upstream but did not guarantee downstream factual
equivalence. V0.3 requires every conventional-visible datum to map exactly once to packet
and every packet fact to trace to source. Both coverage directions must equal 1.0 with no
duplicate mappings. RQ1 tests representation, not evidence selection.

## Treatment boundary

| Property | Conventional | Packet |
|---|---|---|
| Captured source datums | All | All, losslessly normalized |
| Native source structure | Preserved | Not necessarily preserved |
| Native identifiers/timestamps | In native locations | Preserved semantically |
| Explicit synthesized correlation | No | Yes, only from equal native IDs |
| Single-execution organization | Ordinary source aggregation | Explicit |
| Capture notices/vocabulary | Same | Same |
| Diagnostic hashes/integrity | None | None |
| Ground truth/bookkeeping IDs | Never | Never |
| Evidence selection | No | No—outside RQ1 |

Structured JSON/YAML uses exhaustive leaf decomposition. Tabular, text, and binary media
must satisfy the broader lossless rules in `DESIGN_NOTE.md` before entering a frozen
corpus. A future evidence-ablation/minimality study may ask how much evidence can be
removed without reducing performance; that is explicitly not RQ1.

## Outcomes and analysis

Primary outcome is paired diagnostic correctness per genuine execution. Free diagnosis
text is mapped by a frozen synonym ontology; zero or multiple mappings are ambiguous and
incorrect, with blinded human adjudication reserved for a separately frozen ambiguity
procedure. The subject never sees labels. Abstentions are incorrect for primary
correctness but separately credited when evidence is rubric-defined insufficient.
Partially correct diagnoses are incorrect unless their frozen hierarchy node meets the
scenario-specific required specificity. Invalid pairs contribute neither treatment.

Report repetition-level paired difference and scenario-level direction. An absolute
packet-minus-conventional correctness difference of at least 0.10 is material only when
unsupported assertions do not worsen by more than 0.10 per response and justified
abstention does not worsen by more than 0.10. The symmetric negative threshold identifies
conventional better. Below thresholds is no material difference; opposing material
scenario effects with no aggregate direction is mixed; excessive invalidity, ambiguity,
or uncertainty is inconclusive. Ties are paired zeroes. This exploratory study makes no
high-powered significance claim.

Secondary outcomes are alternative discrimination, Brier calibration, justified
abstention, cited-reference support, unsupported assertion count, elapsed time, input
bytes, and provider token usage. They cannot replace correctness post hoc.

Repetitions must be real executions with unique start times, operational run IDs, and
capture hashes; fixture replay invalidates independence. Dry runs carry
`excluded_from_study: true` and are never eligible for analysis.

Lossless equivalence constrains information content but does not by itself prevent
pathological serialization amplification. Representation sizes are therefore measured,
disclosed, and inspected for obvious avoidable duplication before freeze; no arbitrary
ratio threshold is imposed. Artifact-invariant provenance (`artifact_ref`, source, media
type, capture time, and native name) is emitted once at artifact scope. Deterministically
ordered facts retain their JSON Pointer and semantic value within that scope, preserving
exact traceability without per-leaf metadata repetition.
