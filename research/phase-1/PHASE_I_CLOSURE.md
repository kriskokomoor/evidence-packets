# Evidence Packets Phase I Closure

## Status

**`PHASE_I_CLOSED`**

Closure date: 2026-09-01

Phase I consists of two constituent research questions:

- **RQ1 — Representation Utility** (`research/rq1/`)
- **RQ2 — Evidence Durability** (`research/rq2/`)

| Component | Status |
|---|---|
| RQ1 | **CLOSED** |
| RQ2 | **CLOSED** |
| Phase I synthesis | **FROZEN** |
| RQ3 | **DEFERRED / NOT STARTED** |

## Closure basis

Phase I is closed because: both constituent research questions completed governed primary
execution against frozen apparatus; both have frozen, hash-verified primary results; RQ2's
post-execution finalization-contract defects were resolved without modifying any primary
observation or scientific decision logic (estimand, threshold, guardrail formula, and
verdict logic were independently confirmed byte-unchanged) and were independently reviewed
— contract, then implementation — before finalization was authorized; the integrated
synthesis of both results completed its own adversarial self-review and a final human
intellectual review pass; and no further experiment is required to interpret the results
already obtained. This record does not re-derive or re-argue that basis; it only anchors it.

## RQ1 anchor

- Research question: representation utility — holding captured operational observations
  constant, does transforming them into a bounded, explicitly correlated, provenance-bearing
  representation improve diagnostic correctness over conventional aggregation?
- Primary execution ID: `rc1-primary-manual-20260826T161954Z`
- Primary execution path: `research/rq1/primary/provider-gemini-3.1-flash-lite/rc1-primary-manual-20260826T161954Z`
- Primary result artifacts:
  - `research/rq1/primary/provider-gemini-3.1-flash-lite/rc1-primary-manual-20260826T161954Z/results/PRIMARY_RESULT.json`
    (SHA-256 `0df06e6d7b3dc59499bfc606dafebc09ed02bcfd02333fb38f9ff1e541d83d17`)
  - `.../results/PRIMARY_RESULT.md`
- Closure record: `research/rq1/primary/RC1_CLOSURE_RECORD.json`
  (`formal_status: "RC1 PRIMARY — CLOSED"`)
- Closure commit: `70b6793` ("Close RC1 and record the research conclusion")
- Result: conventional 13/60 (0.217); packet 12/60 (0.200); packet-minus-conventional
  **−0.017**; 60 matched pairs (120 observations); material threshold ±0.10.
- Frozen verdict: **`RC1_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE`**
- Observation-tree integrity: before/after hash identical (`sha256:45e7d7b9...`), unchanged.
- Status: **CLOSED**

## RQ2 anchor

- Research question: evidence durability — does capturing diagnostic evidence at execution
  time preserve later diagnostic capability, relative to reconstructing it from the same
  operational sources after realistic degradation?
- Primary run ID: `rq2-primary-20260828T152030Z`
- Preservation commit: `a0a2f60dd86e6506290fd6fb5abe1745b5efa1c3` ("Freeze RQ2 primary result
  and closure chain")
- Primary result artifacts (compatibility view
  `research/rq2/primary/provider-gemini-3.1-flash-lite/rq2-primary-20260828T152030Z-finalization-input-v1/results/`):
  - `RQ2_PRIMARY_RESULT.json` — SHA-256 `c979cf0410b7c7c483d459afcc20a3210d83165d00fd1a794c80e0bfb4bdfb5b`
  - `RQ2_PRIMARY_RESULT.md` — SHA-256 `5a77c7c42e4a7f519b417b7eac3eaea9134294e9ef0bcc152436a109f63fde07`
  - Both independently re-verified against these values while preparing this closure record.
- Freeze record: `research/rq2/cycles/cycle-2/primary_result/PRIMARY_RESULT_FREEZE_RECORD.json`
  (`status: "RQ2_PRIMARY_RESULT_FROZEN"`)
- Governance chain preceding finalization:
  - Second independent finalization-contract review — `research/rq2/cycles/cycle-2/finalization_contract/SECOND_INDEPENDENT_FINALIZATION_CONTRACT_REVIEW.md` — **PASS — FINALIZATION CONTRACT AUTHORIZED**
  - Independent finalization-implementation review — `research/rq2/cycles/cycle-2/finalization_implementation/INDEPENDENT_FINALIZATION_IMPLEMENTATION_REVIEW.md` — **PASS — FINALIZATION IMPLEMENTATION AUTHORIZED**
- Result: durable correctness 8/25 (0.320); reconstruction correctness 5/25 (0.200);
  durable-minus-reconstruction **+0.120** against a +0.10 prespecified threshold; 25 matched
  pairs; 9 discordant pairs (6 durable-only, 3 reconstruction-only, 16 ties); descriptive
  exact two-sided p = **0.507812**.
- Frozen verdict: **`RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE`**
- Manipulation verification: **25/25 valid**.
- Primary immutable `requests/` tree: unchanged (`sha256:9523c889...`), independently
  reconfirmed while preparing this closure record.
- Observation-tree (compatibility view) integrity: before/after hash identical
  (`sha256:bfa82193...`), unchanged.
- Status: **CLOSED**

## Phase I synthesis anchor

- Final path: `research/phase-1/PHASE_I_SYNTHESIS.md`
- Frozen-synthesis SHA-256: `b5d1bd2620abca5fa83fa72ba1ee87707cac28804900547e0f1a57f4606b0e66`
- Accepted-draft SHA-256 (prior filename `PHASE_I_SYNTHESIS_DRAFT.md`):
  `e6210f5e2f863b3a549c3834191e6069c463f80f19022bf3992853521a5ffa92`
- The only transformation between the accepted draft and the frozen artifact was the
  filename (`PHASE_I_SYNTHESIS_DRAFT.md` → `PHASE_I_SYNTHESIS.md`) and its status line
  (`DRAFT FOR INTELLECTUAL REVIEW — NOT THE AUTHORITATIVE PUBLISHED CONCLUSION` →
  `FROZEN PHASE I SYNTHESIS — AUTHORITATIVE RESEARCH CONCLUSION`). No scientific content
  changed: a full-text diff between the two versions shows exactly one changed line (the
  status line) and an identical line count (650) otherwise.

## Authoritative Phase I conclusion

This closure record does not restate or re-derive the scientific conclusion. The
authoritative conclusion is the **"Phase I conclusion"** section of
`research/phase-1/PHASE_I_SYNTHESIS.md`, with the **"Executive conclusion"** section at the
top of the same document as its concise summary. Both sections state, among other things,
that RQ1 found no demonstrated material correctness advantage from packet representation
under equivalent evidence (an unambiguous null, not a formal proof of equivalence); that RQ2
observed a +0.120 durable-minus-reconstruction correctness difference against a +0.10
prespecified threshold, resting on 9 discordant pairs and a descriptive exact p = 0.507812,
at the smallest attainable threshold-crossing margin the 25-pair design could register; that
RQ2 is a preservation-centered comparison rather than a fully representation-controlled
preservation experiment; that long-term archival durability was not tested (24/25
reconstruction intervals were under three minutes); and that Phase I shifts the leading
hypothesis about Evidence Packets' value from representation toward preservation without
establishing that shift conclusively. This closure record is not a second synthesis and
should not be read as one.

## Deferred work

**`RQ3: DEFERRED — NOT REQUIRED TO INTERPRET PHASE I`**

Future questions identified by the synthesis — including replication with more discordant
pairs, longer reconstruction intervals, a representation-controlled preservation variant,
historical/nominal context (a distinct axis from both representation and preservation,
addressing whether comparative access to a source stream's prior nominal/anomalous
executions improves detection, classification, or attribution), grounding/hallucination
reduction as a primary construct, and instrument-capability effects — remain future work.
None of them is a condition of Phase I closure.

## Publication state

| Layer | State |
|---|---|
| Research execution | **CLOSED** |
| Scientific interpretation | **FROZEN** |
| Public-site reconciliation / publication | **PENDING** |

Closing Phase I research and freezing its scientific interpretation does not mean any
public-facing page (including pysynapse) has been reconciled with it. That is a separate,
not-yet-started activity.
