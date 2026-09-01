# Second independent review of the RQ2 cycle-2 corrected Finalization Input Contract

Date: 2026-09-01

Verdict: **PASS — FINALIZATION CONTRACT AUTHORIZED**

This authorizes the corrected finalization input contract for **independent implementation
review only**. It does **not** authorize running the finalizer, materializing the
compatibility view outside disposable test fixtures, or calculating the RQ2 primary result.

Reviewer stance: independent, read-only, adversarial verification of the contract layer
only. I did not invoke a provider, run the finalizer, materialize a compatibility view,
compute a primary result, or inspect any grader outcome, correctness value, discordant
direction, or verdict. I did not treat the existing `finalization_compat.py` /
`finalize_primary.py` implementation, its tests, or its own freeze attestation as evidence
that the contract is correct — that implementation was built before this review and is
scoped for a separate, later independent implementation review, per the requesting task.

## 1. Scope and method

Read in full: `INDEPENDENT_FINALIZATION_CONTRACT_REVIEW.md` (the first review),
`FINALIZATION_CONTRACT_DECISIONS.md`, `FINALIZATION_CONTRACT_ATTESTATION.json`,
`FINALIZATION_INPUT_CONTRACT.md`, `FINALIZATION_INPUT_CONTRACT.json`,
`FINALIZATION_FIELD_PROVENANCE.json` (all 30 rows), `RESULT_FINALIZER_SPEC.md`, and
`git log`/`git show` for every commit these documents cite
(`bc13f64`, `dc6980e`, `5d34d6c`, `f9b133f`).

Independently reproduced, live in this session, rather than taken on trust:

- `contract_payload_sha256` (`sha256:f9837a6b...`), recomputed from the four current
  canonical contract files using the attestation's own stated algorithm (sorted bare
  filename + NUL + exact bytes + NUL) — matches exactly.
- All four individual `artifact_sha256` values in `FINALIZATION_CONTRACT_ATTESTATION.json`
  — recomputed directly from the current files — match exactly.
- The two-commit Git lineage: confirmed via `git log --oneline -- <file>` for both
  `FINALIZATION_INPUT_CONTRACT.json` and `FINALIZATION_FIELD_PROVENANCE.json` that content
  entered in `bc13f64` and was corrected in `5d34d6c` — matches the corrected contract's own
  claim exactly.
- `primary_execution_blob_sha256` (`7781408d...`) for
  `src/evidence_packets/rq2/primary_execution.py` — recomputed from the current file (only
  ever touched by commit `f9b133f`, confirmed via `git log`) — matches exactly.
- `grader_identity` literal `evidence_packets.rq1.grading.GroundTruthGrader` — confirmed
  present verbatim in `primary_execution.py:392`.
- `grader_version` literal `rq1-grader-v0.2.0` — confirmed as `GroundTruthGrader.VERSION`
  in `src/evidence_packets/rq1/grading.py:72`.
- Grader source hash `0be2a41f...` — recomputed from `grading.py` — matches, and confirmed
  present in both `STAGE_A_COMPONENT_HASHES.json` and `STAGE_B_COMPONENT_HASHES.json`
  (a genuinely frozen, inventoried component, not merely asserted).
- `SUBJECT_VERSION` literal `gemini-generate-content-gemini-3.1-flash-lite-rq2-primary-v1`
  — confirmed present verbatim in `primary_execution.py:61,393`.
- The closed ground-truth answer-label token vocabulary (11 items) — recomputed the full
  set of distinct string values in `research/rq1/study/_private/ground-truth.json`
  (excluding its `schema_version` metadata tag) — matches the contract's 11-item vocabulary
  exactly, confirming it is genuinely closed/exhaustive against its cited source, not just
  plausible-looking.
- `_payload()` in `primary_execution.py:210-231` — confirmed it emits only
  `systemInstruction`/`contents`/`generationConfig` (no fixture/treatment fields), so the
  leakage-vocabulary scan target the contract specifies is the actual, minimal outbound
  surface, not a mischaracterized one.
- `canonical_json` (`src/evidence_packets/util.py:42`) — confirmed it exists and is
  deterministic (`sort_keys=True`, fixed separators, `allow_nan=False`).
- `evidence_completeness` — confirmed the production `Grade` dataclass
  (`src/evidence_packets/rq1/grading.py:57-63`) has `evidence_support`, never
  `evidence_completeness`; confirmed the **pre-correction** `finalize_primary.py`
  (as it stood at `dc6980e`) actually read `item["evidence_completeness"]` from grade
  records and reported it — so the original defect was real and load-bearing, not
  theoretical, and its removal is a genuine correction rather than a cosmetic one.
- Confirmed no `results/` file or directory exists anywhere under the immutable primary run
  root, corroborating the contract's and attestation's outcome-blindness claims
  independently of those documents' own self-attestation.
- Grepped all six contract-layer files for any correctness figure, discordant-direction
  claim, p-value, or verdict string: none found outside abstract references to the
  concepts (e.g., "primary difference remains mean paired durable correct − reconstruction
  correct" as a frozen-semantics description, never a computed value).

I did not open any `observation.json`/`completion.json` under the primary run, run
`pytest`, or execute any RQ2 source module, to keep this review strictly at the contract
layer and avoid any incidental exposure to grader outcomes.

## 2. Correction to the requesting task's premise: six P1 findings, not five

The first review's own §11 summary table (`INDEPENDENT_FINALIZATION_CONTRACT_REVIEW.md`)
lists **six** P1-severity findings, not five. Five carry an explicit `P1-XXX` heading under
§3 ("Field-provenance review"): `P1-ADAPTER-SOURCE`, `P1-GRADER-IDENTITY`,
`P1-PRICING-SHAPE`, `P1-VIEW-HASH`, `P1-LEAKAGE-PROOF`. A sixth — the Git-lineage defect
named `P1-PROVENANCE` in §1 — is filed under a different section but is listed at the same
P1 severity in the same §11 table. I reviewed and closed all six against the document's own
authoritative table, not the task's five-item framing, since narrowing scope to match an
external miscount would leave a real P1 unchecked.

## 3. Finding-by-finding closure table

| # | Finding | Original defect (summarized) | Status | Basis |
|---|---|---|---|---|
| 1 | **P1-PROVENANCE** | Attestation described `dc6980e` as sole contract-content commit; content actually entered in `bc13f64` | **CLOSED** | `FINALIZATION_INPUT_CONTRACT.md` "Contract Git provenance" and `FINALIZATION_CONTRACT_ATTESTATION.json.contract_history` now state the two-commit lineage explicitly; independently reproduced via `git log` on both content files. |
| 2 | **P1-ADAPTER-SOURCE** | Contract falsely claimed `primary_execution.py` was frozen in Stage-B component inventory | **CLOSED** | "Diagnostic-adapter configuration identity" section now states plainly it is *not* Stage-B-frozen, cites operational-prep commit `f9b133f` and exact blob SHA-256; both independently reproduced from the current file and `git log`. |
| 3 | **P1-GRADER-IDENTITY** | Contract said grader identity was "class/version," ambiguous target for exact-equality checks | **CLOSED** | "Grader identities" section now defines three distinct, separately sourced fields (`grader_identity`, `grader_version`, `hashes.grader`) with "none substitutes for another." All three literals independently reproduced from source. |
| 4 | **P1-PRICING-SHAPE** | "Number or unavailable" had no defined JSON shape | **CLOSED** | "Pricing and cost" section defines exactly two machine states (`UNAVAILABLE`: null/null/null triple; `ESTIMATED`: numeric + non-null source ID), mirrored in `FINALIZATION_INPUT_CONTRACT.json.decisions.pricing`. Meets the review's "choose one machine representation" bar (the specific null-vs-omit choice deviates from the doc's non-binding "Recommended" suggestion but satisfies its actual requirement). |
| 5 | **P1-VIEW-HASH** | Self-referential view hash; undefined symlink/temp/hidden-file handling | **CLOSED** | "Immutability and hashes" section excludes `VIEW_PROVENANCE.json`/attestations/`results/` from the payload domain (no self-reference), uses a blank-self-field algorithm for `INSTRUMENT_CONTRACT.json.contract_sha256`, and explicitly rejects symlinks/sockets/devices/FIFOs/unexpected files/temp names/OS artifacts/all dotfiles — matches every item the first review required. |
| 6 | **P1-LEAKAGE-PROOF** | Undefined ground-truth/fixture-metadata comparison domain, vocabulary, and normalization | **CLOSED** | "Closed isolation vocabularies and comparison algorithm" section defines the exact scan target (`_payload()` output, hash-verified against the attempt intent), NFC+casefold normalization, an exact token regex, and closed vocabularies. Independently confirmed the 11-item ground-truth token vocabulary is exhaustive against the actual `ground-truth.json` registry, and that `_payload()`'s real shape matches what the vocabulary is designed to scan. |
| — | **P2-CONTRACT-COVERAGE** (non-blocking) | Grouped provenance rows, poor for schema/code generation | **CLOSED** | `FINALIZATION_FIELD_PROVENANCE.json` now has 30 granular rows (e.g., `grader_identity`, `grader_version`, `hashes.diagnostic_adapter_config`, and each manipulation check split individually), versus the coarser grouping the first review reviewed. |

No P1 or P2 finding from the first review remains open or partially closed.

## 4. Field-mapping sufficiency (per the four required criteria)

For every field I sampled across the 30-row provenance table — including all six corrected
items above plus the previously-approved manipulation checks, immutable-tree hashes, and
identity fields — each mapping:

- **has an authoritative frozen source**: either a Stage-A/Stage-B frozen artifact/hash, the
  immutable primary `requests/` tree, or (for the one item that is neither) an explicitly
  named post-freeze operational-prep commit/blob whose governance is stated openly rather
  than misrepresented (this is exactly what P1-ADAPTER-SOURCE's correction fixed).
- **does not synthesize missing scientific information**: the one field that had no real
  source (`evidence_completeness`) is marked `REMOVED`, not backfilled, defaulted, or
  renamed from `evidence_support`. Unavailable pricing is `null`/`UNAVAILABLE`, never a
  synthesized zero or estimate without a cited schedule.
- **was specifiable without looking at primary outcome direction**: every one of the six
  corrections is a structural/identity/schema fix (a wrong provenance claim, an ambiguous
  string target, an unspecified JSON shape, a self-referential hash domain, an
  under-specified string-matching rule) — none requires knowing which arm performed better,
  any discordant pair, or any p-value to state. I found no correctness/discordance/guardrail/
  verdict term used as a source anywhere in the provenance table, confirming this is true of
  the corrected version and not merely re-asserted from the first review.
- **preserves the intended frozen finalizer semantics**: `FINALIZATION_CONTRACT_DECISIONS.md`
  and `FINALIZATION_INPUT_CONTRACT.md` both explicitly disclaim authority to change the
  estimand, arms, threshold, guardrail formulas, verdict branches, or event membership, and
  no corrected section attempts to. The "Permissible corrected-finalizer scope" list from the
  first review's §8 is fully consistent with the corrected contract's stated scope.

## 5. Special-attention items

**`evidence_completeness`**: independently confirmed as a genuine defect (not merely a
theoretical one — the pre-correction finalizer actually read and reported this
never-produced field) and confirmed its removal-without-replacement is complete and
unambiguous in both the prose contract and the field-provenance row (`type: "REMOVED"`).

**Manipulation-check mappings**: all nine checks now have named proof sources in the
"Manipulation proof rules" table; the two that were previously under-specified
(`ground_truth_isolated`, `fixture_metadata_isolated`) now have a fully closed scan domain,
normalization, and vocabulary, independently verified against the real payload builder and
the real ground-truth registry rather than merely re-stated.

**Diagnostic-adapter identity/hash**: the *identity* (source commit, blob hash, adapter
identity string) is now correctly and verifiably sourced. The *hash of the 8-key canonical
projection itself* is intentionally **not yet computed or attested** —
`FINALIZATION_INPUT_CONTRACT.json.decisions.diagnostic_adapter_config.currently_resolvable`
is `false` by design, with `attestation_required: true`. This is correct governance
behavior, not a defect: the contract does not claim this hash exists, and the first
review's own §10 sequencing places "independently re-review [the contract]" before
"attest... the exact adapter-config projection." I confirmed the four source objects the
projection would draw from (`provider_binding`, `generation_runtime`, `failure_policy`,
`audit.persist_complete_response_before_local_processing`) all exist unambiguously in
`STAGE_B_INSTRUMENT_CONTRACT.json`, so the deferred computation is well-posed, not
under-specified. **Computing and independently attesting this hash remains a required
action before an adapter may be built against it** — see §7.

**Observation immutability**: the three-level hash structure (authoritative `requests/`
tree; `compatibility_payload_hash`; legacy narrower observations hash) is unchanged from
the first review's approval in substance, with the self-reference defect closed as above.

**Pricing/cost**: fully closed to a single, unambiguous, non-gating machine representation
in both states (`UNAVAILABLE` and `ESTIMATED`), matching `RESULT_FINALIZER_SPEC.md`'s
non-gating framing for pricing identity (independently confirmed by reading the spec's
validation-gate 4 text, which explicitly excludes pricing from verdict-gating).

## 6. Contamination / post-hoc-risk assessment

I assess this correction round as **outcome-independent**, for the same reason the first
review reached that conclusion, now independently re-verified rather than re-asserted:

- No `results/` artifact exists anywhere under the immutable primary run (confirmed by
  direct filesystem search), so no corrector could have consulted a computed outcome even
  informally.
- None of the six corrections' *content* requires outcome knowledge to state: each is
  resolvable from Git history, frozen Stage-A/B artifacts, or the production grader's
  actual dataclass shape — sources I independently re-derived myself in §1 without ever
  touching a grader result.
- No correctness figure, discordant-pair count, guardrail pass/fail, exact-test statistic,
  or verdict string appears anywhere in the six contract-layer documents (confirmed by
  targeted grep across all of them).
- The corrected contract continues to explicitly disclaim scientific authority (`"contract_scope": "finalization input mapping only; no inference, regrading, or primary result calculation"`) and continues to gate the one field it cannot yet resolve (`diagnostic_adapter_config`) as unresolved rather than quietly filling it in.

I found no evidence, direct or circumstantial, that any correction was shaped by knowledge
of the primary result's direction or magnitude.

## 7. New findings from this review

**N1 (P3, non-blocking).** `canonical_json` (`src/evidence_packets/util.py`) is load-bearing
for every hash this contract defines (`compatibility_payload_hash`, the blank-self-field
`INSTRUMENT_CONTRACT.json.contract_sha256`, and the future `diagnostic_adapter_config`
hash), but `util.py` itself is not present in either `STAGE_A_COMPONENT_HASHES.json` or
`STAGE_B_COMPONENT_HASHES.json` — unlike every other component this contract or its
predecessors depend on. The risk is self-detecting rather than silent: because every
downstream hash is compared for exact equality and the apparatus fails closed on mismatch,
a future change to `canonical_json`'s serialization would surface as a hash-mismatch
failure, not a silently wrong result. Recommend adding `src/evidence_packets/util.py` to
the RQ2 component hash inventory before or during implementation review, for completeness
rather than as a safety gap.

No P0 or P1 finding was identified in the corrected contract. No finding from the first
review was found to be only partially addressed.

## 8. Verdict

**PASS — FINALIZATION CONTRACT AUTHORIZED.**

This authorizes the corrected finalization input contract **for independent implementation
review**, not for finalization or primary-result calculation. All six P1 findings and the
one P2 finding from the first independent review are independently confirmed closed, each
by direct reproduction of the underlying hash, commit, literal, or vocabulary claim rather
than by trusting the correction's own description. Every sampled field mapping has a real,
traceable, non-synthesized, outcome-independent source, and no correction required or shows
evidence of consulting the (nonexistent) primary result.

Required actions before finalization may proceed, none of which is a defect in this
contract and none of which this review performs:

1. Independently compute and attest the 8-key `diagnostic_adapter_config` canonical
   projection and its SHA-256 (currently unresolved by design).
2. Conduct the separate, required independent review of the actual adapter, manipulation
   verifier, and corrected finalizer implementation against this now-authorized contract —
   an implementation already exists in the repository but has not itself been independently
   reviewed, and per this task's scope its prior existence was not used as evidence here.
3. Optionally, add `src/evidence_packets/util.py` to the RQ2 component hash inventory (N1).
4. Pricing remains `UNAVAILABLE` and non-gating until a governed rate schedule is supplied;
   this does not block finalization authorization.

No code, contract, or apparatus file was modified in the course of this review. No provider
was invoked. No grader outcome, correctness value, or primary result was inspected or
calculated.
