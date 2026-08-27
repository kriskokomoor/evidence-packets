# RQ2 read-only result-finalizer specification

Status: **DRAFT CONTRACT — IMPLEMENTED AND SYNTHETICALLY TESTED — NOT FROZEN**
Date: 2026-08-27

The candidate implementation is `src/evidence_packets/rq2/finalize_primary.py`. It must be
independently reviewed and frozen before any RQ2 primary request. It makes no provider call
and treats primary observations and fixture-validation records as immutable.

Current implementation SHA-256:
`e8bbfc010c88e199724565c599525be771679df53461af857e5636e7c9d4c8b8`
(Stage-A candidate; not frozen).

## Inputs

- frozen RQ2 study plan and randomized arm order;
- frozen fixture specifications and validation records;
- immutable primary execution record;
- exactly two completion records per authorized matched pair;
- persisted structured diagnostic outputs, resolver results, grader results, provider
  usage, latency, attempt history, and context/response IDs;
- frozen grader, ontology, renderer/schema, thresholds, and integrity attestation;
- execution-time pricing metadata sourced from the official active price schedule, with
  source/effective date, for operational cost reporting only.
- a self-hashed Stage-B `INSTRUMENT_CONTRACT.json`, copied exactly into the primary run,
  containing provider/requested and returned model/API identities, generation/isolation/
  timeout/pacing/retry configuration, and hashes of both prompts, schema, renderer,
  grader, and diagnostic adapter configuration.

Qualification, pilot, RC1, local-model, aborted-run, and any prior RQ2 attempt directories
are categorically outside the input root.

## Validation gates

Before computing an outcome, fail loudly if any of these conditions holds:

1. execution ID/path or study-plan hash mismatch;
2. duplicate/missing pair-arm observation, provider response ID, context ID, or request
   identity;
3. incomplete pair, terminal provider failure, retry-policy violation, malformed schema,
   or absent persisted grade/resolver output;
4. missing/non-exact instrument contract, or unexpected provider, requested model,
   returned model version, API surface, prompt, renderer, grader, diagnostic adapter,
   schema, or generation/isolation/retry configuration. Pricing identity/rates are
   operational metadata: they must be recorded and reported, but a price change cannot
   invalidate the scientific instrument or alter the primary verdict;
5. any failed frozen manipulation check: unequal T0 arms, changed durable arm, unexpected
   reconstruction change, incoherent Tn bundle, nondeterministic replay, unrelated artifact
   mutation, provenance loss, representation asymmetry, or metadata/ground-truth leakage;
6. SQL event duplicated or pooled as multiple independent drift events;
7. observation-tree mutation during finalization or failed post-analysis integrity.

No invalid pair may be dropped after diagnosis. A pre-inference invalid fixture blocks the
run. A terminal inference failure produces
`RQ2_PRIMARY_INCONCLUSIVE_EXECUTION_FAILURE` without a treatment estimate; bounded retries
do not create replacement observations. Missing data in an execution marked complete is
invalid rather than inconclusive.

## Mechanical outputs

Machine output: `results/RQ2_PRIMARY_RESULT.json`. Human output:
`results/RQ2_PRIMARY_RESULT.md`. Both carry schema/finalizer version, timestamp, Git state,
study/freeze hashes, instrument/provider version, exact execution path, and observation
tree hashes before/after.

Required sections:

1. **Completeness:** planned/accounted/completed requests, valid pairs, failures, retries,
   duplicate checks, scenario/mechanism counts, isolation/statelessness.
2. **Manipulation:** per-pair T0/durable/reconstruction hashes, changed/unchanged artifacts,
   deterministic replay and common-renderer/schema results.
3. **Frozen primary result (dbt stratum):** correctness by arm, capture-minus-reconstruction
   paired differences, discordant/tied counts, absolute difference, guardrails, exact
   paired test, and frozen verdict.
4. **Bounded SQL case study:** one pair reported separately, never pooled as replicated
   source-drift evidence.
5. **Secondary outcomes:** evidence completeness, justified abstention, and unsupported
   assertions by arm and paired differences.
6. **Operational:** input/output tokens, latency, retries, provider failures, pricing and
   cost by arm and total.
7. **Exploratory:** only explicitly labeled `EXPLORATORY — NOT A FROZEN PRIMARY RESULT`.
8. **Limitations and scope:** one reference stack, simulated reconstruction, instrument
   competence, the single SQL event, and T0-to-Tn gap distribution (minimum, median,
   maximum, count under 180 seconds, batch count, and cross-batch count).

JSON stores full numeric precision. Markdown renders rates, paired effects, secondary
metrics, token/latency summaries to three decimals; exact p-values to six decimals; and
USD costs to four decimals. Counts and exact-test numerators/denominators are integers.

The JSON must contain the exact numerator/denominator and pair-level difference vector so
every aggregate is independently recomputable. The Markdown must state whether execution
was valid, the observed direction/magnitude, whether the materiality criterion passed,
and the scope limitation.

The verdict-gating Stage-B scientific instrument identity consists of provider, requested
model, returned/model version where required, API surface, prompts, schema, renderer,
grader, diagnostic adapter, and generation/isolation/retry configuration. The sourced
price schedule and rates are explicitly outside that identity. They remain mandatory
operational output and may change reported cost only.

## Determinism and immutability

- Persisted frozen grader results are authoritative; no regrading unless the frozen
  contract explicitly requires and hashes a deterministic replay check.
- Sort only by frozen plan ordinal and arm order.
- No current timestamps inside metric inputs; finalization timestamp is provenance only.
- Generate into a new empty `results/` directory and refuse overwrite.
- Hash the observation tree before and after; unequal hashes are fatal.
- Unit tests must cover duplicates, missing arms, invalid manipulation, SQL
  pseudoreplication, excluded-directory contamination, metric direction, thresholds,
  guardrails, exact-test inputs, deterministic output, and observation immutability.

## Verdict vocabulary

The eventual frozen finalizer may emit only:

- `RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE`
- `RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE`
- `RQ2_PRIMARY_COMPLETE_FAVORS_RECONSTRUCTION`
- `RQ2_PRIMARY_INCONCLUSIVE_EXECUTION_FAILURE`
- `BLOCKED_BY_RQ2_STUDY_DRIFT`
- `BLOCKED_BY_RQ2_PRIMARY_DATA_INVALID`
