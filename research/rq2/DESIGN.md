# RC2 design proposal — Evidence Durability

Status: **PROPOSED — NOT FROZEN, NOT EXECUTED**. This document is a design proposal only.
It defines what a future freeze package should contain; it does not itself freeze or run
anything. No RC2 code beyond what is explicitly noted as small dry-run scaffolding exists
yet.

## Mechanical substrate status — 2026-08-27

The first fixture-validation milestone is complete, but RC2 remains proposed and
unfrozen. `src/evidence_packets/rq2/fixture_validation.py` mechanically validates four
tiny fixtures without inference:

- two coherent dbt target-bundle replacements selected by capture time, with each later
  manifest and run-results document proven to share one source-native invocation ID;
- two bounded `unit_01.sql` substitutions selected from the first two `impl-010` entries
  in frozen plan order, using only the revisions recorded by the reconciliation audit.

All four fixtures prove identical T0 arms, reconstruction-only changes, deterministic
replay, unchanged unrelated artifacts, ground-truth isolation, and a common packet
renderer/schema. Records are under `research/rq2/fixture_validation/`.

This validation changes one earlier recommendation in this proposal: representation
symmetry is now mandatory. Both arms must use the same deterministic final renderer; the
natural-format packet-versus-conventional proposal below is retained as design history
but is superseded by `EVIDENCE_DURABILITY_MATRIX.md` and the validated fixture
structure.

Airflow log loss remains proposed only. Local inspection found no concrete retention
duration, cleanup schedule, or remote-log lifecycle configuration for the reference stack;
see `AIRFLOW_RETENTION_VALIDATION.md`. PostgreSQL value drift also remains unvalidated
because existing probes do not retain row values. The next milestone is adversarial review
and freeze-candidate design for the two validated mechanisms—not a primary run and not a
general degradation engine.

Adversarial review now further limits that substrate: the rolling dbt examples and the two
SQL examples are not independent event samples. `ADVERSARIAL_REVIEW.md` predeclares a
disjoint dbt successor rule and treats the audited SQL change as one case. The resulting
freeze-candidate draft is `FREEZE_CANDIDATE_DRAFT.md`; the pre-execution finalizer
contract is `RESULT_FINALIZER_SPEC.md`. No RQ2 freeze or execution is authorized.

The scope decision is now resolved: the formal primary candidate is dbt target-bundle
replacement only; SQL is a non-pooled bounded case study. The mechanical selector produces
25 disjoint events in `freeze_candidate/DBT_EVENT_MANIFEST.json`, and the candidate
finalizer is implemented against synthetic observations. The draft is ready for one
independent review, not yet frozen.

## Why this follows from RC1, not around it

RC1 (`research/rq1/RC1_CONCLUSION.md`) held evidence content equivalent between conditions
and varied only its *representation* (conventional vs. packet). It found no material
correctness difference. RC2 must not re-ask "is packet JSON easier to read" with a
different model or a bigger sample — that would not be a new question, it would be RC1
again with the knob turned to see if the null result goes away.

The repository's own engineering record independently motivates a different axis. The
`docs/research/current-state-and-gap-analysis.md` gap analysis of the historically named
collector — written before RC1 existed — found: "A collector failure or missing artifact
produces no durable evidence record," "Raw `manifest.json` and `run_results.json` content
is not retained... hashes and local paths cannot reconstruct it," and listed a durable,
content-addressed evidence store as a missing future capability (G24 and surrounding
findings). Separately, RC1's own closure work hit a live instance of exactly this problem:
`research/rq1/audits/2026-08-26-unit-01-freeze-reconciliation/RECONCILIATION_NOTE.md`
documents a working-copy source file (`reference/models/unit_01.sql`) that had silently
drifted from its frozen content — a mutable operational artifact changing out from under
an experiment that assumed it was stable. That incident was caught only because RC1
happened to hash-check its frozen components before every qualification and execution
pass. A conventional postmortem investigator, arriving later with no such hash-check
discipline, would have had no way to know the file they were reading was not the file that
ran.

That is the RC2 premise: not "is the packet nicer to read" but **"does the evidence still
exist, unaltered, when someone actually needs it?"**

## Research question

> Does capturing diagnostic evidence at execution time preserve later diagnostic
> capability, relative to reconstructing evidence from the same operational sources after
> those sources have degraded under realistic retention, rotation, and mutation behavior?

Refinement from the prompt's candidate wording: the original phrasing ("preserve later
diagnostic capability when conventional operational evidence sources are ephemeral,
mutable, or subject to retention limits") is close but conditions the whole study on an
unproven premise ("when... sources are ephemeral"). RC2 should instead *establish* the
degradation as a controlled, documented treatment rather than assume it as background
fact — the question above states the comparison directly as a manipulation (captured vs.
reconstructed-after-degradation) rather than a background condition, which is what makes
it falsifiable and freezeable in the same style as RQ1.

## Hypotheses

- **H0 (null):** Paired diagnostic correctness under durably-captured evidence equals
  paired diagnostic correctness under evidence reconstructed from degraded operational
  sources, within the same material threshold used in RC1 (|difference| < 0.10, subject to
  guardrails defined below).
- **H1 (alternative):** Durably-captured evidence yields materially higher paired
  diagnostic correctness (and/or materially higher justified-abstention-when-warranted
  rate — see Secondary Outcomes) than reconstruction from degraded operational sources.

A symmetric negative alternative (reconstruction outperforms capture) is retained for the
same reason RC1 kept one: the apparatus must be able to say so if that is what happens,
not just fail to reject H0 in the hoped-for direction.

## Experimental unit

One matched pair = one genuine scenario execution, diagnosed twice under an **identical
diagnostic prompt, schema, and grader**, differing only in which evidence set is supplied:

- **Capture arm:** the Evidence Packet exactly as captured and durably persisted at (or
  immediately after) execution time — unaffected by anything that happens afterward.
- **Reconstruction arm:** evidence assembled as if someone went back to the same
  underlying operational sources (Airflow, the dbt `target/` directory, PostgreSQL, the
  source repository) at a later, predeclared "diagnosis time," after a documented
  degradation policy has been applied to those sources' recoverability.

This mirrors RQ1's pair structure (one comparison unit, two arms, same grader) so the
statistical and freeze machinery already built and validated in RC1 can be reused with
minimal new apparatus.

## Evidence sources

Reuses the five artifact classes RQ1's real-stack apparatus already captures per execution
(seen directly in e.g. `research/rq1/study/runs/impl-001/run-1/source-artifacts.json`):

| Artifact | Source system | Native realistic durability behavior |
|---|---|---|
| `airflow-log` | Airflow task log | Rotated/deleted by log-retention configuration |
| `airflow-state` | Airflow metadata DB (DAG run record) | Pruned by DAG-run history retention / `airflow db clean` |
| `dbt-manifest` | dbt `target/manifest.json` | Overwritten in place by the next dbt invocation |
| `dbt-run_results` | dbt `target/run_results.json` | Overwritten in place by the next dbt invocation |
| `postgres-probe` | PostgreSQL runtime state | Mutated/deleted by subsequent writes; no time-travel in vanilla PostgreSQL |

A sixth class, **source/deployment state** (e.g. `reference/models/unit_01.sql`,
`profiles.yml`), is added because RC1's own reconciliation incident showed it is a
realistic and consequential degradation mode: a mutable file that a later, unrelated
process overwrites.

## Durability mechanisms (degradation model)

Each artifact class gets one predeclared, deterministic degradation rule, chosen to
correspond to genuinely common operational behavior rather than an arbitrary deletion
designed to make either arm win:

| Artifact | Degradation rule |
|---|---|
| `airflow-log` | Deleted (log-retention window elapsed) |
| `airflow-state` | DAG run record pruned; only run existence/timestamp recoverable from a coarser summary table, not the full state payload |
| `dbt-manifest` / `dbt-run_results` | Replaced with the artifact from the *next* dbt invocation in the same reference stack (the file was genuinely overwritten by later activity, not fabricated) |
| `postgres-probe` | Re-queried against the mutated present-day table state (post subsequent inserts/updates/deletes already present in the reference stack, or a documented fixed mutation script if none exist naturally) |
| Source/deployment file | Replaced with its current working-tree content at a later point in the reference stack's history (the same class of drift caught in the unit-01 incident) |

Rules are **artifact-class-scoped, not scenario-scoped or ground-truth-scoped**: the same
rule applies to every scenario's `airflow-log`, regardless of whether that scenario is
easy or hard, and the rule is authored and frozen before any scenario's ground truth is
consulted. This is the direct analog of RQ1's leakage/selection controls
(`research/rq1/DESIGN_NOTE.md`, `research/rq1/INFORMATION_BARRIERS.md`) applied to the new
treatment axis.

**Explicitly rejected:** deleting or corrupting evidence in a way chosen per-scenario to
produce a target result, using a fabricated "file not found" that would not occur under
any real retention policy, or degrading only the specific fact the grader checks.

## Time/degradation model

**Recommendation: a single deterministic degraded state per artifact class, not a
continuous decay curve or multiple staged levels.** RQ1's own retrospective lesson is
explicit about not spiraling the apparatus; a staged decay model (e.g., 1 day / 7 days /
30 days / 90 days) would multiply scenario x stage x repetition combinations for
uncertain marginal insight, when the qualitative architectural question — does *any*
realistic degradation event change diagnostic capability — does not require a dose-response
curve to answer with a falsifiable primary result. A dose-response follow-up is recorded
as a future question (see Lessons/Future Work), not built into RC2.

Concretely: "diagnosis time" is simulated, not elapsed in real time. The reconstruction
arm's evidence is built by deterministically applying the table above to already-existing
reference-stack state (reusing later runs' overwritten dbt artifacts, later mutated
Postgres rows, etc., where the reference stack already contains them) rather than by
literally waiting out a retention window on a live Airflow/PostgreSQL instance. This is a
disclosed simplification (see Validity Threats), and it is what keeps RC2's apparatus
effort a small fraction of RQ1's: **no new Airflow DAG runs, dbt invocations, or
PostgreSQL executions are required** — RC2 can be built entirely on top of the already
frozen and already-captured RQ1 genuine-execution corpus in `research/rq1/study/runs/`.

## Ground truth

Reuses RQ1's existing separation: ground truth lives only in
`research/rq1/study/_private/ground-truth.json`, is never a presentation input, and is
consulted by the grader alone, exactly as in RC1. The degradation-rule authoring step
above must be completed and frozen with no access to which scenarios' ground truth would
be helped or hurt by a given rule — the same blinding discipline RQ1's leakage scanner and
`INFORMATION_BARRIERS.md` already enforce, extended to cover the new degradation-policy
authorship step.

## Evidence equivalence at capture time

Both arms begin from **identical execution-time evidence** — the same genuine scenario
execution's captured artifacts, verified equal by reusing RQ1's frozen lossless
equivalence machinery (`src/evidence_packets/rq1/equivalence.py`,
`rq1-lossless-equivalence-v0.3.0`). The experimental manipulation happens strictly between
capture time and diagnosis time: the capture arm's evidence is the execution-time snapshot,
untouched; the reconstruction arm's evidence is what the degradation rules above leave
recoverable when "re-fetched" at simulated diagnosis time. This is the causal-isolation
requirement from the design brief: if both arms started from different evidence, a
correctness difference would be uninterpretable (it could just mean the packet arm was
handed more/different facts to begin with, not that durability mattered). Starting them
identical and manipulating only downstream availability is what makes the causal claim
"durable capture vs. later reconstruction" — not "more evidence vs. less evidence by
design."

## Representation format (controlling for RC1's variable)

**Recommendation: both arms are diagnosed in the same representation family used for
their own natural production path** — capture arm in the frozen v0.4 packet format
(because that is what durable capture actually produces), reconstruction arm in the
conventional/raw format (because that is what someone manually reconstructing from
operational tooling actually produces). This is deliberately *not* format-controlled, and
that is a considered choice, not an oversight: RC1 already independently established, at
full study scale, that representation format alone does not move correctness materially.
Given that result, using each arm's natural representation does not reintroduce RC1's
tested variable as a live confound — it reflects the real deployment shape of the
comparison RC2 is actually about. A format-controlled variant (both arms in conventional
format, varying only which facts are present) is recorded as an optional robustness check
if reviewer critique requires it before freeze, not as a mandatory arm (see Freeze
Procedure).

## Diagnostic instrument

**Recommendation: reuse `gemini-3.1-flash-lite`, unchanged.** Per RC1's own lesson
("avoid changing the diagnostic instrument after observing primary results"), and because
this is a genuinely new question rather than a retry of RC1, reusing the already-qualified
instrument is defensible on its own terms: it is qualified, its cost/latency profile is
known ($6.89 for the full RC1 primary run), and it avoids reopening the multi-attempt
qualification chain (`gpt-5.4-nano` context failure, `gemini-2.5-flash-lite` deprecation)
that consumed real time in RC1.

**Tradeoff, stated explicitly:** RC1 found this instrument's absolute accuracy was low (13/60
and 12/60) and near floor on 7 of 12 scenario classes. If RC2 also lands near floor, a
durability effect could be masked the same way a representation effect might have been.
This is a real risk, not a reason to swap models pre-emptively — RC1's own Limitations
section records "does a more capable instrument reveal an effect invisible near the
accuracy floor" as a *future* question, to be answered by a separate, explicitly
model-focused study if RC2's own result turns out inconclusive because of floor effects —
not by silently substituting a stronger model into RC2's primary run.

## Primary outcome

Paired repetition-level diagnostic correctness, capture-minus-reconstruction — the direct
structural analog of RC1's `packet_minus_conventional_correctness`, computed the same way
(mean of per-pair {+1, 0, -1} differences), against the same style of symmetric material
threshold (proposed: keep ±0.10 for continuity with RC1 unless a smaller, well-justified
threshold is argued for and frozen before execution).

## Secondary outcomes

- **Justified-abstention rate under missing/degraded evidence** — promoted to a
  *named, predeclared secondary outcome* (not merely exploratory) because it is
  mechanistically central to what durability failure looks like: a diagnostic subject that
  correctly abstains when the reconstruction arm's evidence is insufficient is behaving
  correctly, and conflating that abstention with plain incorrectness (as RC1's frozen
  grading rule does for its own primary-outcome purposes) would understate the value of
  knowing evidence is missing. This requires a small, frozen ontology extension (an
  explicit "evidence insufficient to determine" adjudication class) qualified before RC2's
  primary execution, analogous to how RC1 froze `ONTOLOGY.json` and `ADJUDICATION.md`
  before its own primary run.
- Evidence completeness (fraction of execution-time artifact classes actually recoverable
  in the reconstruction arm, per pair) — a direct manipulation-check metric, not a
  diagnostic-quality metric, used to confirm the degradation rules produced a materially
  different evidence set (this is RC2's analog of RC1's disclosed representation-size
  measurement).
- Reference resolvability, unsupported assertions, diagnostic confidence/calibration
  (Brier score) — reused unchanged from RQ1's frozen grader, for the same reason RC1 kept
  them: continuity of instrumentation, not because they are expected to move.
- Cost and latency, disclosed but not elevated to primary, matching RC1's treatment.

These are chosen for their direct relevance to the durability question (does the subject
know when it doesn't know), not because packets performed well on similar-sounding metrics
in RC1's exploratory findings — the grounding-metric hypothesis RC1 generated is a
candidate topic for a *different* future study, not smuggled into RC2 as a primary outcome.

## Matched design

Within-scenario, within-repetition matched pairs, exactly as RC1: each genuine execution
is diagnosed once per arm, using a fresh one-shot/stateless context per request (reusing
RQ1's frozen context-isolation component), analyzed via paired difference rather than
unpaired condition means.

## Degradation controls

- **Deterministic**: the degradation rule per artifact class is a pure function of (base
  artifact, rule), with no randomness, so any reviewer can re-derive the reconstruction
  arm's evidence set byte-for-byte from the frozen rule table and the existing
  `research/rq1/study/runs/` corpus.
- **Condition-independent except for the architectural distinction**: the same rule table
  applies to every scenario and repetition; nothing about a specific scenario's ground
  truth or expected difficulty is allowed to influence which rule it receives.
  Rule-authorship must be attested as ground-truth-blind, the same discipline RQ1 already
  applies to scenario/prompt authorship (`INFORMATION_BARRIERS.md`).
  - **Documented**: the rule table above (or its frozen successor) is committed as a frozen
  component, hashed the same way RC1 hashed its 25 components.
- **Auditable**: because degradation is deterministic and derived from already-committed
  reference-stack history rather than live destructive action, a reviewer can regenerate
  and diff the reconstruction arm's evidence independently at any time — nothing is
  destroyed to produce it.

## Leakage controls

Reuses RQ1's frozen leakage scanner (`rq1-leakage-v0.2.0`) unchanged. Additionally: an
"evidence unavailable" notice in the reconstruction arm must use the same neutral,
scenario-blind vocabulary RQ1 already uses for a legitimately-absent source (e.g. the
existing `impl-002` relation-absence scenario's "relation not found" framing) — "not
found" is realistic operational information the subject is entitled to see, but the
*reason* given must never hint at retention windows, experiment structure, or which arm is
being tested. A pre-freeze leakage pass must specifically check that no degraded artifact
accidentally contains a diagnostic breadcrumb the intact artifact lacked (e.g., a
differently-worded error message that happens to name the true root cause more directly
than the original).

## Freeze procedure

Reuse RC1's validated two-stage pattern (`research/rq1/study/FREEZE_RECORD.json`,
`FREEZE_CANDIDATE.json`) rather than inventing a new one: Stage A commits all study-critical
content (scenario subset, degradation rule table, extended ontology/adjudication for
"evidence insufficient," diagnostic prompt/schema — reused unchanged, grader, material
threshold); Stage B is a small attestation commit over exactly the derived freeze-verdict
files, with Stage A as its parent. Component-hash gating, private-truth-hash verification,
and a formal freeze record mirror RC1's `research/rq1/study/FREEZE_RECORD_VALIDATION.json`
structure. **Do not overengineer**: RC2 does not need a new 25-component checklist
reinvented from scratch — most components (grader, ontology base, context isolation,
equivalence verifier, leakage scanner, diagnostic prompt/schema, software versions) are
inherited verbatim from RQ1's frozen commit and only need a hash-equality check against
that commit, not independent re-review. Only the genuinely new components (degradation
rule table, evidence-insufficient ontology extension, scenario subset, primary/secondary
outcome definitions) need full adversarial review.

## Stopping rule

RC2 design is sufficiently complete to freeze and execute when:

1. The degradation rule table is implemented as a small, tested, deterministic transform
   (not prose) over the existing `research/rq1/study/runs/` corpus, with unit tests proving
   determinism and proving each rule matches its documented policy.
2. A 2-pair dry run (the same role RQ1's `research/rq1/dry_runs/` served) demonstrates the
   reconstruction arm's evidence is materially different from the capture arm's, that
   ground truth is not leaked, and that the grader's new "evidence insufficient" class
   fires correctly on at least one manufactured fully-degraded case.
3. Scenario subset and repetition count are chosen and documented (see Sample Structure)
   before any evidence is inspected for those scenarios' actual degraded content.
4. At most **two** adversarial review rounds are budgeted before freeze (RQ1 needed four;
   RC2's novel surface area — one new treatment axis, one new ontology class — is smaller,
   and RQ1's four-round process already re-validated everything RC2 inherits unchanged).
5. A cost estimate for the full primary run is produced from the frozen sample size and
   the known per-token pricing before qualification, not after.

No further design elaboration should happen past that point; the freeze/review cycle takes
over from there, exactly as it did for RC1.

## Sample / repetition structure (proposed)

RC1 used 12 scenario classes x 5 repetitions x 2 conditions = 120 requests. RC2 is
recommended to be **materially smaller**:

- **Scenario subset, not all 12.** Select scenario classes whose ground-truth-relevant
  evidence plausibly lives in a mutable/volatile artifact class (candidates: `impl-002`
  relation-absence, `impl-003` database-unavailable, `impl-005`/`impl-011`
  upstream-schema-change, `impl-006` data-quality-unique, `impl-009`
  execution-time-limit, `impl-010` transient-retry-recovery, `impl-012`
  data-quality-null — seven classes whose defect signature depends on Postgres/Airflow
  runtime state rather than static SQL logic). Retain one or both of the two
  reliably-solved classes (`impl-004` invalid-sql, `impl-007` numeric-computation-error) as
  a **built-in floor/sanity check**: if degradation does not touch the artifact class that
  carries their defect, correctness should stay high in both arms, which is a useful
  manipulation-check independent of the main hypothesis. Proposed subset: 8 classes.
- **3 repetitions per class** (down from 5): 8 x 3 = 24 matched pairs, 48 diagnostic
  requests — 40% of RC1's primary volume. Repetition count is a place to spend more budget
  later if the pilot suggests it is needed; it is not where RC2's apparatus complexity
  lives.
- This keeps projected cost in the same low-single-digit-dollar range as RC1's $6.89 full
  run, and keeps the apparatus build small because it reuses RQ1's existing captures rather
  than running new executions.

This is a starting proposal for the freeze package to refine, not a frozen plan.

## Provider/instrument recommendation

`gemini-3.1-flash-lite`, unchanged from RC1 — see Diagnostic Instrument above for the
tradeoff discussion.

## Lessons from RC1 applied to RC2

- **Freeze before primary execution.** RC2 reuses RC1's two-stage freeze pattern rather
  than inventing a new one, and this document explicitly is not that freeze.
- **Qualify the provider before study execution.** Reusing `gemini-3.1-flash-lite` still
  requires a fresh qualification pass scoped to RC2's new prompt surface (the
  evidence-insufficient handling), not a full re-run of RC1's provider-selection chain.
- **Use a shell-owned runner for long executions.** RC1's aborted `rc1-primary-20260826T160848Z`
  run and its clean `USER_STOPPED_PARTIAL_DO_NOT_AUTO_RESUME` handling is the pattern to
  keep: any interrupted RC2 run must be resumable/abortable without risking duplicate
  paid requests.
- **Separate qualification, pilot, and primary artifacts** in distinct directories with
  `excluded_from_study` watermarks, exactly as RC1's `research/rq1/qualification/`,
  `research/rq1/matched-pilot/`, and `research/rq1/primary/` layout.
- **Continuously persist observations** as they complete, not in a single end-of-run
  batch, so a partial run is still auditable (as RC1's aborted run's 12 persisted
  observations were).
- **Make execution restart semantics explicit** before execution starts, in writing, not
  improvised mid-run.
- **Freeze the result finalizer before primary execution**, including its observation-tree
  before/after hash check, so analysis code cannot be written (even unconsciously) to favor
  a result.
- **Estimate context/token burden before provider selection.** RC1's cost-pause audit
  caught a ~$91-140 projected overrun before it was fully spent; RC2's smaller sample
  should still get a pre-qualification cost estimate as a named step, not an afterthought.
- **Do not change the diagnostic instrument after observing primary results** — stated
  explicitly above and worth repeating as a standing rule for every future RC.
- **Distinguish primary, operational, and exploratory findings** in the eventual RC2
  conclusion document, following the same three-tier structure this RC1 closure used.

## Portfolio / research relevance

RC2 is designed to answer, for a reader who does not need to believe in agentic AI at all:
**why capture an Evidence Packet at execution time, rather than just leaving the
operational systems to hold the evidence?** The RC1 result already shows the packet's
JSON shape is not, by itself, the value driver for LLM-based diagnosis. RC2's premise —
independently corroborated by this repository's own gap analysis and by the unit-01 drift
incident inside RC1's own closure — is that the value is in *persistence*: operational
systems routinely fail to retain the state that later diagnosis needs, for ordinary,
well-understood reasons (log rotation, artifact overwrite, mutable rows, retention
windows), not because of any AI-specific concern. A credible negative result here (capture
does not measurably help, because reconstruction from operational systems recovers enough
in practice) is as reportable and as useful to a platform engineer as a positive one — RC2
should be designed to find that out, not to manufacture the opposite.

## Major validity threats

- **Simulated, not elapsed, degradation.** Reusing already-committed reference-stack
  history to stand in for "what a retention policy would have left" is a disclosed
  simplification, not a live destructive retention run. It may understate real-world
  entropy (partial corruption, inconsistent partial deletes, human error) and should be
  named as a limitation in the eventual RC2 conclusion, not smoothed over.
- **Floor-effect risk carried over from RC1.** The same instrument, at similar absolute
  accuracy, risks masking a real durability effect the same way it may have masked (or
  genuinely refuted) a representation effect in RC1. RC2's stopping rule and Limitations
  section must address this directly if it recurs, rather than being reused as an
  after-the-fact excuse.
- **New ontology/adjudication surface** ("evidence insufficient to determine") is
  genuinely new grading logic, not inherited unchanged from RQ1, and needs its own
  qualification-style validation before it can be trusted the way RQ1's four-times-reviewed
  grader is.
- **Representation-family choice is a judgment call**, not a proven-necessary one (see
  Representation Format above); a reviewer could reasonably require the format-controlled
  variant before freeze, which would add one more arm and should be budgeted for if
  requested.
- **Reuse of RQ1's genuine-execution corpus** ties RC2's ceiling to that corpus's scenario
  design and defect realism; it does not independently validate that the *specific*
  degradation events chosen are the most consequential ones in real dbt/Airflow/Postgres
  operations — that judgment is exercised by the design table above and should be
  reviewed, not assumed correct on the strength of this document alone.

## Concrete next implementation milestone

Build the deterministic degradation transform as a small, independently testable module
(e.g. `src/evidence_packets/rq2/degrade.py`) that takes one existing
`research/rq1/study/runs/<impl>/<run>/source-artifacts.json` set and the frozen rule table
above, and emits the reconstruction arm's derived evidence set — with unit tests proving
(a) determinism, (b) that each artifact class transform matches its documented rule, and
(c) that the capture arm (unmodified original) and reconstruction arm (transformed) differ
in at least the artifact classes the rule table says they should. This requires no new
Airflow/dbt/PostgreSQL execution and no paid provider calls, and is the natural first
checkpoint against the Stopping Rule's item 1 before any qualification spend.
