# RQ2 independent closure review

Status: **CLOSURE REVIEW — RQ2 NOT FROZEN — NO QUALIFICATION/PILOT/PRIMARY EXECUTION
AUTHORIZED BY THIS DOCUMENT**
Reviewer stance: independent, read-only, adversarial-verification. No LLM inference was
executed. No model was qualified. RC1 was not modified. RQ2 scientific semantics were not
modified. This is a follow-up to `INDEPENDENT_REVIEW.md`
(verdict: `RQ2_INDEPENDENT_REVIEW_REQUIRES_CORRECTION_BEFORE_FREEZE`), addressing whether
Codex's remediation closed that review's five P1 findings and one P2 timing-disclosure
finding, after the RQ2 namespace migration from `research/rq1/...` to `research/rq2/...`.
Date: 2026-08-27

## 1. Review scope

Read: `research/rq2/{README,DESIGN,EVIDENCE_DURABILITY_MATRIX,AIRFLOW_RETENTION_VALIDATION,
ADVERSARIAL_REVIEW,INDEPENDENT_REVIEW,FREEZE_CANDIDATE_DRAFT,RESULT_FINALIZER_SPEC}.md`,
`research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json`,
`research/rq2/fixture_validation/{SUMMARY.md,*.json}`,
`src/evidence_packets/rq2/{event_manifest,fixture_validation,finalize_primary}.py`, all
three RQ2 test modules, RC1's frozen `gemini_primary_study.integrity()` function and its
closure record, and RC1's primary result JSON. Independent checks performed (all
reproduced live in this session, not taken on trust from prior documents):

- Ran all 38 RQ2 unit tests, the full 185-test `tests/unit` suite, `ruff check .`
  (repo-wide and RQ2-scoped), and `git diff --check` (via `git add -N` + `git reset` on the
  untracked RQ2 tree, then restored the pre-existing staged rename exactly — see §12).
- Independently reconstructed my own synthetic P1-1 failure case (durable 3/5 correct vs.
  reconstruction 0/5, reconstruction abstaining 4/5, durable never abstaining) directly
  against `analyze()`, plus its mirror image, without relying on the shipped regression
  tests.
- Recomputed the event manifest's file SHA-256 and internal `manifest_sha256` from the raw
  file and compared to the values cited in the freeze draft and this review's brief.
- Called `event_manifest.build_manifest()` fresh and compared its JSON-normalized output to
  the shipped `DBT_EVENT_MANIFEST.json` byte-for-byte.
- Computed the current SHA-256 of `finalize_primary.py` and compared to the cited value.
- Grepped the full repository for stale `research/rq1/RC2_DESIGN.md` / old-namespace
  references and for contradictory model-fallback language.
- Re-ran RC1's live `integrity()` function fresh in this session and compared to the
  historical `RC1_CLOSURE_RECORD.json`.
- Delegated, and independently reviewed the output of, a targeted re-derivation of the
  P1-4 competence-gate expected-value calculation (RC1 conventional-arm rates weighted by
  the manifest's T0 class composition) and a repo-wide search confirming no RQ2
  qualification data exists anywhere.
- Grepped `finalize_primary.py` against every validation-gate item in
  `RESULT_FINALIZER_SPEC.md` and every "Required section" of its Markdown contract.

## 2. P1-1 — guardrail semantics: **CLOSED**

`durable_guardrails = unsupported_delta <= 0.10 and abstention_delta <= 0.10`;
`reconstruction_guardrails = unsupported_delta >= -0.10 and abstention_delta >= -0.10`
(`finalize_primary.py:215-216`). This is structurally identical to RC1's precedent
(`packet_guardrails = unsupported_difference <= 0.10 and abstention_difference <= 0.10`,
`finalize_primary_study.py:124`) — upper-bound-only on both metrics, symmetric between
arms.

I reproduced my original synthetic failure case directly against `analyze()` (not the
shipped test, an independent construction): durable 3/5 correct, reconstruction 0/5
correct, reconstruction abstaining 4/5, durable never abstaining. Result:
`durable_minus_reconstruction_correctness = 0.6`,
`justified_abstention_durable_minus_reconstruction = -0.8`,
`durable_guardrails_pass = True`,
`verdict = RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE`. The finalizer no longer
vetoes this case. The mirror image (reconstruction wins, durable abstains heavily) produces
`RQ2_PRIMARY_COMPLETE_FAVORS_RECONSTRUCTION` with `reconstruction_guardrails_pass = True`,
confirming symmetry in both directions. The shipped regression suite
(`test_abstention_heavy_degraded_arm_does_not_veto_durable_advantage`,
`test_mirror_abstention_case_does_not_veto_reconstruction_advantage`,
`test_abstention_guardrail_vetoes_only_credited_arm_worsening`) covers the same ground and
passes. The "credited-arm-worsening" gaming check (abstention rising in the arm being
*credited*) still fires correctly — confirmed by the third test above, which keeps the
veto when durable's own abstention rate rises relative to reconstruction's.

## 3. P1-2 — instrument identity: **CLOSED**, with one adjacent spec/implementation gap (§10, new P2)

`_instrument_hash()` requires a self-hashed `INSTRUMENT_CONTRACT.json` carrying provider,
requested/returned model identity, API surface, renderer/grader/adapter identity, and a
`hashes` dict (system prompt, task prompt, structured-output schema, renderer, grader,
adapter config). `_observation_identity_errors()` checks every one of those fields
per-observation against the frozen contract, failing closed on any mismatch or missing
field. `analyze()` additionally cross-checks execution-level provider, requested model, API
surface, and `provider_configuration` against the contract. This covers, per-observation:
provider, requested model, returned model version, API surface, system/task prompt
identity (via hash), schema identity (via hash), renderer identity, grader identity,
diagnostic adapter identity, and (at the execution level) generation configuration. Tests
parametrize wrong-model, mixed-model, wrong-prompt-hash, wrong-schema-hash, and
missing-identity-field cases, plus a dedicated "correct contract passes" test — all pass.

One caveat, not a defect in the identity mechanism itself: this is a **self-hashed**
contract. It is deterministic (any tamper to a persisted field changes the comparison
outcome) and tamper-evident against *accidental* drift or a stale/wrong value being
recorded, which is what the P1-2 finding was actually about (RQ2's finalizer previously had
*no* independent check at all). It cannot detect a case where the actual provider API call
used different parameters than what was faithfully self-reported into the contract — no
purely file-based finalizer can, without an external, independently-logged API transcript.
This is an inherent property of hash-pinned self-attestation, not a regression, and is
adequate for the intended experiment's threat model (accidental drift/wrong-instrument
execution), which is what P1-2 was raised against.

## 4. P1-3 — model-shopping: **CLOSED**

`FREEZE_CANDIDATE_DRAFT.md` (lines 146-150) now states model selection is "closed and
bounded: `gemini-3.1-flash-lite` is the sole candidate and there is no fallback," that "the
25 T0 inputs may be used for exactly one competence gate," and that any provider failure or
gate failure "requires a new independently reviewed Stage-A cycle." This is stricter than
my original required correction (which proposed permitting exactly one narrowly-triggered
fallback); the remediation removed fallback entirely rather than bounding it, which is a
valid and even more conservative closure. A repository-wide grep found no contradictory
fallback/alternate-model language anywhere in `research/rq2/*.md` outside my own prior
review's description of the original problem, and no RQ2 qualification code or data exists
anywhere in the repository (`src/evidence_packets/rq2/` contains only manifest, fixture
validation, and finalizer modules — no qualification harness). There is no code path that
could re-run the gate, swap providers, or change the threshold after seeing results,
because no such code exists yet, and the freeze draft's prose leaves no ambiguity about
what would be permitted when it is written.

## 5. P1-4 — competence gate: **CLOSED**

The gate is now 10/25 correct (40%) across at least 4 of the 10 represented classes. I
independently re-derived the cited "~6.6/25 (26%)" expected-value figure via a dedicated
sub-review: weighting RC1's own conventional-arm per-class correctness rates for
`gemini-3.1-flash-lite` by the manifest's T0 class composition (impl-001×2, impl-002×4,
impl-004×3, impl-005×3, impl-006×2, impl-007×2, impl-009×2, impl-010×1, impl-011×3,
impl-012×3) reproduces exactly 6.6/25 = 26.4%. "5/10 represented classes had any RC1
success" is confirmed under the conventional-arm reading the sentence is scoped to
(impl-001, 002, 004, 006, 007); using either arm gives 6/10 (impl-005 succeeds via the
packet arm) — the document's own scoping to "conventional-arm class rates" makes 5/10
internally consistent, but the surrounding prose is not perfectly unambiguous about which
arm is meant. This is a P3 wording nit, not a numerical error.

40% against a 26% prior is a materially different, and now defensible, margin — roughly
1.5× the demonstrated ceiling rather than the old proposal's 2.3×. No RQ2 qualification
data exists anywhere in the repository (confirmed by direct search), so the threshold is
genuinely derived from RC1's pre-existing, treatment-blind prior, not reverse-engineered
from an actual RQ2 draw. The 4-of-10-class requirement is not cosmetic: the three largest
strata (impl-002×4, impl-011×3, impl-012×3, or impl-004×3) cannot alone supply 10 correct
diagnoses without spanning at least 4 classes, and the two classes with a perfect RC1 prior
(impl-004, impl-007) together supply only 5 of the 25 T0 events, so passing on those alone
is structurally impossible. All 25 events remain in the primary plan regardless of
individual T0 competence-gate performance (no event-level filtering), which is correctly
stated and avoids conditioning on the primary outcome's own prerequisite.

## 6. P1-5 — pinned parameters: **CLOSED**

`FREEZE_CANDIDATE_DRAFT.md` §"Exact instrument configuration to pin at Stage B" now states
concrete values in the Stage-A document itself: `temperature=1.0`, `top_p=0.95`,
`top_k=64`, `max_output_tokens=2000`, JSON response mode plus a frozen schema hash, 180s
timeout, 2s arm-neutral pacing, at most one retry after 1s restricted to transport failure
or HTTP 408/429/500/502/503/504, no chat/session/previous-response-ID/cached-content/tools
(stateless one-shot, explicitly stated), provider-reported token accounting, and "the
official active price schedule captured with source/effective date." Rounding conventions
are pinned in `RESULT_FINALIZER_SPEC.md` (3 decimals for rates/effects, 6 for exact
p-values, 4 for USD). A repository-wide grep for "use adapter defaults," "existing policy,"
and "qualified configuration" returned zero matches in `research/rq2/`. The A/B/C
categorization (research-semantics vs. provider-binding vs. operational-metadata) is
explicit and consistently applied; the concrete numeric values live in the Stage-A document
and only genuinely unknowable-before-the-call items (returned model version, response IDs,
the randomized order draw) are deferred to Stage B.

## 7. Timing/scope disclosure: **CLOSED at the data/JSON level; incomplete at the Markdown level (new P2, §10)**

I independently recomputed the manifest's `temporal_scope` values from the file itself:
minimum 29.820765s, median 110.711816s, maximum 408196.276879s (4.72 days), 24/25 events
under 180s, two capture batches (2026-08-21 and 2026-08-26), one cross-batch event — all
match the figures cited in the freeze draft and this review's brief exactly, and are
covered by a passing regression test
(`test_current_corpus_produces_25_disjoint_events_from_50_bundles`) that asserts the exact
dict. `FREEZE_CANDIDATE_DRAFT.md`'s Limitations section states this distribution and
explicitly narrows the claim to "near-term overwrite, not realistic postmortem delay." The
narrowed research question itself never claims elapsed time. This closes the substance of
the original P2-1 finding at the design-document level.

However, the finalizer's **Markdown** output (`results/RQ2_PRIMARY_RESULT.md`, the
human-facing artifact) does not currently render a "Limitations and scope" section at all,
so the gap distribution — while present in the JSON's `execution_validation.temporal_scope`
field — would not appear in the primary human-readable report if the finalizer ran today.
See §10 for the full extent of this gap and its severity assessment.

## 8. Namespace-migration validity

No canonical RQ2 design/review/freeze artifact remains under `research/rq1/`. The only
references to "RQ2"/"RC2" left under `research/rq1/` are prose mentions inside
`RC1_CONCLUSION.md` (a corrected forward-citation, see below) and `REVIEW_RESPONSE_V01.md`
(historical review prose, not a canonical RQ2 artifact). RQ1 source captures remain in
place and untouched at `research/rq1/study/runs/`.

`research/rq1/RC1_CONCLUSION.md`'s only change is one line: the forward-reference to RC2's
design document was updated from `research/rq1/RC2_DESIGN.md` to `research/rq2/DESIGN.md`
(and "RC2" to "RQ2" in prose). This is a citation-path correction, not a scientific edit —
confirmed by direct diff. RC1's own live `integrity()` re-run (§11) is unaffected and
passes exactly as before.

Manifest identity is unchanged: the event-manifest file SHA-256
(`3460543527ecb2e47afe2cf8ad3e9f62e932ca499467e17243fc193498fdc0fc`) and internal canonical
self-hash (`sha256:64e225733987227bcb379150c37edca6c05c43be5ae2e94e842fb0adb67a8f9d`) were
both independently recomputed from the shipped file in this session and match exactly.
Event membership, pairing, and selection semantics are unchanged (see §9).

`finalize_primary.py`'s SHA-256 (`d982084317c48e933d0dd296f0529c4feb764cc919acb0703cfe370ed4e49850`)
was independently recomputed and matches the value cited in both `FREEZE_CANDIDATE_DRAFT.md`
and `RESULT_FINALIZER_SPEC.md`. The file's hash changing is explained by two conflated but
both-legitimate causes: (1) the module hardcodes canonical paths
(`ROOT / "research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json"`, etc.) that changed under
the namespace migration, and (2) the same file also carries the substantive P1-1/P1-2
remediations (guardrail formula, instrument-identity checks) reviewed above. Both are
legitimate, intentional content changes — not evidence of undisclosed scientific drift —
and the file's actual guardrail/identity/materiality/SQL-separation logic was independently
re-verified against its own spec and against direct execution in this session (§2-6, §10),
not merely trusted because the hash matched a citation.

## 9. Event-corpus integrity (narrow recheck)

All previously-reviewed invariants independently reconfirmed this session via live test
execution and direct recomputation, not by re-reading prior review prose:

| Invariant | Result |
|---|---|
| Eligible complete bundles | 50 (test-asserted, passing) |
| Disjoint events | 25 (test-asserted, passing) |
| Unique source captures | 50 (test-asserted, passing) |
| Unique invocation IDs | 50 (test-asserted, passing) |
| Ambiguous ordering ties | 0 (test-asserted, passing) |
| Unused eligible bundles | 0 (test-asserted, passing) |
| Represented implementation classes | 10 (test-asserted, passing) |
| Deterministic byte-identical regeneration | Confirmed live: `build_manifest()` re-run in this session, JSON-normalized, equals the shipped `DBT_EVENT_MANIFEST.json` exactly |
| Event manifest file/self hash | Both independently recomputed and matched (§8) |

Event membership is unchanged by the addition of timing metadata: the manifest's pairing
logic (`select_disjoint`) is untouched by the migration and produces the same 25 pairs from
the same 50 candidates as before; the `temporal_scope` block is purely additive descriptive
metadata computed from the same `bundle_time` values already used for pairing, not a
selection input.

## 10. Stage-A boundary assessment and finalizer/spec agreement

**Stage-A boundary:** `FREEZE_CANDIDATE_DRAFT.md`'s explicit A/B/C categorization (research
question through finalizer in A; returned model version, response IDs, and randomized
order draw in B; usage/cost reporting in C) is sound and matches the task's own list of
what Stage A must fix. The randomization seed is generated "before provider qualification"
(i.e., before any RQ2 data exists) per the Order/Isolation section, so it cannot be tuned
post-hoc even though it is technically bound at the Stage-B step. I found no code path or
procedural ambiguity that would let anything scientifically meaningful — event membership,
degradation rule, competence-gate threshold, guardrail formula, materiality threshold,
grader, renderer, or exclusion rule — change after qualification without a new Stage-A
review. This is a genuinely closed boundary.

**Finalizer/spec agreement — one new, non-blocking gap found:** Comparing
`finalize_primary.py` line-by-line against `RESULT_FINALIZER_SPEC.md`'s "Validation gates"
and "Required sections":

- Guardrails, instrument identity (with the caveat in §3), contamination/duplicate
  rejection, exact materiality rule, terminal-failure handling, and
  immutable-output/tree-hash behavior all match the spec and were independently verified
  by direct code reading and live test execution.
- **Gap:** `RESULT_FINALIZER_SPEC.md`'s validation gate 4 lists "pricing identity" among
  the fields that must cause a hard failure on mismatch. `finalize_primary.py` never
  checks any pricing-basis identity — it only aggregates `provider_cost_usd` as a
  descriptive summary. This is consistent with `FREEZE_CANDIDATE_DRAFT.md`'s own Category-C
  framing ("Category C is recorded and reported but cannot change treatment content,
  inclusion, grades, or verdict logic"), so the implementation follows the freeze draft's
  intent rather than the spec's literal gate-4 wording — but the two documents currently
  disagree with each other on this one point, and neither was corrected to match.
- **Gap:** `RESULT_FINALIZER_SPEC.md`'s "Required sections" for the Markdown output list
  eight sections (Completeness, Manipulation, Frozen primary result, Bounded SQL case
  study, Secondary outcomes, Operational, Exploratory, Limitations and scope — the last
  explicitly requiring the T0-to-Tn gap distribution). The current `_markdown()`
  implementation renders only a partial version of sections 1, 3, and 5, and omits
  sections 2 (per-pair manipulation hashes), 6 (Operational/cost), 7 (Exploratory label),
  and 8 (Limitations and scope, including the gap-distribution disclosure) entirely. The
  JSON output does carry the equivalent machine-readable data (including
  `execution_validation.temporal_scope`), so no information is lost at the JSON level, and
  none of this affects the correctness of the computed verdict, guardrails, or materiality
  logic — but the human-readable report that a reader would actually consult would not
  currently carry the P2-1 timing disclosure this review's predecessor required, nor the
  cost/operational breakdown the spec mandates.

**Severity:** Both gaps are classified **P2 — nonblocking, must be closed before the
finalizer's hash is treated as Stage-A-frozen.** Neither touches event selection, the
guardrail/materiality/verdict computation, or instrument-identity validation, and both are
small, mechanical additions to `_markdown()` (and either extending the pricing check or
correcting the spec's gate-4 wording to match the freeze draft's Category-C framing) rather
than redesign. They are flagged as remaining work, not as blockers to the corpus/selection/
causal-isolation conclusions in §2-9, but they should be closed — and the finalizer
re-hashed — before Stage A is formally locked, since Stage A explicitly includes hash-locking
the finalizer as one of its frozen components and a reader relying on the Markdown alone
today would not see the disclosure this remediation round was supposed to guarantee.

## 11. RC1 integrity

Re-ran RC1's own `integrity()` function live in this session (not from a cached prior
result): `attested_components_matching: 25/25`, `semantic_drift: false`,
`unit_01_sql_matches_frozen_commit: true`, `scenario_classes: 12`, `planned_pairs: 60`,
`planned_requests: 120`, `unique_pair_ids: 60`, `study_plan_sha256` matches the frozen
value, `passed: true`. `research/rq1/primary/.../results/PRIMARY_RESULT.json`'s
observation-tree `before_sha256`/`after_sha256` both independently confirmed as
`sha256:45e7d7b90fc1c2c86e911be38e468a4b6304732ed1c65384ef9cca3c4e264447`, matching
`RC1_CLOSURE_RECORD.json` exactly and matching the value cited for this review.

Two of the three RC1 hash values given to this review as "reported invariants" — the
"RQ1 source-capture tree" hash `cf18f8f992650bd237517e2c7dbe1d5d0da5110ce7bfaba1532db8783657539f`
and the "primary observation aggregate" hash
`33949134f15be05b3ac33031af35eac8811c7f758a089921a8f7fc32b37e45e0` — **could not be located
anywhere in the repository** (full-repository grep, including binary/pyc files, found zero
matches for either), and no script or record in `research/rq1/` or `src/evidence_packets/rq1/`
computes a quantity under either name. RC1's actual integrity apparatus (`integrity()` plus
the finalizer's before/after observation-tree hash) produces exactly one canonical tree
hash, which is the third value above and which does match. I am reporting this rather than
silently confirming the other two, since I could not independently verify them and do not
want to represent an unverified claim as reconfirmed; it does not weaken the RC1 integrity
conclusion, which rests on the independently re-executed `integrity()` call and the
matching, independently-recomputed tree hash, not on the two unlocated values.

## 12. Tests/checks run

- `pytest tests/unit/test_rq2_event_manifest.py tests/unit/test_rq2_fixture_validation.py tests/unit/test_rq2_primary_finalizer.py -v` — 38/38 passed.
- `pytest tests/unit -q` (full suite) — 185/185 passed, including the terminology-confinement
  test that failed (`174 passed, 1 failed`) at the time of the prior independent review —
  now passing after the namespace migration corrected `DESIGN.md`'s citation.
- `ruff check .` — 16 pre-existing errors, all in `src/evidence_packets/rq1/` (import
  ordering), none in any RQ2 path; `ruff check` scoped to only the RQ2 files: all clean.
- `git diff --check` (via `git add -N` on the untracked RQ2 tree, then `git reset`) —
  only cosmetic trailing-whitespace/missing-final-newline warnings, the same pattern
  already present in RC1's committed corpus; not blocking. **Note:** the `git reset` step
  incidentally unstaged the pre-existing staged rename
  (`research/rq1/RC2_DESIGN.md` → `research/rq2/DESIGN.md`); this was detected and the
  original staged state was restored exactly (`git add research/rq1/RC2_DESIGN.md
  research/rq2/DESIGN.md`) before concluding this review. No file content was affected at
  any point; only the git index or staging state was transiently different.
- Deterministic manifest regeneration: `build_manifest()` re-run live, JSON-normalized,
  compared byte-for-byte to the shipped file — identical.
- Stale old-path scan: zero references to `research/rq1/RC2_DESIGN.md` or any RQ2 canonical
  content still living under `research/rq1/` outside of two expected prose mentions.
- RC1 `integrity()` re-run live — passed, matches historical closure record.

## 13. New findings introduced by this closure pass

- **P2 (new).** `finalize_primary.py`'s Markdown renderer implements only a partial subset
  of `RESULT_FINALIZER_SPEC.md`'s eight required sections, omitting Manipulation,
  Operational, Exploratory, and Limitations/scope (including the gap-distribution
  disclosure) entirely from the human-readable report, even though the JSON output carries
  the equivalent data. See §10.
- **P2 (new).** `RESULT_FINALIZER_SPEC.md` gate 4 and `FREEZE_CANDIDATE_DRAFT.md`'s
  Category-C framing disagree about whether pricing-basis identity is verdict-gating;
  the implementation follows the freeze draft (non-gating), leaving the spec's literal
  text uncorrected. See §10.
- **P3 (new).** The "5/10 represented classes had any RC1 success" sentence in
  `FREEZE_CANDIDATE_DRAFT.md` is scoped to the conventional arm but is not unambiguously
  worded as such; a reader could misread it as "either arm" (which would give 6/10). See §5.
- **P3 (carried, unresolved from prior review).** `test_nonprimary_qualification_artifacts_are_not_consumed`
  still places its excluded fixture outside the finalizer's actual glob root rather than
  inside the observations tree under a foreign naming pattern — unchanged from the prior
  review's P3 note, still weak but not incorrect.

No P0 or new P1 finding was identified. All five originally-identified P1 findings are
independently confirmed CLOSED.

## 14. Freeze recommendation

The five original P1 findings are independently verified closed, each by direct
reproduction rather than by trusting the remediation's own description: the guardrail
formula was tested against my original synthetic failure case and its mirror; the
instrument-identity mechanism was read against the full required checklist and its test
parametrization; the model-shopping rule was confirmed unambiguous by both prose reading
and a repository-wide search for contradictory language and for any actual qualification
code/data; the competence-gate arithmetic was independently re-derived and matched exactly;
and the parameter-pinning language was checked against the specific vague phrasings the
original finding named. The event corpus, selection rule, and causal-isolation properties
that were already sound before this remediation round remain sound and were independently
reconfirmed via live test execution and byte-for-byte regeneration, not assumed unchanged.
The namespace migration is administrative only; RC1 was not altered scientifically (one
citation-path edit); RQ2 event membership, pairing, and manifest identity are unchanged.

Two new P2 findings were introduced by this closure pass, both in the finalizer's Markdown
output layer, both non-blocking to the corpus/guardrail/identity/gate conclusions above, and
both small and mechanical to close. Given that Stage A explicitly includes hash-locking the
finalizer as one of its frozen components, and that one of the two gaps directly concerns
whether the P2-1 timing-disclosure requirement actually reaches the human-readable report
(not just the JSON), I recommend these be closed before the finalizer's hash is treated as
the Stage-A-frozen version — but they do not, on their own, invalidate the freeze
readiness of the corpus, selection, causal-isolation, guardrail, identity, model-selection,
or competence-gate components reviewed above.
