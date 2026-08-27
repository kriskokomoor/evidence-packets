# RQ2 independent adversarial review — dbt target-bundle replacement

Status: **INDEPENDENT REVIEW — RQ2 NOT FROZEN — NO PRIMARY/PILOT/QUALIFICATION EXECUTION AUTHORIZED BY THIS DOCUMENT**
Reviewer stance: adversarial, read-only. No LLM inference was executed. RC1 was not modified.
Date: 2026-08-27

## 1. Review scope

Reviewed against the repository's own artifacts and against independently reconstructed
ground truth (not against prior narrative summaries): `FREEZE_CANDIDATE_DRAFT.md`,
`ADVERSARIAL_REVIEW.md`, `EVIDENCE_DURABILITY_MATRIX.md`,
`RESULT_FINALIZER_SPEC.md`, `DESIGN.md`, `freeze_candidate/DBT_EVENT_MANIFEST.json`,
`fixture_validation/`, `src/evidence_packets/rq2/{event_manifest,fixture_validation,finalize_primary}.py`,
their three test modules, RC1's frozen finalizer for comparison, and the underlying 60-execution
genuine corpus at `research/rq1/study/runs/`.

## 2. Independent checks performed

- Reconstructed the entire dbt-bundle-eligible corpus **from `source-artifacts.json` files
  directly**, with a script that imports nothing from `evidence_packets.rq2` — i.e. a fully
  independent re-derivation, not a re-run of the production selector alone.
- Separately ran the production selector (`event_manifest.build_manifest()`) fresh against
  the current repository state and diff-compared its output byte-for-byte against the
  shipped `DBT_EVENT_MANIFEST.json`.
- Verified the manifest's internal `manifest_sha256` and the documented file SHA-256 by
  independent recomputation.
- Directly rendered a fixture through the real packet renderer and grepped the rendered
  JSON for capture IDs, `impl-*` labels, repetition labels, and repository paths.
- Constructed a synthetic observation set exercising the guardrail logic outside the
  finalizer's own test suite, to probe a scenario the shipped tests do not cover.
- Computed exact T0→Tn time gaps for all 25 candidate pairs directly from timestamps.
- Cross-tabulated the manifest's T0 implementation-class composition against RC1's own
  independently-recomputed per-scenario correctness rates (both conditions) to estimate
  expected competence-gate performance.
- Ran `tests/unit/test_rq2_event_manifest.py`, `test_rq2_fixture_validation.py`,
  `test_rq2_primary_finalizer.py`, the full `tests/unit` suite, `ruff check`, and
  `git diff --check` (via `git add -N` on the untracked RQ2 files, then `git reset`, so no
  content was staged or modified).
- Re-ran RC1's own `integrity()` function and recomputed RC1's primary observation-tree
  hash live, against the value RC1 recorded at closure.
- Manually verified the exact two-sided binomial/McNemar formula by hand for several
  discordant-pair splits (scipy unavailable in this environment).

## 3. Independently reconstructed event corpus

| Claim | Independently reconstructed | Manifest claims | Match |
|---|---:|---:|---|
| Total genuine run directories | 60 | — | — |
| Complete dbt bundles (manifest+run_results present) | 50 | 50 | ✓ |
| Incomplete (5 neither, 5 manifest-only) | 10, split by `impl-003`(5)/`impl-008`(5) | implied 5+5 | ✓ |
| All 50 candidates internally coherent (matching invocation ID/start/version) | 50/50 | implied | ✓ |
| All 50 `excluded_from_study == False` | 50/50 | — | ✓ (genuine-corpus filter is real, not vacuous) |
| Unique invocation IDs | 50 | 50 | ✓ |
| Unique bundle times (no ties) | 50 | implied by `ambiguous_order_ties: 0` | ✓ |
| Uniform project_id/name/adapter/version/dirs/selected-resources across all 50 | yes, single value each | implied by role-field check passing | ✓ |
| Disjoint `(0,1),(2,3),...` pairs | 25 | 25 | ✓ |
| Unused eligible bundles | 0 | 0 | ✓ |
| T0/Tn capture-ID overlap | none | implied | ✓ |
| Represented implementation classes | 10 (`impl-001,002,004,005,006,007,009,010,011,012`) | 10 | ✓ |
| Manifest self-hash (`manifest_sha256`) | recomputed, matches stored value | — | ✓ |
| Manifest file SHA-256 | `beccb9de1e2f1c9349db2eda62f187e4254c67b8fafe5f0bf85dfe9464b75321` | same value documented in freeze draft | ✓ |
| Fresh `build_manifest()` output vs. shipped file | byte-identical after normalization | — | ✓ reproducible |

No discrepancy was found between the shipped manifest, the production selector re-run
fresh, and an independent from-scratch reconstruction. This is a genuinely well-engineered,
reproducible corpus construction. **This is the strongest part of the submission.**

## 4. Findings by severity

### P0 — none found

No finding in this review invalidates causal isolation or the underlying corpus/selection
design. The event-selection rule is deterministic, ground-truth-blind, and independently
reproduced exactly. T0 equivalence and non-leakage of fixture/scenario/capture identifiers
into the model-facing render were independently verified by direct inspection of rendered
output, not by trusting the module's self-report.

### P1 — must be corrected before Stage-A freeze

**P1-1. Guardrail direction for justified abstention can veto a genuine, well-calibrated
positive finding.** (Section 11/6)

`durable_guardrails = unsupported_delta <= 0.10 and abstention_delta >= -0.10`
(`finalize_primary.py:167`), where `abstention_delta = durable_rate - reconstruction_rate`.
This blocks a "durable advantage" verdict whenever durable's justified-abstention rate is
*more than 0.10 lower* than reconstruction's. But the single most scientifically clean
signature of a real durability effect is exactly that pattern: reconstruction, facing
degraded evidence, correctly and more often abstains ("I don't have enough evidence"),
while durable, holding full evidence, answers confidently and correctly. I constructed
this scenario synthetically (durable 3/5 correct vs. reconstruction 0/5 correct — a raw
effect of **+0.60**, six times the material threshold — with reconstruction abstaining
4/5 times and durable never abstaining) and confirmed the finalizer collapses it to
`RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE` because `durable_guardrails_pass: False`.
No shipped test exercises the abstention-guardrail direction at all —
`test_guardrail_blocks_apparent_durable_advantage` only perturbs `unsupported_assertions`.
The prose in `FREEZE_CANDIDATE_DRAFT.md` ("must not... worsen justified-abstention
rate by more than 0.10") is directionally ambiguous for abstention (unlike for unsupported
assertions, where "worsen" unambiguously means "more"), and the code has picked the
direction that, empirically, would suppress the treatment's own best-case, most
scientifically legible signature. The check *is* symmetric (the mirror-image rule applies
to `reconstruction_guardrails`), so it does not bias the verdict toward one hypothesis over
the other — but it is conservative against **both** directions of a real, calibration-driven
effect, which is a different and equally serious problem for a study whose secondary
outcome explicitly exists to credit correct abstention under missing evidence.
**Smallest correction:** mirror RC1's inherited pattern exactly — upper-bound only on both
guardrail metrics (`abstention_delta <= 0.10` for `durable_guardrails`, `abstention_delta >= -0.10`
for `reconstruction_guardrails`, dropping the opposite-direction bound), so the guardrail
only fires when the *credited* arm's own abstention rate rises too much relative to the
other arm (evidence of gaming), never when it falls (evidence of the treatment working as
intended). This must be re-derived and re-tested, with the synthetic case above added as a
permanent regression test, before Stage-A freeze.

**P1-2. The finalizer never independently verifies model, prompt, or schema identity.**
(Section 12)

`grep -in "model" src/evidence_packets/rq2/finalize_primary.py` returns zero matches.
There is no `EXPECTED_MODEL` constant and no check that `requested_model_identifier`
(or any equivalent field) matches a frozen expected value — RC1's finalizer had exactly
this check (`EXPECTED_MODEL = "gemini-3.1-flash-lite"`; `if completion.get("requested_model_identifier")
!= EXPECTED_MODEL: errors.append(...)`) and RQ2's does not. Likewise, RQ2's finalizer never
recomputes a prompt or schema hash against a frozen constant (RC1's finalizer independently
hashed `OPENAI_SYSTEM_PROMPT`/`NEUTRAL_TASK`/the diagnostic JSON schema and compared them to
persisted `completion["hashes"]`); it only checks that a self-reported boolean
`same_renderer_schema` inside the manipulation record is `True`. `RESULT_FINALIZER_SPEC.md`
itself requires gating on "unexpected... model, prompt... renderer, schema" identity
(Validation gates, item 4) — the implementation does not do this independently; it trusts
flags produced by the same execution pipeline being audited. Concretely, a primary run that
silently used the wrong model, a stale prompt, or a drifted schema would pass finalization
undetected. Given the two-stage freeze proposes to hash-lock the finalizer at Stage A
specifically because it must be trustworthy *before* any instrument is qualified, this must
be fixed before that lock, not treated as a post-freeze patch. **Smallest correction:** add
an `EXPECTED_MODEL` (or a hash-pinned equivalent, set at Stage B once the qualified
instrument is known) constant and per-observation checks against frozen prompt/schema
hashes, mirroring RC1's `finalize_primary_study.py` pattern line-for-line.

**P1-3. Model-shopping is not sufficiently predeclared.** (Section 6)

`FREEZE_CANDIDATE_DRAFT.md` names `gemini-3.1-flash-lite` as the provisional instrument
and says a failed gate "stops Stage B with `RQ2_BLOCKED_BY_INSTRUMENT_FLOOR`" and that "a
different model may be qualified only through a documented, treatment-blind provider
selection step; it may not be chosen based on RQ2 arm results." This bars *treatment-arm*
based shopping but does **not** predeclare: (a) an allowed fallback model or list of
fallbacks; (b) a maximum number of candidate models; (c) a stopping rule; (d) whether the
same 25 frozen T0 competence-gate events may be reused across multiple candidate models'
gates. Item (d) is the acute risk: nothing in the draft forbids testing model A against the
25 T0 cases, and on failure testing model B against the *same* 25 cases, and so on — even
though each individual gate never touches reconstruction-arm data, repeatedly re-testing
different models against one fixed 25-item sample until one clears an arbitrary bar is
classic multiple-comparisons/overfitting risk, and it was not addressed. Per the task's own
standard, this is insufficiently specified and is a freeze blocker.
**Smallest correction:** predeclare (1) `gemini-3.1-flash-lite` as the sole first-choice
instrument; (2) at most one fallback, triggered only by a provider-level failure discovered
*before* the competence gate runs (unavailable/deprecated/cost-prohibitive — the same kind
of failure that justified RC1's own provider-substitution chain), never by failing the
competence gate itself; (3) if the competence gate fails outright, the predeclared action is
to stop and require a fresh, independently-reviewed Stage-A cycle — explicitly forbidding
reuse of the same 25-event competence sample for a second model without a new review.

**P1-4. The competence-gate thresholds are not reconciled against the only available prior
evidence, and that evidence suggests the gate is calibrated well above the instrument's
demonstrated ceiling.** (Section 6)

I cross-tabulated the 25 T0 events' implementation-class composition (`impl-001`×2,
`impl-002`×4, `impl-004`×3, `impl-005`×3, `impl-006`×2, `impl-007`×2, `impl-009`×2,
`impl-010`×1, `impl-011`×3, `impl-012`×3) against RC1's own independently-recomputed
per-scenario-class correctness rates for this exact model. Using RC1's conventional-arm
rates as a prior, expected competence-gate correctness is **~6.6/25 (26%)** against a
required **15/25 (60%)** — a 2.3× gap — and only 5 of the 10 represented classes ever
produced a single correct diagnosis in RC1's 5-repetition record (the gate requires 6
distinct classes correct on a fresh draw, which is stochastically harder than "ever solved
once in five tries"). This is not proof the gate will fail — these are different concrete
executions within the same scenario classes, and N=25 carries real sampling variance — but
it is a large, checkable gap between the threshold and the only available empirical prior,
and the freeze draft does not acknowledge or reason about it. Left unaddressed, this raises
two distinct risks the draft does not distinguish: the gate may simply block Stage B outright
(informative, if disclosed), or a marginal pass driven by unusually favorable sampling from
the two easy classes (`impl-004`, `impl-007`) could proceed to primary execution with a
misleadingly thin margin on the other 8 classes. **Required correction:** the freeze package
must explicitly present this expected-value analysis (or an equivalent one) and either
justify the threshold anyway or revise it with reasoning independent of RQ2 treatment
results — not silently proceed.

**P1-5. Generation parameters are referenced, not pinned.** (Section 14)

`FREEZE_CANDIDATE_DRAFT.md` refers to "the same bounded policy used by the qualified
adapter" and "the frozen bounded transient retry policy" without restating concrete values
(temperature, `max_output_tokens`, `timeout_seconds`, exact retry count, pricing basis) or
pinning them by hash inside the RQ2 document itself. RC1 had three different historical
provider configs (OpenAI gpt-5.4, gpt-5.4-nano, Gemini 3.1 Flash-Lite); "the qualified
adapter" is presumably the last of these, but this is inference, not a frozen citation.
**Correction:** Stage-A content should restate or hash-pin the exact generation parameters,
not reference them by allusion.

### P2 — important, does not block freeze

**P2-1. T0→Tn elapsed time is overwhelmingly near-instantaneous, not "later diagnosis."**
(Section 3)

I computed exact T0→Tn gaps for all 25 pairs directly from artifact timestamps: **24 of 25
pairs (96%) have a gap under 3 minutes** (min 29.8s, median 111s), and only **one** pair
spans a materially "later" interval (4.72 days, crossing the boundary between the original
2026-08-21 capture batch and later 2026-08-26 apparatus work). The formally narrowed
research question ("replaced by the next source-native dbt invocation") does not literally
claim anything about elapsed time, so this is not a P0 mismatch between claim and evidence —
but the broader motivating narrative in `DESIGN.md` and the evidence-durability matrix
("does the evidence still exist... when someone actually needs it," "retention, rotation,
and mutation behavior") evokes meaningfully-later diagnosis, which this corpus mostly does
not instantiate. What is actually being measured, in 24 of 25 pairs, is durability against
near-simultaneous overwrite by an unrelated concurrent/subsequent job sharing one target
path — a real and legitimate failure mode in shared infrastructure, but a narrower and
different claim than "evidence rotted by the time of a postmortem." **Required correction
before freeze (documentation only, not redesign):** the freeze package and eventual result
reporting must explicitly disclose the gap distribution and state the claim as "near-term
artifact-overwrite replacement," not "evidence durability over realistic diagnosis delay."
I classify this P2 rather than P1 because the formally frozen research question is already
narrowly and correctly worded and the finalizer spec does not require any language that
overclaims — but the surrounding documents currently do carry that risk, and the
manipulation-check record does not currently surface the gap magnitude as a required,
disclosed field.

**P2-2. `fixture_validation.py`'s two dbt fixtures intentionally use overlapping/rolling
pairs, inconsistent with `event_manifest.py`'s disjoint rule.** (Sections 2, 4)

`select_fixtures()` builds `dbt-replacement-01` from `(complete[0], complete[1])` and
`dbt-replacement-02` from `(complete[1], complete[2])` — `complete[1]` is both fixture-01's
Tn and fixture-02's T0. This is the exact rolling-window pseudoreplication
`ADVERSARIAL_REVIEW.md` already identifies and disclaims ("dbt-replacement-01.Tn is
dbt-replacement-02.T0... They establish implementation behavior, not an independent
sample"), and I confirm it is deliberate and walled off from the primary corpus (the
mechanically-generated `DBT_EVENT_MANIFEST.json` I independently reconstructed uses correct
disjoint pairing throughout — 0 capture overlap). The risk is purely one of future
confusion: two different, inconsistent dbt-pairing algorithms now live in the codebase for
superficially the same purpose. **Recommend:** a code comment in `fixture_validation.py`
stating explicitly that its rolling selection is validation-only and must never be reused
for corpus construction.

**P2-3. Same-reference-stack, temporally-clustered non-independence is real and slightly
understated.** (Section 4)

The design documents already and correctly disclose that all 25 events come from "one
reference stack" and are "not independent deployments or organizations." My gap-distribution
finding (P2-1) sharpens this: 24 of 25 events are not just architecturally non-independent
but temporally clustered within roughly a two-hour window of one continuous capture-generation
run. N=25 supports a within-corpus, within-session paired estimate for this one dbt project's
artifact-replacement behavior; it does not support inference to independent deployments,
independent time periods, or even independent *sessions* (there is essentially one session
plus one outlier pair). The existing "Limitations and scope" section is directionally
correct but should cite the concrete gap statistic rather than only the qualitative "one
reference stack" framing.

**P2-4. One currently-failing repository test touches a reviewed artifact.**
The repository terminology-confinement test
fails because the then-named design document (edited outside this review, on disk since before this review
began) uses a deprecated historical collector name when citing
`docs/research/current-state-and-gap-analysis.md`'s own historical terminology, and
the design document is not on that test's allowlist of historical/compatibility files. This is
unrelated to RQ2 causal validity — it is a terminology-hygiene test failure in a document
this review was asked to inspect, run here for completeness (`174 passed, 1 failed` on the
full `tests/unit` suite). Not fixed here per this review's read-only mandate; flagged for
whoever owns `DESIGN.md` or the terminology allowlist to resolve.

### P3 — minor

- Several new/modified files (`ADVERSARIAL_REVIEW.md`, `AIRFLOW_RETENTION_VALIDATION.md`,
  `EVIDENCE_DURABILITY_MATRIX.md`, `FREEZE_CANDIDATE_DRAFT.md`,
  `RESULT_FINALIZER_SPEC.md`, `src/evidence_packets/rq2/__init__.py`) trigger cosmetic
  `git diff --check` warnings (trailing whitespace from Markdown hard-line-breaks, missing
  final newline) — the same harmless pattern already present in RC1's committed corpus.
  Not blocking.
- `test_nonprimary_qualification_artifacts_are_not_consumed` places its "excluded" fixture
  outside the finalizer's glob root entirely (`run/qualification/...` vs. the searched
  `run/observations/*/completion.json`), so it does not actually exercise a case where a
  qualification artifact sits *inside* the observations tree under a different naming
  pattern. Weak but not incorrect; a slightly stronger regression test would help.
- Result rounding/formatting conventions for the eventual `RQ2_PRIMARY_RESULT.md` are not
  explicitly pinned (RC1's finalizer used fixed 3-decimal formatting; RQ2's markdown
  renderer matches this by inspection, but it is not stated as a frozen requirement).

## 5. Competence-gate assessment

The 15/25-plus-6/10-class joint rule is a reasonable *shape* — it protects against both a
low-ceiling instrument and an instrument whose competence is concentrated in only one or two
easy classes, and it is applied once, treatment-blind, to all 25 T0 inputs rather than
filtering individual events (correctly avoiding conditioning on the primary outcome's own
prerequisite). Its *calibration*, however, is unreconciled with the only available prior
(RC1's own record for this exact model), which points to an expected score roughly 2.3×
below the required bar (P1-4). This must be addressed before freeze, either by justifying
the threshold explicitly or by presenting the expected-value analysis so a freeze reviewer
can decide with full information — not by silently running the gate and letting the chips
fall.

## 6. Model-shopping assessment

See P1-3. The single-fallback/no-reuse correction is small and does not require redesigning
the experiment; it does require an explicit addition to the freeze draft before Stage-A
freeze, because Stage A is specifically the point at which this must be locked before any
competence result exists.

## 7. Causal-isolation assessment

Sound at the corpus/selection/blinding level (independently confirmed: deterministic,
reproducible, treatment-blind selector; no ground-truth or scenario-label leakage into
rendered diagnostic input; T0 equivalence verified for the durable arm). Narrower than its
surrounding narrative implies at the mechanism level (P2-1): what is causally isolated and
tested is artifact-replacement-by-next-invocation with a near-instantaneous elapsed time in
96% of pairs, not evidence rot over a realistic diagnosis delay. This is a legitimate scope
limitation, not a fatal flaw, provided it is stated as such.

## 8. Independence/pseudoreplication assessment

25 disjoint pairs, 50 unique captures, 50 unique invocation IDs — mechanically independent
in the narrow sense of "no shared capture or invocation across events." Not independent in
the scientific sense of 25 separate systems, deployments, or time periods: all draw from one
dbt project, one reference stack, and (for 24 of 25 pairs) one ~2-hour capture-generation
session. **N=25 supports a within-corpus, within-session paired estimate of this reference
stack's dbt-bundle-replacement behavior. It does not support a claim about independent
production systems, independent time periods, or a generalizable "durability" effect size.**
This scope is already substantially disclosed in `ADVERSARIAL_REVIEW.md` and the freeze
draft's Limitations section; P2-1/P2-3 ask that it be sharpened with the concrete gap
statistic rather than left at the qualitative "one reference stack" framing.

## 9. Finalizer/specification comparison

`finalize_primary.py` correctly implements: exclusion of the SQL case from the primary
estimate (independently confirmed via direct test and by reading the pooling logic — SQL
observations are only accepted as an optional `sql_case_observations` argument, never merged
into `by_pair`/`differences`), missing/duplicate-pair rejection, duplicate-manifest-capture
rejection, the exact ±0.10-with-net-three-pairs materiality boundary (independently
confirmed via synthetic 0.08-vs-0.12 test), a correct and independently-verified exact
two-sided binomial/McNemar calculation that is explicitly *not* wired to the verdict
(`exact_test_is_verdict_gate: False`), observation-tree hashing before/after with a hard
failure on mismatch, and refusal to overwrite an existing `results/` directory. It does
**not** implement independent model/prompt/schema-hash verification (P1-2) and its
abstention-guardrail direction is unvalidated by any test and demonstrably vetoes a strong,
plausible true-positive case (P1-1). These are implementation gaps relative to both the
finalizer's own spec and to RC1's precedent, not spec-vs-prose contradictions elsewhere in
the document.

## 10. Materiality/statistical assessment

The freeze draft already states, unprompted, that N=25 produces 0.04 increments and that the
practical threshold is a net three-pair difference (0.12) — I independently confirmed this
via the shipped test (`0.08` → no advantage, `0.12` → advantage) and by hand-deriving
`3/25 - 2/25 = 0.04`-increment arithmetic. Carrying ±0.10 forward from RC1 is defensible for
continuity and was fixed before any RQ2 data existed; this reviewer found no evidence it was
tuned to an anticipated result. The exact binomial/McNemar formula was independently
hand-verified for seven discordant-pair splits (including the classic 5-0 → 0.0625 and a
10/2 split → 0.0386) and is mathematically standard; it is explicitly descriptive
(`exact_test_is_verdict_gate: False`) and the markdown renderer labels it as such.

## 11. SQL case-study assessment

`UNIT01-AUDITED-DRIFT-v1` is historically grounded (the RC1 reconciliation audit),
mechanically restricted to exactly one event (frozen ordinal selection by first `impl-010`
in plan order; a duplicate ordinal is defined to block construction), and structurally
walled off from the primary N: `analyze()` accepts `sql_case_observations` as a fully
separate optional argument that never enters `by_pair`/`differences`/`pair_counts`, and its
result carries `"included_in_primary": False` and an explicit
`"BOUNDED_DESCRIPTIVE_CASE_NOT_REPLICATED_PRIMARY_EVIDENCE"` interpretation string. The
shipped `test_sql_case_is_separate_from_primary` confirms this at the unit level, and I
independently confirmed no code path merges it. No implementation path was found that could
accidentally pool it into the dbt result.

## 12. Scope of inference

If frozen and executed exactly as currently drafted (after the P1 corrections above), a
result would support a claim of the form: *within this one dbt/Airflow/PostgreSQL reference
stack, for this one project's `target/` directory, durably capturing the dbt manifest and
run-results bundle at execution time changes gemini-3.1-flash-lite's paired diagnostic
correctness by [X], relative to reconstruction after the bundle was overwritten by the next
source-native dbt invocation (median ~111 seconds later in this corpus)* — plus one
separately reported, non-generalizable descriptive case about a documented source-file
drift incident. It would not support a general claim about evidence durability, retention
windows, realistic investigation delay, other evidence classes (Airflow, PostgreSQL,
external references — all correctly excluded already), or any other model/instrument.

## 13. Freeze recommendation

Do not freeze as currently drafted. The underlying corpus, selection rule, and causal
isolation are sound and independently verified — this is not a design that needs to be
rebuilt. Five corrections (P1-1 through P1-5) are required before Stage-A freeze, all of
which are small, precisely scoped, and do not touch event selection, T0/Tn construction, or
the SQL case-study boundary. P2 items should be addressed as documentation corrections
(disclosure of the gap-time distribution and sharpened independence-scope language) alongside
the P1 fixes, since Stage-A freeze is explicitly the last point before instrument
qualification begins.
