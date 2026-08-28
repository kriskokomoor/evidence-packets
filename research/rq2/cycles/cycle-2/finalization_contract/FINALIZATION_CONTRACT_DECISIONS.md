# RQ2 cycle-2 finalization-contract decisions

Status: **READY FOR INDEPENDENT REVIEW; NO IMPLEMENTATION OR RESULT AUTHORIZED**

## Decisions

1. The completed `requests/` tree is the authoritative execution record. A compatibility
   view is derived evidence and must never be written inside or substituted for it.
2. `grader_result.evidence_completeness` is removed. It is absent from the production
   grader and appears only in synthetic finalizer fixtures. The frozen completeness
   construct is proven through manipulation verification. No value may be backfilled.
3. All nine manipulation booleans require recomputed proof objects. The Stage-B execution
   manifest's booleans are corroborating frozen assertions, not self-proving facts.
4. A diagnostic-adapter configuration hash may be created only from the exact canonical
   projection enumerated in the contract and only after independent attestation. It must
   not be inferred from successful execution or outcomes.
5. `provider_cost_usd` is an operational estimate, never provider billing. The cycle-2
   record presently lacks a complete cited applicable rate artifact. Cost must be marked
   unavailable until one is governed; it cannot block or change the scientific verdict.
6. Both the completed requests tree and compatibility view are immutable and separately
   hashed. The legacy observations-only hash remains an additional narrow check.
7. The cycle-2 SQL case-study input is absent. The adapter must not synthesize it.
8. `primary_execution.py` is operational-prep apparatus from commit
   `f9b133faf04e075d9d95f87ecac88deb70687d82`, not a Stage-B inventory component. Its
   blob SHA-256 is independently bound by the corrected adapter projection.
9. Grader class identity, `GroundTruthGrader.VERSION`, and grader source hash are three
   distinct required identities and must never substitute for one another.
10. The compatibility identity is `compatibility_payload_hash`; it excludes provenance,
    attestations/hashes, and results, and rejects links, special, hidden, temporary, and
    unexpected files.
11. Unavailable pricing is represented by `provider_cost_usd: null`, status
    `UNAVAILABLE`, and a null source ID. It is never represented by zero.
12. Ground-truth and fixture isolation use the closed vocabularies, normalization, token
    expression, full outbound-payload domain, and fail behavior in the input contract.

## Contract history

Initial content was introduced in mixed commit
`bc13f644d3dd404c021bcabc7e1b289528895263`; closure attestation and the final Markdown
formatting byte followed in `dc6980e1e3a48a5aba22cb5b63c997e90b7d5328`. The contract
therefore spans both commits. The updated attestation records an independent
`contract_payload_sha256` rather than treating either commit shorthand as the content
identity.

## Resolvability and blockers

No missing scientific observation requires new inference. Correctness, abstention, and
unsupported-assertion grader fields are persisted, but this contract deliberately did not
inspect or aggregate their values.

Before finalization can be authorized, independent review must approve:

- removal of synthetic per-observation completeness from the finalizer;
- the canonical diagnostic-adapter configuration projection and hash;
- the deterministic manipulation verifier and proof schema;
- the corrected non-gating behavior for unavailable pricing;
- the adapter/view schema and both-tree immutability enforcement.

These are apparatus corrections. They do not authorize changing the primary estimand,
grader results, thresholds, guardrails, event membership, treatment, or frozen verdict
logic.

## Remediation plan

1. Independently adjudicate this contract against Stage-A and Stage-B records.
2. Freeze/attest the accepted contract and exact adapter-config projection.
3. Implement and test a network-incapable, outcome-blind adapter and manipulation verifier
   on synthetic fixtures and disposable copies.
4. Correct and re-review the finalizer interface without changing primary/guardrail logic.
5. Hash-lock the corrected apparatus, materialize a new view, verify both immutable trees,
   and obtain separate finalization-only authorization.

No adapter or finalizer correction is implemented by this record.
