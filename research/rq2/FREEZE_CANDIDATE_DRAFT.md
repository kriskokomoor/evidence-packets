# RQ2 freeze candidate draft — replacement durability

**DRAFT — NOT FROZEN — NO PRIMARY EXECUTION AUTHORIZED**

Date: 2026-08-27
Dependency: `ADVERSARIAL_REVIEW.md`
Finalizer contract: `RESULT_FINALIZER_SPEC.md`

## Readiness status

The formal primary claim is narrowed to dbt target-bundle replacement. The bounded SQL
mechanism remains one separately reported case study and is never pooled into the primary
estimate. `DBT-NEXT-DISJOINT-v1` has mechanically generated the complete candidate corpus
at `freeze_candidate/DBT_EVENT_MANIFEST.json`: 50 eligible coherent bundles, 25
disjoint events, 50 unique captures/invocations, no reuse, no ordering ties, and no unused
eligible bundle.

The read-only result finalizer is implemented and tested against synthetic observations.
The remaining action before freeze is one independent review of this candidate and its
two-stage instrument qualification/freeze sequence.

Airflow loss, PostgreSQL drift, and external-reference loss remain excluded.

### Independent-review remediation map

- **P1-1:** guardrails now use RC1's symmetric, upper-only credited-arm-worsening rule;
  synthetic abstention-heavy and mirror regressions cover pass and veto directions.
- **P1-2:** finalization requires exact agreement with a self-hashed Stage-B instrument
  contract and independently checks provider/model/version/API, prompts, schema, renderer,
  grader, adapter, and configuration; missing or mixed identity fails closed.
- **P1-3:** Gemini 3.1 Flash-Lite is the sole candidate, the T0 gate runs at most once,
  and failure requires a new independently reviewed Stage-A cycle.
- **P1-4:** the gate is re-derived as 10/25 correct across at least 4/10 classes using the
  N=25 materiality structure and the treatment-blind RC1 prior described below.
- **P1-5:** all semantic, provider, retry/isolation, and accounting parameters are now
  explicitly assigned to Stage A, Stage B, or execution-time metadata below.
- **P2 timing:** the manifest, limitations, and result contract disclose exact T0-to-Tn
  gaps and restrict the claim to predominantly near-term source-native replacement.

These are candidate-owner corrections, not independent closure. This document remains
draft and authorizes no qualification or primary execution.

## Research questions

Primary candidate:

> For captured executions in this dbt/Airflow/PostgreSQL reference stack, does preserving
> the execution-time dbt target bundle improve later diagnostic correctness relative to
> reconstruction after that bundle is replaced by the next source-native dbt invocation?

Bounded case-study question:

> In the single audited `unit_01.sql` drift event, does diagnosis differ when source state
> is preserved at execution time versus reconstructed from the documented later revision?

No claim is made about evidence loss, retention expiration, mutable database values,
external references, or source drift generally.

## Hypotheses

For the dbt replacement stratum, let each pair difference be durable-arm correctness minus
reconstruction-arm correctness in `{+1, 0, -1}`.

- **H0:** the mean paired difference is not materially positive (`< +0.10`), subject to
  the frozen safety guardrails.
- **H1:** durable capture has a mean paired correctness advantage of at least `+0.10`, with
  no material worsening of unsupported assertions or justified-abstention rate.
- **Symmetric negative:** a mean difference of at most `-0.10`, with symmetric guardrails,
  favors reconstruction.

The SQL case has no population hypothesis or significance claim; its single paired result
is descriptive.

## Conditions and causal structure

- **Durable arm:** exact T0 source artifacts, unchanged.
- **Reconstruction arm:** same T0 artifact set except the coherent dbt target bundle is
  atomically replaced by the selected Tn bundle. For the separate SQL case, only the
  audited logical source path changes to its documented later revision.
- Both arms use the same canonical evidence builder, packet renderer
  (`evidence_packets.rq1.presentations.build_packet`), `rq1-view-v0.4.0` schema, diagnostic
  prompt/output schema, grader, ontology, and one-shot provider configuration.
- Fixture metadata, arm labels, selection paths/ordinals, and expected diagnoses are never
  model-facing.

## Experimental unit and pairing

One primary unit is one independently identified, disjoint T0/Tn dbt replacement event
anchored to one T0 genuine capture. Its two arm diagnoses form one matched pair. The SQL
case is one additional matched case-study pair representing one event. Repeated
serializations or multiple `impl-010` anchors do not increase the SQL event count.

## Degradation mechanisms and fixture rules

### DBT-NEXT-DISJOINT-v1

Use the complete rule in `ADVERSARIAL_REVIEW.md`. In summary: select genuine captures
with internally coherent complete manifest/run-results bundles; require common project,
adapter, version, filename, and project/target role; fail on duplicate invocation IDs or
ambiguous timestamps; sort strictly by bundle capture time; partition into disjoint
adjacent `(T0,Tn)` pairs; never reuse a capture; never consult scenario or diagnostic
outcomes; do not convert missing/partial T0 artifacts into degradation.

The generated manifest records 50 eligible bundles and 25 candidate events. It also records
each T0-to-Tn gap and the aggregate temporal scope. Its internal canonical hash is
`sha256:64e225733987227bcb379150c37edca6c05c43be5ae2e94e842fb0adb67a8f9d`;
its current pretty-printed file SHA-256 is
`3460543527ecb2e47afe2cf8ad3e9f62e932ca499467e17243fc193498fdc0fc`.
The selector is `src/evidence_packets/rq2/event_manifest.py` and fails rather than
resolving ambiguous ordering or logical-role drift. Its current SHA-256 is
`5e4fe078f4c52926fd668e443385d4f0fb6806da727a6fbf72ad1d0da28423cf`.

### UNIT01-AUDITED-DRIFT-v1

Use exactly one event and the complete rule in `ADVERSARIAL_REVIEW.md`: same logical
path, frozen T0 Git blob, audited later content, and the first complete `impl-010` anchor in
frozen plan order. No arbitrary SQL and no replicated event count.

## Instrument and pre-study competence gate

Retain `gemini-3.1-flash-lite` provisionally for continuity and known context/cost behavior;
do not authorize it for RQ2 primary inference solely because it passed RC1 provider
qualification. After the instrument-independent Stage-A freeze, run a fresh
**undegraded-T0-only competence qualification** using observations excluded from
pilot/primary results:

1. use the durable T0 input from all 25 frozen candidate events, once each;
2. render them with the exact proposed RQ2 renderer/prompt/schema, without any degradation
   or arm comparison;
3. require at least 10/25 correct (40%) and correct diagnoses in at least 4 of the 10
   represented implementation classes;
4. require 100% context acceptance, structured-output validity, isolation, grader
   compatibility, and resolver execution;
5. selection and thresholds are frozen before requests and treatment outputs remain
   uninspected.

Weighting RC1 conventional-arm class rates by this manifest's T0 composition gives about
6.6/25 expected correct (26%); only 5/10 represented classes had any RC1 success. The old
15/25 and 6/10 proposal was therefore about 2.3 times the expected score and was not a
defensible floor. The revised 10/25 threshold still requires performance materially above
that prior and supplies ten intact-evidence successes: a net-three-pair primary effect is
30% of that demonstrated ceiling. Requiring 4 classes prevents ten successes from being
concentrated in only the three largest class strata (4+3+3). These rules were chosen
without treatment outputs, test every frozen T0 once, and never filter individual events.

Model selection is closed and bounded: `gemini-3.1-flash-lite` is the sole candidate and
there is no fallback. The 25 T0 inputs may be used for exactly one competence gate. If the
provider is unavailable, deprecated, or cost-prohibitive before the gate, or if this model
fails the gate, stop with `RQ2_BLOCKED_BY_INSTRUMENT_FLOOR`. Qualifying another model or
reusing this gate requires a new independently reviewed Stage-A cycle.

### Exact instrument configuration to pin at Stage B

The self-hashed Stage-B `INSTRUMENT_CONTRACT.json`, its run-local copy, and every
observation must agree exactly on:

- provider `google-gemini-generate-content-v1beta`, requested model
  `gemini-3.1-flash-lite`, returned provider model version, and API surface
  `generativelanguage.googleapis.com/v1beta:generateContent`;
- independent one-shot request, candidate count 1, no chat/session/previous-response ID,
  cached content, stop sequences, safety overrides, or tools;
- explicitly sent `temperature=1.0`, `top_p=0.95`, `top_k=64`, and
  `max_output_tokens=2000`; JSON response MIME type plus the frozen response schema;
- inference timeout 180 seconds; arm-neutral pacing 2 seconds; at most one retry after
  1 second, only for transport failure or HTTP 408/429/500/502/503/504;
- system prompt hash `sha256:5b1bb929215b2b2f749eb7c37c194a83307f5c83c8e96bb828f7e36f746ac055`,
  task prompt hash `sha256:c4cfa5e6a542f7a7530b0d34955be8446694f8c5665913bf523074856639a01f`,
  schema hash `sha256:0860008e6a1cf74dd9212d154a1662db1ef1d4eeed6656edc38c5bd645fb5481`,
  renderer hash `sha256:86a35d3fe4a2ca3eb000aeb5d0b111504dee3aa337b09faadaadb346cf76dd44`,
  and grader hash `sha256:0be2a41fdc5a407ee0e28b661c06ea5296324e34aa964bde1c4cde97e3ec5e5c`;
- provider-reported token accounting and the official active price schedule captured with
  source/effective date at execution. Pricing identity/rates are operational metadata,
  not part of the verdict-gating Stage-B scientific instrument identity. Later pricing
  changes cost accounting, not study validity or verdict, and must be disclosed rather
  than replaced with a stale rate.

The freeze boundary is explicit. **A — Stage-A experimental semantics:** research question,
corpus/selection/treatment, renderer and prompt/schema meaning and hashes, grader/ontology,
metrics, guardrails/materiality, competence rule, sole-candidate/stopping rule, exclusions,
manipulation checks, finalizer, and scope. **B — Stage-B provider binding:** exact returned
model version, API/adapter identity, explicitly sent generation fields, timeout, pacing,
retry/isolation configuration, instrument-contract hash, and frozen randomized order.
**C — operational metadata:** provider-reported usage/latency and the sourced price schedule
effective at execution. Category C is recorded and reported but cannot change treatment
content, inclusion, grades, or verdict logic.

## Sample plan

- formal primary mechanisms: one (dbt target-bundle replacement);
- dbt scenario classes represented mechanically: 10 implementation classes;
- dbt replacement events/matched pairs: 25;
- primary requests: 50;
- SQL bounded case-study pairs: 1, executed and reported separately if authorized after
  the primary plan is frozen;
- total requests including that case: 52;
- each pair uses two fresh isolated one-shot requests.

The dbt primary is materially smaller than RC1's 60 pairs/120 requests and uses every
eligible bundle without post-hoc scenario balancing. It supports a within-reference-stack
paired estimate for dbt artifact replacement, not a high-powered or cross-platform
population claim. The single SQL pair supports only a documented case narrative.

All 25 mechanically selected events remain in the primary plan regardless of competence
qualification results for an individual T0. There is no event-level correctness filter:
conditioning inclusion on whether the subject solved T0 would select on the primary
outcome's prerequisite and change the estimand. The aggregate/class-coverage competence
gate accepts or rejects the instrument for the complete plan.

## Outcomes

### Primary

For the 25-event dbt stratum: mean paired diagnostic correctness difference,
`durable - reconstruction`. Correctness uses the pre-frozen ontology and grader. It stays
primary because the causal claim concerns preserved diagnostic capability, not artifact
completeness alone. The competence gate addresses RC1's floor risk before treatment
results exist.

### Secondary

1. evidence completeness/replacement verification, as a manipulation measure rather than
   diagnostic benefit;
2. justified-abstention rate and paired difference;
3. unsupported assertions per response and paired difference.

### Operational

Input/output tokens, latency, retry/failure counts, and provider cost by arm and total.

### Exploratory

Evidence-support, reference-resolution, confidence/calibration, scenario heterogeneity,
and the single SQL case beyond its raw paired correctness. Every such result is labeled
`EXPLORATORY — NOT A FROZEN PRIMARY RESULT` and cannot change the verdict. RC1's favorable
grounding observations are not used to choose the primary outcome.

## Manipulation checks

Every fixture must pass before primary inference:

- identical T0 inventory count, identities, envelope/content hashes, and path-aware hash;
- durable arm exactly equals T0;
- reconstruction differs only in the declared artifacts;
- coherent source-native Tn invocation/revision and strictly later state;
- all unrelated artifacts byte-identical with no additions/disappearances;
- same canonical builder, renderer, schema, prompt, and wrapper metadata;
- fixture and ground-truth metadata absent from diagnostic input;
- deterministic replay hashes match;
- provenance and source-native IDs preserved;
- no capture reused across dbt pairs and SQL event count equals one.

A fixture-level failure before inference removes no observation: it blocks the entire
candidate plan so the plan can be corrected and re-frozen. A manipulation discrepancy
found after inference invalidates the entire run, not merely the inconvenient pair.

## Exclusion and failure rules

Pre-plan exclusions are only: missing/partial T0 dbt bundle, incoherent invocation IDs,
ambiguous/equal timestamps, incompatible project/adapter/path role, insufficient Tn
evidence, or inability to verify the audited SQL bytes. All exclusions and the resulting
plan hash are frozen before qualification.

Never exclude a pair for diagnostic content, correctness, confidence, citation behavior,
or effect on the aggregate. Schema-invalid output or terminal provider failure receives
only the frozen bounded transient retry policy. If unresolved, the planned primary run is
incomplete and the verdict is inconclusive; no replacement capture is selected.

Ground-truth leakage, wrong arm content, duplicate response/context identity, session/tool
carryover, study drift, or a failed manipulation check invalidates the run.

## Order, isolation, retries, and persistence

- Generate a deterministic seed before provider qualification; randomize pair order and
  within-pair arm order once, persist it, then freeze it.
- Use independent one-shot requests with fresh context IDs, no conversation/session
  carryover, cached content, or tools.
- Serialize requests conservatively; pacing is arm-neutral and operational only.
- Apply exactly the Stage-B configuration above. Do not retry poor diagnoses, schema
  failures, or other non-transient outcomes.
- Persist intent before each request and attempts, provider response, structured output,
  resolver/grade, token/latency/cost, and completion atomically as each request finishes.
- Qualification, pilot, partial attempts, and primary runs use separate immutable roots
  and explicit exclusion watermarks. A fresh primary execution never reuses prior
  observations.

## Decision and statistical criteria

For the dbt stratum, compute `durable - reconstruction` across all 25 frozen pairs:

- `>= +0.10` and both guardrails pass: supports durable-capture advantage;
- `<= -0.10` and symmetric guardrails pass: favors reconstruction;
- otherwise: no demonstrated advantage;
- incomplete/invalid execution: inconclusive.

Let each delta be `durable - reconstruction`. A durable-favoring result passes only when
`unsupported_delta <= 0.10` and `abstention_delta <= 0.10`; a reconstruction-favoring
result passes only when `unsupported_delta >= -0.10` and `abstention_delta >= -0.10`.
These match RC1's upper-only credited-arm-worsening rules. More abstention in the
evidence-poor opposing arm cannot veto an advantage; more abstention in the arm being
credited can. The grader/ontology definition cannot be improvised afterward.

Report a two-sided exact McNemar/binomial test over discordant correctness pairs with its
exact numerator/denominator and p-value. It is a predeclared descriptive inferential
summary, not a separate verdict gate, because 25 within-stack events do not support a
high-powered general population claim. Report the raw paired difference as the effect
size; no standardized effect size is added.

With 25 pairs the raw effect changes in increments of `0.04`; the `0.10` threshold is
therefore first crossed at a net three-pair difference (`0.12`). Retaining `0.10` preserves
RC1 continuity and encodes a practically material change of roughly one diagnosis in ten.
It was selected before RQ2 treatment inference. The exact test is descriptive only and
does not contribute a second significance gate to the formal verdict.

## Result finalization

The read-only contract is `RESULT_FINALIZER_SPEC.md`; the implementation is
`src/evidence_packets/rq2/finalize_primary.py`, current SHA-256
`e8bbfc010c88e199724565c599525be771679df53461af857e5636e7c9d4c8b8`
(Stage-A candidate; not frozen). It passes synthetic durable-advantage,
reconstruction-advantage, null, guardrail, malformed/duplicate/incomplete data,
SQL-separation, exact-test, and filesystem-immutability tests. It must be independently
reviewed and frozen before primary execution. Expected outputs are
`results/RQ2_PRIMARY_RESULT.json` and `results/RQ2_PRIMARY_RESULT.md`. It must validate all
pairs/manipulations, reject contamination/duplicates/incompleteness, use persisted grades,
report dbt primary and SQL case separately, calculate operational results, hash
observations before/after, and make no provider call.

## Limitations and scope

- dbt replacement supports claims only about artifact replacement/version drift in this
  controlled stack.
- `unit_01.sql` is one bounded source-state drift event, not replicated evidence of source
  drift generally.
- the same reference stack and scenario driver produce all events; organizational and
  deployment independence is absent.
- temporal scope is near-term overwrite, not realistic postmortem delay: 24/25 T0-to-Tn
  gaps are under 180 seconds (minimum 29.821 s, median 110.712 s); the maximum is
  408196.277 s (4.72 days). Captures come from two batches, with one cross-batch event.
  Results therefore support only within-stack, near-term artifact-replacement claims.
- Tn reconstruction is simulated from real captured successors rather than performed by a
  later human investigator.
- RC1's instrument floor may recur; the competence gate is mandatory.
- Airflow log loss, PostgreSQL state drift, external-reference loss, random missingness,
  and generic source mutation are excluded.

## Two-stage freeze and execution order

1. independent review of this draft, event manifest, selector, manipulation contract,
   outcome rules, and finalizer;
2. **Stage A freeze:** hash-lock every instrument-independent component, including event
   manifest, renderer/schema, prompt, grader/ontology, competence rule, randomization
   method, thresholds, and finalizer;
3. treatment-blind provider/context qualification and the 25-request undegraded-T0
   competence gate, with all records excluded from pilot/primary;
4. **Stage B freeze:** record the passing exact model/provider version and configuration,
   qualification evidence, fixed random seed/order, and Stage-A hashes; pricing is
   separately recorded as non-gating operational metadata at execution/finalization;
5. optional tiny operational pilot only if predeclared by independent review; it may test
   persistence/rate limits but may not tune content or eligibility;
6. shell-owned fresh 50-request dbt primary execution, plus the separately watermarked
   two-request SQL case only if Stage B authorizes it;
7. run the already-frozen finalizer.

No reconstruction-arm diagnosis may occur before Stage B. A failed gate may change only
the proposed instrument through a new treatment-blind qualification cycle; changing any
experimental content requires a new Stage A review/freeze.
