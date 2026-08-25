# Frozen study execution design

One matched pair is one independent real subject execution, one canonical bounded capture, and two presentations derived from that exact capture. Both trials share `pair_id`, `execution_id`, `canonical_capture_ref`, and the execution-time binding hash. The conventional and packet diagnostic requests each contain one fresh user message and unique context ID; neither output is visible to the other.

There are 12 prospectively defined scenarios and five independent executions per scenario: 60 pairs and 120 requests. Repetition is never replay of a capture. The subject operator must reset and verify the frozen baseline before each execution. Qualification fixtures and hosted `research/rq1/` outputs are prohibited.

Pair order is SHA-256 sorting under the pinned seed. Within-pair first treatment is selected by SHA-256 parity. The complete order is materialized in `trial-manifest.json`; resume reads it and never regenerates order.

Subject execution writes a binding under `study_state/bindings/<pair_id>.json` containing the canonical capture path/hash and both presentation paths/hashes. The runner rejects absent/stale bindings. Completion records are exclusive atomic links from fsynced temporary files and contain a SHA-256 over canonical record content. Completed or failed attempts are never silently repeated; incorrect diagnoses are scored once and never retried.

The study remains unexecuted and not frozen pending final independent attestation audit.
