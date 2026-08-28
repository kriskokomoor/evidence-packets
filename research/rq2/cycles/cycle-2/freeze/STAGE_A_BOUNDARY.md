# RQ2 cycle-2 replacement Stage-A boundary

Status: **STAGE-A FROZEN — EXTERNAL INFERENCE NOT AUTHORIZED**

This replacement freeze adopts the cycle-1 scientific contract without semantic change and
adds only the independently reviewed cycle-2 execution apparatus. Cycle 1 remains closed
historical evidence. Its scientific-content, attestation, and failed-qualification commits
are respectively `2a0018e7714d84563d0ab50cfdbdae7a05af7705`,
`00ee528d69f58ade46b17cb8fdb6fd7d71dcd232`, and
`8fc13dd3f83c58a9b7652c390244599b84026d9d`.

## Frozen sequence

1. This replacement Stage-A freeze.
2. Separately authorized execution of exactly the frozen synthetic provider canary.
3. Only if the canary passes, separately authorized execution of the one-time 25-event T0
   competence qualification.

This freeze does **not** authorize provider-canary execution, T0 competence qualification,
reconstruction-arm inference, primary-study inference, or fallback-model use.

## Frozen apparatus rules

Provider diagnostic output is deterministically converted to the JSON data model before
the unchanged schema is applied. The required order is intent, durable
`SUBMISSION_ATTEMPTED` state, provider invocation, complete provider-response persistence,
normalized-output persistence, schema validation, resolver, grader, and completion.

A complete persisted response is immutable and hash-verified. Later local processing may
be replayed deterministically from that response, without another provider request, while
preserving every failed processing record. A received but unpersisted response consumes the
event and makes the run incomplete-invalid.

Once submission may have occurred, the event is consumed unless affirmative evidence proves
inference definitely did not occur. Only `DEFINITELY_NOT_EXECUTED` is retry-eligible within
the frozen bound. Timeout/read-timeout, post-submission connection loss, unknown network
termination, an in-flight restart state, response receipt, response-persistence failure,
and every ambiguous provider outcome are non-retryable. An ambiguous T0 event invalidates
the qualification. An ambiguous canary invalidates the canary and closes this Stage-A cycle.

## Frozen scientific identities

The research question, 25-event corpus and membership, `DBT-NEXT-DISJOINT-v1` selection,
T0/Tn treatment, renderer, prompts, response-schema semantics, resolver, grader, correctness
and outcome definitions, exploratory role, ±0.10 materiality threshold, guardrails,
descriptive exact-test role, 10/25 plus 4/10 competence thresholds, all-event completeness,
sole `gemini-3.1-flash-lite` candidate, no-fallback/one-time rules, SQL exclusion, timing
limitations, and finalizer scientific logic are inherited unchanged. Scientific-semantic
diff: **0**.

## Frozen canary boundary

The canary uses Google Gemini `gemini-3.1-flash-lite`, the qualification API/configuration
class, the unchanged response-schema shape, and synthetic non-study input only. It exercises
transport, state persistence, response persistence/reload, normalization, validation,
resolver/grader plumbing, metadata, usage, latency, and hash verification. It contains no
T0/Tn presentation, event identity, or ground truth. Diagnostic correctness is irrelevant
and its output cannot tune any scientific or selection semantic. It may retry only after a
mechanical `DEFINITELY_NOT_EXECUTED` classification.

## Nonblocking limitations

- No filesystem `fsync`; sudden-power-loss durability is not claimed.
- Stale-temporary and decode-stage audit coverage remains incomplete.
- Non-finite JSON-number rejection is not hardened.

These are frozen disclosures, not authorization to change the reviewed apparatus in this
cycle.
