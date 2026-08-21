# Response to independent critique of RQ1 v0.1

The complete critique supplied with the v0.2 increment remains the authoritative external
record. This matrix does not replace or soften it.

| Finding | Severity | Resolution | Reference | Validation | Remaining risk |
|---|---|---|---|---|---|
| Canonical/raw confound | P0-1 | Replaced packet-like observation rows with source artifacts plus private inventory; conventional retains native shapes. | `canonical.py`, `presentations.py` | native/bookkeeping tests and derivation report | Rendering ergonomics remain treatment-adjacent. |
| Dual-condition exposure | P0-2 | One-shot diagnostic runners; paired context IDs must differ. | `diagnosis.py` | deliberate reuse test fails | Provider-side caching/retention requires review. |
| Open-set exact equality | P0-3 | Frozen ontology adjudicates free text; ambiguous mapping fails; expanded grader metrics. | `grading.py`, `METHODOLOGY.md` | open-set/alternatives/grader tests | Human ambiguity procedure still must be frozen. |
| Missing scenarios/scanner | P0-4 | Thirteen neutral descriptors, naming linter, leakage scanner, two dry-run generators. | `scenarios.py`, `leakage.py`, `dry_run.py` | naming/leakage tests and dry-run reports | Full external-stack fault drivers need reviewer inspection. |
| Priming field names | P1-1 | Both views use `materials` and `capture_notices`; condition absent from input. | `presentations.py`, `diagnosis.py` | field-neutrality tests | Structural form necessarily reveals treatment indirectly. |
| Integrity asymmetry | P1-2 | Integrity held out of scope; hash remains private bookkeeping only. | `canonical.py`, `DESIGN_NOTE.md` | absence test | Integrity utility is not tested by this protocol. |
| In-process truth boundary | P1-3 | Diagnostic runner has no controller dependency and is intended for fresh provider request/process. | `diagnosis.py`, `INFORMATION_BARRIERS.md` | dependency test | Python process isolation is not OS sandboxing. |
| Pseudo-repetition | P1-4 | Independence record/check rejects repeated timing, run IDs, capture hashes, or replay. | `scenarios.py` | repetition test | Genuine execution must be operationally audited. |
| Metric guardrails absent | P1-5 | Grader now emits all declared categories and methodology fixes symmetric thresholds. | `grading.py`, `METHODOLOGY.md` | metric tests | Claim support is reference-based and needs reviewer calibration. |
| Free-text leakage unchecked | P2-1 | Exact private-token scanner covers all exposed artifacts while allowing natural errors. | `leakage.py` | natural-error test | Unknown aliases remain possible. |
| Crude opaque-ID blocklist | P2-2 | Run IDs require exactly 128-bit hexadecimal; fixture linter covers operational paths. | `canonical.py`, `leakage.py` | ID/naming tests | Neutral values inside third-party systems need review. |
| Procedural freeze gate | P2-3 | Gate rejects missing and placeholder components. | `freeze.py` | refusal test | Correct-but-bad frozen values still require human review. |
| Missing efficiency instrumentation | P2-4 | Records elapsed time, bytes, and provider token usage. | `diagnosis.py`, `grading.py` | instrumentation test | Provider token accounting may differ. |
| Collector ablation deferred | P3 | Still excluded: acquisition is held constant in RQ1. | `DESIGN_NOTE.md` | scope review | None for representation estimand. |
| RQ2/RQ3 options | P3 | Contemporaneous and nominal capture preserved; no historical modeling added. | `README.md` | scope review | Future only. |
