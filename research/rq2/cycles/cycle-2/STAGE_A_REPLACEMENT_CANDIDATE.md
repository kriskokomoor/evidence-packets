# RQ2 replacement Stage-A candidate — cycle 2

Status: **CANDIDATE FOR APPARATUS-ONLY REVIEW — NOT FROZEN**

**NO PROVIDER CANARY, QUALIFICATION, RECONSTRUCTION-ARM, PILOT, OR PRIMARY INFERENCE IS
AUTHORIZED BY THIS CANDIDATE.**

## Predecessor and reason

The predecessor is closed Stage-A cycle 1: scientific-content commit
`2a0018e7714d84563d0ab50cfdbdae7a05af7705`, freeze-attestation commit
`00ee528d69f58ade46b17cb8fdb6fd7d71dcd232`, and failed qualification commit
`8fc13dd3f83c58a9b7652c390244599b84026d9d`. Its immutable closure record is
`research/rq2/cycles/cycle-1/CYCLE_CLOSURE_RECORD.json`.

Cycle 1 closed because a successful provider response was converted to a dataclass whose
tuples were validated directly against JSON array types before the response was persisted.
The response was lost. It must not be recovered, repeated, or reused.

## Scientific contract

Every scientific semantic from cycle 1 is adopted unchanged by exact predecessor hashes:
research question; scope; event manifest and `DBT-NEXT-DISJOINT-v1`; all 25 event and pair
memberships; T0/Tn treatment; renderer, prompt, schema, grader, and resolver semantics;
correctness and all outcome definitions; exploratory classification; materiality;
guardrails; exact-test role; 10/25 plus 4/10 competence gate; sole candidate
`gemini-3.1-flash-lite`; no fallback; one-time qualification; SQL boundary; and timing
limitations.

The authoritative scientific predecessor is
`research/rq2/freeze/STAGE_A_FREEZE_RECORD.json` with SHA-256
`25a8583d09ecd0f06a7650f332a533fc2542d31f225414a1d2077ee24d71df3e`.
The event-manifest file and canonical hashes remain respectively
`3460543527ecb2e47afe2cf8ad3e9f62e932ca499467e17243fc193498fdc0fc`
and `sha256:64e225733987227bcb379150c37edca6c05c43be5ae2e94e842fb0adb67a8f9d`.
The finalizer remains byte-identical at
`e8bbfc010c88e199724565c599525be771679df53461af857e5636e7c9d4c8b8`.

## Apparatus-only corrections

- Normalize `dataclasses.asdict(DiagnosticOutput)` through the JSON data model before
  applying the unchanged schema.
- Persist complete provider evidence before schema, resolver, grader, and completion
  processing.
- Permit deterministic local-only recovery from an immutable persisted response, never a
  replacement provider request.
- Treat an unpersisted provider success as consumed, incomplete/invalid, and cycle-closing.
- Persist an immutable attempt identity and append-only state transitions, including a
  durable `SUBMISSION_ATTEMPTED` marker immediately before provider invocation.
- Classify only positive evidence that inference did not occur as retryable. A timeout,
  connection loss, process death, or any other unknown after the submission marker is an
  ambiguous consumed event and may never be retried.
- Require the predeclared real-provider synthetic canary before the one-time T0 gate.

Implementations and tests are `src/evidence_packets/rq2/qualification_apparatus.py` and
`tests/unit/test_rq2_qualification_apparatus.py`. The recovery rule and canary contract are
adjacent to this candidate.

## Required order after review

1. independently review the zero-semantic-drift classification, apparatus, recovery rule,
   canary contract, and regression tests;
2. if accepted, create a new Stage-A freeze with new apparatus-owned hashes and the same
   scientific hashes;
3. execute exactly the frozen synthetic canary once;
4. only after canary PASS, separately authorize the one-time 25-event T0 competence gate.

This task stops before step 1 is adjudicated and before any new Stage-A freeze.
