# Evidence Packets Phase I — Synthesis

Status: **FROZEN PHASE I SYNTHESIS — AUTHORITATIVE RESEARCH CONCLUSION**

Scope: this document synthesizes RQ1 (`research/rq1/`) and RQ2 (`research/rq2/`) — the two
frozen, independently reviewed, primary-executed research questions that together
constitute Evidence Packets Phase I. It does not modify any RQ1 or RQ2 apparatus, result,
or review artifact, does not begin RQ3, and is not a public-facing page. All figures below
are reproduced from the frozen primary-result artifacts cited inline and were independently
re-verified against those artifacts (not assumed from any prompt) while writing this draft.

Author's note on claim-strength labels used throughout: **Observed** = a number or fact
read directly from a frozen result artifact. **Supported interpretation** = a claim that
follows from the observed data under the prespecified analysis plan. **Architectural
implication** = a reasonable inference about system design that the data suggests but does
not directly test. **Not established** = explicitly not something Phase I demonstrates.

---

## Executive conclusion

Phase I asked a single motivating question in two independently frozen, sequential parts:
does the way operational evidence is *represented* to a diagnostic agent matter, and does
*whether that evidence survives* to diagnosis time matter? RQ1 answered the first question
with a clear, unambiguous null result: transforming otherwise-identical evidence into a
structured Evidence Packet representation did not move diagnostic correctness (60 matched
pairs; conventional 13/60 vs. packet 12/60; observed difference −0.017, roughly one-sixth of
the ±0.10 threshold RQ1 itself set). RQ2 answered the second question differently: durably
capturing evidence at execution time, versus reconstructing it minutes-to-days later from
the same operational sources after realistic mutation, produced an observed +0.120 paired
correctness advantage for durable capture (8/25 vs. 5/25), which cleared RQ2's own
prespecified +0.10 materiality threshold and passed its guardrails — the apparatus's frozen
verdict is `RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE`.

That contrast is real, but it is narrower and more fragile than a first reading suggests.
RQ2's result rests on only 9 discordant pairs out of 25 (6 favoring durable capture, 3
favoring reconstruction); the observed 6-versus-3 split is entirely compatible with chance
under the null on the exact descriptive test (two-sided p = 0.507812). More pointedly: given
RQ2's 25-pair design, the observed +0.120 is *the smallest possible nonzero value* that
could ever have cleared the +0.10 threshold at all (differences are quantized in 1/25 = 0.04
steps; a net margin of two pairs gives 0.08, which fails; a net margin of three gives 0.12,
which passes). RQ2's result sits exactly on that knife-edge: one pair flipping either
direction would have changed the frozen verdict to
`RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE`. RQ2's design also did not hold
representation format constant between its two arms — the durable condition is diagnosed in
packet format, the reconstruction condition in conventional format, by design — so this
result is best read as a **preservation-centered comparison**, not an experiment that
cleanly isolated a pure preservation effect from representation; that qualification is
examined in full below rather than deferred to the end of this document. A secondary finding
is less fragile and, in the author's judgment, at least as noteworthy: durable capture
produced markedly fewer unsupported assertions than reconstruction (0.720 vs. 1.320 per
response) while consuming essentially identical input-token volume in both arms (8,204,048
vs. 8,203,837 total input tokens) — meaning the durable arm did not win by being handed
simply more evidence.

The most defensible summary of what survived Phase I is this: **representation alone,
holding evidence equivalent, is not where the value of Evidence Packets was found; whether
evidence still exists intact at diagnosis time is a more promising candidate axis, with an
observed advantage for durable capture that is directionally consistent, materially sized
by the prespecified rule, but statistically thin and demonstrated only over short
reconstruction intervals (24 of 25 events under three minutes).** Phase I does not
establish that Evidence Packets generally improve diagnosis, does not establish long-term
archival durability value, and does not establish a causal mechanism for the RQ2 effect. It
does establish a specific, independently reviewed pair of null-then-positive results that
shift the most promising hypothesis about Evidence Packets' value from representation toward
preservation — without yet proving that shift, and without fully separating it from a
residual representation effect.

---

## The proposition we started with

The repository's original engineering proposition (`README.md`) describes Evidence Packets
as "immutable records of operational evidence, designed to preserve what was observed, what
was missing, how it was collected, and how replay was resolved" — explicitly positioned as
"the atomic unit of observation" beneath a planned Incident Packet layer. That is a broad,
compound claim bundling several distinct mechanisms an evidence-packaging format could in
principle provide value through: how the evidence looks to a downstream reader
(*representation*), whether it survives to be read at all (*preservation*), how much of it
grounds a claim (*traceability/hallucination-reduction*), and how efficiently it can be
supplied (*efficiency*).

RQ1's own framing document narrows this to a single testable construct: *"holding captured
operational observations constant, does transforming them into a bounded, explicitly
correlated, provenance-bearing representation improve an independent diagnostic subject's
performance over a reasonable conventional aggregation?"*
(`research/rq1/README.md`). This is deliberately narrow — it isolates representation by
holding the underlying evidence content equivalent between conditions (`DESIGN_NOTE.md`),
and explicitly defers evidence selection, minimality, and ablation as out of scope.

RQ1's own closure record generated the premise for RQ2 directly, as its fourth "Question
for Future Work": *"What happens to diagnostic capability when the evidence available at
diagnosis time is not held equivalent to execution-time evidence — i.e., when conventional
operational sources have mutated, expired, or become inaccessible by the time diagnosis
occurs?"* (`research/rq1/RC1_CONCLUSION.md`). RQ2's design document is explicit that this is
a *different* axis, not a re-ask of RQ1 with the knobs turned: *"RC2 must not re-ask 'is
packet JSON easier to read' with a different model or a bigger sample — that would not be a
new question, it would be RC1 again"* (`research/rq2/DESIGN.md`). RQ2 further narrowed its
own research question from an initial draft that assumed sources are "ephemeral, mutable, or
subject to retention limits" to a version that treats degradation as a controlled,
documented manipulation rather than an assumed background condition — the same document
records this refinement explicitly.

So the decomposition, in the repository's own words, is:

1. **Original hypothesis** (broad, compound, engineering-framed): a durable, provenance-
   bearing evidence format is generally valuable for diagnosis.
2. **First narrowed hypothesis, prospectively specified** (RQ1): representation format
   alone, holding evidence content equivalent, improves diagnostic correctness.
3. **Observed RQ1 result**: no material difference (§RQ1 below).
4. **Second narrowed hypothesis, prospectively specified, motivated by (3)** (RQ2): durable
   capture at execution time, versus reconstruction from the same sources after realistic
   short-interval mutation, improves diagnostic correctness.
5. **Observed RQ2 result**: a material, threshold-crossing but statistically thin
   difference favoring durable capture (§RQ2 below).

This document is the first place these are interpreted together; no prior document in the
repository performs this integration, and this draft does not overwrite or silently revise
any of the documents above — RQ1's and RQ2's own conclusions are preserved and cited, not
restated as if this were the first time they were said.

---

## RQ1 — Representation utility

**Question** (verbatim, `research/rq1/README.md`): holding captured operational
observations constant, does transforming them into a bounded, explicitly correlated,
provenance-bearing representation improve an independent diagnostic subject's performance
over a reasonable conventional aggregation?

**Method.** Both arms received the identical underlying captured evidence, verified
losslessly equivalent by a dedicated equivalence checker before freeze
(`src/evidence_packets/rq1/equivalence.py`); only the representation differed — conventional
(source-native aggregation) versus packet (normalized, explicitly cross-referenced v0.4
format). 12 diagnostic scenario classes × 5 repetitions = 60 matched pairs, 120 total
diagnosed observations, all genuine executions (no fixture replay). Primary outcome: paired
correctness, packet-minus-conventional, material only if the absolute difference is ≥ 0.10
*and* neither arm's unsupported-assertion or justified-abstention rate worsens by more than
0.10 (`METHODOLOGY.md`). No statistical significance test was predeclared.

**Result** (`research/rq1/primary/provider-gemini-3.1-flash-lite/rc1-primary-manual-20260826T161954Z/results/PRIMARY_RESULT.json`,
independently re-verified):

- Conventional correctness: 13/60 (0.217). Packet correctness: 12/60 (0.200).
- Packet-minus-conventional: **−0.017** (2 packet-only-correct, 3 conventional-only-correct,
  55 ties).
- `packet_guardrails_pass: true`; the difference is far inside the ±0.10 threshold in either
  direction.
- **Frozen verdict: `RC1_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE`**
  (`interpretation: no_demonstrated_packet_advantage`).
- Token/cost burden: input tokens conventional 9,033,005 vs. packet 18,045,426 (≈2.0×);
  output tokens conventional 39,305 vs. packet 40,271 (≈1.025×, essentially unaffected);
  cost conventional $2.3172 vs. packet $4.5718 (total primary spend $6.8890).
- Exploratory (not primary, cannot override the verdict): mean evidence support
  conventional 0.047 vs. packet 0.569; mean unsupported assertions per response conventional
  1.867 vs. packet 1.150; resolved references conventional 14 vs. packet 136.
- Diagnostic instrument: `gemini-3.1-flash-lite`, substituted pre-execution from the
  originally frozen `gpt-5.4-2026-03-05` for cost reasons, fully requalified before the
  primary run, not a post-result change.

**Interpretation.** `[Observed]` The −0.017 difference is roughly one-sixth of RQ1's own
materiality threshold and is the smallest possible nonzero magnitude the 60-pair design
could produce (1/60 ≈ 0.017) — an unambiguous null by the study's own prespecified rule, not
a borderline case. `[Supported interpretation]` RQ1 found no demonstrated material correctness advantage from
packet representation when underlying evidence was held equivalent — an unambiguous null
under the study's own prespecified materiality rule, not a borderline result. Absent an
equivalence design or a confidence interval excluding effects across the relevant
equivalence region, this should not be described as formally falsifying every possible
representation effect; it is a clean failure to demonstrate the specific effect RQ1 was
built to detect, for this instrument and scenario set. `[Not established]` RQ1 does not
show, and its own closure record explicitly
disclaims, that "Evidence Packets do not work" as a general proposition — it tested one
representational axis, with one instrument, at an absolute accuracy that was low in both
conditions (7 of 12 scenario classes were at or near the 0/5 floor in both arms). It also
does not test evidence selection, minimality, or preservation — all explicitly out of scope.
`[Supported interpretation]` The exploratory finding that packet responses were far better
grounded (evidence support 0.047 → 0.569; unsupported assertions 1.867 → 1.150; resolved
references 14 → 136) without translating into more correct final diagnoses is real in the
data but was explicitly not predeclared as primary and RQ1's own conclusion bars it from
overriding the null verdict; it is retained here as a hypothesis RQ1 *generated*, not one it
tested.

**Limitations** (from `RC1_CONCLUSION.md`, independently reproduced above): low absolute
accuracy in both arms limits inferential power; scenario-level results show only 2 of 12
classes were solved reliably (5/5) in both arms, and those two showed exactly zero
representation effect; the diagnostic instrument was substituted before execution for
cost reasons, so the null result is scoped to this specific instrument's behavior; no
significance test was predeclared; the packet format's ~2× input-token cost purchased no
measured correctness benefit.

---

## RQ2 — Evidence durability

**Question** (verbatim, `research/rq2/DESIGN.md`): does capturing diagnostic evidence at
execution time preserve later diagnostic capability, relative to reconstructing evidence
from the same operational sources after those sources have degraded under realistic
retention, rotation, and mutation behavior?

**Method.** Both arms began from identical execution-time evidence (reusing RQ1's frozen
genuine-execution corpus and lossless-equivalence machinery); the manipulation happens
strictly between capture time and diagnosis time. The **durable arm** is the Evidence Packet
exactly as captured at execution time. The **reconstruction arm** is evidence reassembled
from the same operational sources (dbt `target/`, Airflow, PostgreSQL, source deployment
state) after a predeclared, ground-truth-blind, artifact-class-scoped degradation rule was
applied — e.g., the dbt manifest/run-results overwritten by the *next* real invocation in
the same reference stack, not a fabricated deletion. 25 disjoint dbt-target-bundle-
replacement events (the formal primary candidate; one separate SQL-substitution case was
scoped out as a non-pooled bounded case study, `NOT_EXECUTED` in the primary run), 50
requests, all genuine, no fixture replay. Primary outcome: paired correctness,
durable-minus-reconstruction, material only if the absolute difference is ≥ 0.10 *and*
neither arm's unsupported-assertion or abstention rate worsens by more than 0.10 for the
credited arm — structurally identical to RQ1's rule, for continuity.

Notably, representation format was *not* held constant between arms by design: the durable
arm is diagnosed in its natural packet format, the reconstruction arm in its natural
conventional format, because RQ1 had already shown format alone (under equivalent evidence)
does not move correctness materially, and RQ2's own designers judged reusing each
condition's natural format acceptable on that basis. This makes RQ2 **a preservation-
centered comparison** — durably captured packet evidence versus later reconstructed
conventional evidence — rather than an experiment that cleanly isolated a pure preservation
effect from representation; RQ1's null result under equivalent evidence makes a large
residual representation effect less likely here, but does not rule one out under degraded
evidence (see the fuller discussion in "What the two experiments say together," below).

**Result** (frozen and preserved at commit `a0a2f60dd86e6506290fd6fb5abe1745b5efa1c3`;
`research/rq2/primary/provider-gemini-3.1-flash-lite/rq2-primary-20260828T152030Z-finalization-input-v1/results/RQ2_PRIMARY_RESULT.{json,md}`,
independently re-verified in this draft):

- Durable correctness: 8/25 (0.320). Reconstruction correctness: 5/25 (0.200).
- Durable-minus-reconstruction: **+0.120** against a prespecified +0.10 threshold.
- Durable-only correct: 6; reconstruction-only correct: 3; ties: 16.
- Guardrails: `durable_guardrails_pass: true` (unsupported-assertion and abstention rates
  for the credited/durable arm did not worsen relative to reconstruction — if anything they
  improved); `reconstruction_guardrails_pass: false` (not the branch taken).
- Unsupported assertions per response: durable 0.720 vs. reconstruction 1.320 (paired
  difference −0.600, i.e., durable markedly *fewer*). Justified abstention: 0.000 both arms.
- Exact descriptive two-sided test (McNemar/binomial on the 9 discordant pairs, 6 vs. 3):
  **p = 0.507812**. Explicitly non-gating (`exact_test_is_verdict_gate: false`) in both this
  study and RQ1's design philosophy.
- Manipulation/integrity: 25/25 per-event manipulation-verification records valid; the
  compatibility-view/observation trees were unchanged before and after finalization
  (independently reconfirmed at commit time); the immutable primary `requests/` tree hash
  was identical before and after finalization.
- Token burden: input tokens durable 8,204,048 vs. reconstruction 8,203,837 total —
  essentially equal (≈0.003% apart). Output tokens durable 16,046 vs. reconstruction 15,390
  (≈4% higher for durable). Cost: `UNAVAILABLE` in both arms (no governed price schedule
  exists yet; explicitly non-verdict-gating).
- Timing (T0→Tn reconstruction gap): minimum 29.821s, median 110.712s, maximum 408,196.277s
  (≈4.72 days), 24 of 25 events under 180 seconds, 2 capture batches, 1 cross-batch event.
- SQL bounded case study: `NOT_EXECUTED`, never pooled into the primary estimate.

**Frozen apparatus verdict, exactly as emitted:
`RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE`.**

**Interpretation — apparatus verdict versus scientific interpretation.** `[Observed]` The
apparatus verdict is a mechanical, prespecified decision rule firing correctly on real
data: +0.120 ≥ +0.10 and the durable guardrail passed. It is not, by itself, a claim of
statistical significance, generalizability, or long-term durability — the verdict string
means exactly and only what its own decision rule says it means. `[Supported
interpretation]` The +0.120 difference is a genuine, prespecified-material, guardrail-passing
observed advantage for durable capture under the tested conditions. `[Not established]` The
verdict does not mean "durable capture was proven superior" in a general or statistical
sense: only 9 of 25 pairs were discordant, and the observed 6-versus-3 discordant split is
entirely compatible with chance under the null on the exact descriptive test
(two-sided p = 0.508). Most importantly: at N = 25 pairs, correctness differences are quantized
in steps of 1/25 = 0.04; the smallest possible nonzero value that could ever clear the +0.10
threshold is +0.12 (a net margin of exactly 3 pairs), and RQ2's result landed exactly there.
One pair flipping in either direction — one fewer durable-only-correct event, or one more
reconstruction-only-correct event — would have produced `RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE`
instead. The prespecified decision rule did its job correctly and was not gamed (see §13,
question 9), but the margin by which it fired is the thinnest the design could register as
material at all.

**Limitations.** `[Observed]` 24 of 25 reconstruction gaps were under three minutes; the
single outlier was a cross-batch event at ~4.72 days. `[Not established]` This is not a test
of long-term archival durability — see the dedicated timing discussion below. `[Not
established]` RQ2 shares its diagnostic instrument, grader, and much of its underlying
scenario corpus with RQ1 (it was built on top of RQ1's own captured executions and used
RQ1's own conventional-arm correctness rates as the prior for its provider competence gate),
so RQ2 is not an independent replication population — the two studies' evidentiary bases are
correlated, not orthogonal. Absolute accuracy remained low in both arms (32% and 20%),
constraining what can be inferred about mechanism.

---

## What the two experiments say together

**The cross-study contrast, stated precisely.** RQ1 changed *how* otherwise-identical
evidence was represented and found no material effect. RQ2 changed *whether the evidence
that was represented had survived intact* and found an observed +12-percentage-point
advantage for the arm whose evidence had not been degraded. The most economical account of
this pattern, and the one this draft assesses as best supported, is a version of the
hypothesis offered for testing in the task that generated this draft:

> **Representation alone did not move diagnostic correctness under equivalent evidence.
> Whether the underlying evidence had survived intact to diagnosis time, however, showed a
> material observed advantage for durable capture, together with fewer unsupported
> assertions, in the tested conditions. The effect is directionally consistent with a
> preservation-centered comparison, not a fully isolated preservation effect — the two arms
> were not representation-matched — and it rests on a thin margin (9 discordant pairs, an
> observed split entirely compatible with chance at p = 0.508, and the smallest quantized
> margin the design could register as material) demonstrated only over short reconstruction
> intervals.**

This is a **narrowing and qualification** of the candidate formulation offered in the task
prompt, not a restatement of it: the prompt's version asserted the durable-capture advantage
more plainly ("showed a material observed advantage") without foregrounding how thin that
margin is or how short the tested intervals are. Both qualifications are load-bearing and
are kept in the final conclusion below.

**Is the representation/preservation distinction actually clean?** Not perfectly, and this
must be disclosed rather than assumed. RQ1 isolated representation by holding evidence
content equivalent between conventional and packet arms. RQ2 did *not* hold representation
constant between its two arms — the durable arm is diagnosed in packet format, the
reconstruction arm in conventional format, by design (`DESIGN.md`, "Representation format
(controlling for RC1's variable)"). RQ2's designers' defense is that RQ1 already showed
format alone does not move correctness when evidence is equivalent, so reusing each
condition's natural format should not reintroduce that confound. That defense is reasonable
but not airtight: RQ1's null result was established *under equivalent evidence*; it is a
`[Supported interpretation]`, not a proven fact, that format remains inert when the
underlying evidence sets also differ (which is exactly RQ2's situation). It remains
possible, though untested, that packet format specifically helps a diagnostic subject work
with *incomplete* evidence more than it helps with complete evidence — in which case some
non-zero share of RQ2's +0.120 could be a representation effect that only manifests under
degradation, not a pure preservation effect. This is not a demonstrated confound, but it is
a real, disclosed gap between the intended clean 2×2 (representation × preservation) and
what was actually run (a 1×2 representation-controlled study followed by an uncontrolled-
representation preservation study).

**Do the equal input-token totals argue against a trivial "more context won" explanation?**
`[Observed]` Yes, partially. Durable and reconstruction arms received essentially identical
input-token volume (8,204,048 vs. 8,203,837 — a 0.003% difference), which rules out the
crude version of the concern that durable simply won by being handed a bigger document.
`[Not established]` This does not prove the two arms carried equivalent *semantic*
information content per token — reconstructed evidence could be systematically less
informative per token (e.g., an overwritten dbt manifest describing a different, later run)
without being shorter, which is exactly the mechanism RQ2 is designed to probe, not something
the token count itself demonstrates. Token-count equality is weak-but-real evidence against
one specific confound (raw volume), not evidence about information density.

---

## The timing limitation, examined directly

24 of 25 T0→Tn reconstruction gaps were under 180 seconds; the median was 110.7 seconds; one
cross-batch event was ~4.72 days. `[Not established]` RQ2 is not evidence about long-term
archival durability — it does not test whether Evidence Packets retain diagnostic value
across months or years, and no claim to that effect should be made from this data.
`[Supported interpretation]` RQ2 is better described as evidence about **immediate/short-
term reconstruction loss following ordinary subsequent system activity** — in this design,
loss was produced entirely by the *next* real dbt invocation overwriting `target/manifest.json`
and `target/run_results.json` in the same reference stack, an event that can plausibly occur
within minutes of the original execution in a busy pipeline, not after some extended
retention window. `[Architectural implication]` This suggests the capture problem RQ2's
result speaks to is not primarily a long-horizon archival concern but a routine
operational-overwrite concern that could begin degrading reconstructable evidence almost
immediately after an event of interest — but this is an implication to be tested, not
something RQ2 directly demonstrated at scale or with a dose-response design (RQ2's own
design note explicitly declined a staged decay curve in favor of one deterministic
degraded state per artifact class, reserving a dose-response follow-up as future work, not
built into this study).

---

## What Phase I supports

- **Supported.** Representation format alone, holding evidence content equivalent, does not
  materially change this diagnostic instrument's correctness (RQ1, unambiguous null,
  −0.017 against a ±0.10 threshold).
- **Supported.** A prespecified, guardrail-passing, material observed advantage for durably
  captured evidence over reconstructed evidence exists in the tested RQ2 conditions
  (+0.120 against +0.10), reached without any post-execution change to the frozen
  estimand, threshold, guardrail formula, or verdict logic (independently verified — see
  §Methodological lessons).
- **Provisionally supported.** Durable capture is associated with fewer unsupported
  assertions than reconstruction (0.720 vs. 1.320 per response) at essentially equal
  input-token volume — a secondary, non-primary finding, but one not explained away by a
  "durable just had more context" account.
- **Provisionally supported.** RQ1's grounding pattern (packet responses better evidenced,
  not more correct) and RQ2's unsupported-assertion pattern (durable responses less prone to
  unsupported claims) are directionally consistent with each other, though neither study
  predeclared grounding/hallucination reduction as its primary outcome, and RQ1 explicitly
  labels this a generated hypothesis, not a tested one.
- **Not supported as strongly evidenced, but the more defensible reading of the combined
  record.** The value of an Evidence Packet, on the evidence gathered so far, is more
  plausibly located in *when evidence is captured and whether it survives* than in *how it
  is subsequently presented* — stated as an interpretation of the pattern, with the explicit
  qualifications above, not as a proven mechanism.

## What Phase I does not support

Investigated explicitly, per the task's list, against the frozen evidence:

- **General superiority of Evidence Packets** — not established. Phase I tested two narrow,
  specific constructs (representation-under-equivalent-evidence; durability-under-short-
  interval-degradation), not a general claim.
- **Statistical significance of the RQ2 effect** — not established. No significance test was
  predeclared as a verdict gate in either study; the observed RQ2 split (6 vs. 3 of 9
  discordant pairs) is entirely compatible with chance under the null on the descriptive
  exact test (p = 0.508).
- **Generalization beyond the tested event classes** — not established. RQ2 covers 10 of
  RQ1's 12 diagnostic classes, drawn from the same reference-stack corpus; neither study
  samples a broader operational population.
- **Generalization beyond the tested model/provider** — not established. Both studies used a
  single substituted instrument (`gemini-3.1-flash-lite`), chosen for cost/availability
  reasons, not evaluated for its representativeness of diagnostic models generally.
- **Long-term archival durability** — not established. See the timing section above; 24/25
  gaps were under three minutes.
- **Production incident-resolution improvement** — not established. Both studies are
  single-shot, stateless, simulated diagnostic exercises against frozen scenarios, not a
  production incident-response evaluation.
- **Human investigator benefit** — not established. No human-subject arm exists in either
  study; both diagnostic subjects are LLM instruments.
- **Cross-system generality** — not established. Both studies are scoped to one dbt/Airflow/
  PostgreSQL reference stack.
- **Cost savings** — not established, and RQ1's own finding runs the other direction for
  representation (packet format cost ≈2× more input tokens for no measured correctness
  gain); RQ2's cost fields are `UNAVAILABLE` by design (no governed price schedule exists
  yet) and are explicitly non-verdict-gating.
- **Latency improvement** — not established; not a tested outcome in either study, and the
  observed latency figures were secondary/operational only.
- **Reduced context size** — not established, and contradicted for the representation axis
  specifically (RQ1: packet format used ~2× the input tokens of conventional format for
  equivalent evidence).
- **Superiority of any particular packet schema** — not established. One frozen schema
  version (v0.4) was tested in RQ1; RQ2 reused it without variation. No schema-comparison
  arm exists.
- **A causal mechanism for the RQ2 difference** — not established. RQ2 demonstrates a
  correlational, paired-design difference between capture-time and reconstruction-time
  evidence; it does not isolate which specific missing/altered facts drove any individual
  diagnosis, and no mediation analysis was performed or predeclared.

---

## Methodological lessons

Briefly, without overweighting process observations relative to the scientific result:

- **Narrowing claims after negative evidence, not abandoning the program.** RQ1's null
  result was preserved verbatim and used to motivate a materially different, prospectively
  specified follow-on question (RQ2) rather than being re-run with a different model or a
  bigger sample to try to make the null result disappear — a discipline RQ2's own design
  document states explicitly.
- **Freezing apparatus before primary execution, in both studies.** Scenario corpus,
  grading rubric, thresholds, and guardrail formulas were fixed and hash-attested before
  either primary run, and RQ2's threshold/guardrail structure was deliberately kept
  structurally identical to RQ1's for continuity rather than re-litigated post hoc.
- **Preserving the primary run when a finalization-layer defect was found.** After RQ2's
  primary execution completed (50/50 requests, 0 retries, `PASS`), an independent review of
  the finalization *contract* (the interface used to compute the result) found six P1-
  severity defects unrelated to the frozen scientific rules — e.g., a synthetic-only grader
  field with no production source, an under-specified pricing representation, a
  self-referential hash domain. These were corrected and independently re-reviewed twice
  (contract, then implementation) before finalization was authorized. The primary
  `requests/` tree itself was never touched: its hash was identical before the first defect
  was found, after the correction, and after finalization actually ran.
- **The estimand, threshold, guardrail formula, and verdict logic were verified byte-
  unchanged** across this correction (a direct `git diff` between the pre- and
  post-correction finalizer confirmed the entire pair-construction/delta/guardrail/verdict
  block was untouched; only interface-level code — identity validation, pricing
  representation, a phantom field's removal — changed). This is the concrete answer to
  whether the post-execution correction created a plausible post-hoc pathway to the result:
  see §Adversarial review, question 9, for the fuller disclosure.
- **Independent review before authorized execution**, applied twice in RQ2's finalization
  path (contract review, then implementation review) before any result was calculated, and
  a determinism check (an independently reproduced materialize-and-finalize pass into a
  disposable location) confirming the finalizer is deterministic before the result was
  frozen. This establishes that the finalizer's *computation* is deterministically
  reproducible from the same frozen inputs — a computational-reproducibility property. It is
  not the same claim as scientific replication of the underlying RQ2 effect, which would
  require an independent execution against new evidence and has not been attempted; see
  Deferred questions.

---

## Phase I conclusion

Evidence Packets' original, broad proposition decomposed into two testable questions. RQ1
found no demonstrated material correctness advantage from packet representation when
underlying evidence was held equivalent — a clean, unambiguous null under its own
prespecified materiality rule, though not a formal proof that no representation effect
exists under any condition. RQ2 then found a +12-percentage-point advantage for durably
captured packet evidence over later reconstructed conventional evidence, exceeding the
study's own prespecified materiality threshold and accompanied by fewer unsupported
assertions at essentially equal token volume. That result is promising but weak evidence: it
rests on nine discordant pairs whose 6-versus-3 split is entirely compatible with chance
under the descriptive exact test (p = 0.508); it sits exactly on the smallest margin the
25-pair design could ever register as material; it was demonstrated only over reconstruction
intervals almost entirely under three minutes; and — because representation format was not
held constant between RQ2's two arms — it does not completely separate a preservation effect
from a residual representation effect. Phase I therefore shifts the leading hypothesis about
Evidence Packets' value from representation toward preservation; it does not establish that
shift conclusively, and it leaves open a further, structurally distinct question neither
study addressed: whether access to *historical* context from the same event source — not
just the event's own evidence, however represented or preserved — materially improves
anomaly detection, classification, or attribution (see Deferred questions). Phase I should
be read as having learned something specific and real from two narrow experiments, not as
having proven a general case for Evidence Packets.

## Deferred questions

Recorded as open, not as an active plan:

- **Historical context / nominal characterization — a distinct axis from both
  representation and preservation.** Neither RQ1 nor RQ2 tested what happens when a
  diagnostic system has access not only to evidence for the event under investigation, but
  also to a historical corpus of prior successful/nominal and prior anomalous executions
  from the same event source stream. This is conceptually separate from representation (how
  the event's own evidence is presented) and preservation (whether the event's own evidence
  survives): it asks whether *comparative* context — baseline behavior, expected variation,
  recurrence patterns, and comparison against prior successful and prior anomalous
  executions — changes (1) anomaly identification (is this execution actually abnormal for
  this source stream?), (2) anomaly classification (what kind of abnormality is it?), and
  (3) causal attribution (what likely caused it?). **Phase I demonstrates none of these
  potential benefits.** Both RQ1 and RQ2 treated diagnosis as an event-local problem: every
  condition of both studies presented evidence for a single execution under investigation
  only, never a comparative corpus. Architecturally, immutable event-level Evidence Packets
  forming an observational corpus that a separate diagnostic, comparative, or incident-level
  layer draws on to characterize an event against historical nominal and anomalous behavior
  is a plausible possibility — but it is exactly that, a possibility Phase I's architecture
  does not foreclose, not an architecture Phase I has tested, designed, or established.
  Nothing here implies historical context must be carried inside an individual Evidence
  Packet, and this item does not itself constitute or authorize an RQ3 design.
- Does the RQ2 effect replicate with more matched pairs, to move off the minimum-margin
  boundary and produce a discordant-pair count large enough for a meaningful significance
  read?
- Does the effect hold, grow, or vanish over longer reconstruction intervals (a dose-
  response study RQ2's own design explicitly deferred)?
- Does a format-controlled RQ2 variant (both arms in the same representation, varying only
  evidence survival) isolate the preservation effect from the residual representation
  confound noted above?
- Does a more capable diagnostic instrument raise absolute accuracy enough to reveal effects
  invisible near the floor both studies observed?
- Is the unsupported-assertion/grounding pattern (present in both RQ1's exploratory findings
  and RQ2's secondary results) a more stable and testable primary construct than raw
  correctness for a future study?
- What governed price schedule would make RQ2's currently-`UNAVAILABLE` cost comparison
  reportable?

RQ3 remains explicitly deferred; nothing above authorizes starting it.

---

## Evidence table

| Dimension | RQ1 — Representation utility | RQ2 — Evidence durability |
|---|---|---|
| Construct tested | Representation format, evidence held equivalent | Evidence survival (durable capture vs. later reconstruction), representation allowed to vary naturally |
| Comparison | Conventional vs. packet (v0.4) presentation | Durable-captured vs. reconstructed-after-degradation evidence |
| Matched pairs | 60 (12 scenario classes × 5 repetitions) | 25 (disjoint dbt-replacement events) |
| Correctness A | Conventional 13/60 (0.217) | Durable 8/25 (0.320) |
| Correctness B | Packet 12/60 (0.200) | Reconstruction 5/25 (0.200) |
| Observed difference | −0.017 (packet − conventional) | +0.120 (durable − reconstruction) |
| Materiality threshold | ±0.10 (with guardrails) | ±0.10 (with guardrails) |
| Discordant direction | 2 packet-only, 3 conventional-only, 55 ties | 6 durable-only, 3 reconstruction-only, 16 ties |
| Exact descriptive test | Not predeclared | p = 0.507812 (9 discordant pairs), non-gating |
| Guardrails | `packet_guardrails_pass: true` | `durable_guardrails_pass: true` |
| Context/token behavior | Packet ≈2.0× input tokens; output tokens ≈equal | Input tokens essentially equal (0.003% apart); output tokens ≈4% higher for durable |
| Secondary/exploratory pattern | Packet far better grounded (evidence support 0.047→0.569; unsupported assertions 1.867→1.150), not predeclared primary | Durable fewer unsupported assertions (1.320→0.720), predeclared secondary |
| Frozen apparatus verdict | `RC1_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE` | `RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE` |
| Principal limitation | Low absolute accuracy in both arms (floor effects in 7/12 classes); single substituted instrument | Result sits at the minimum quantized materiality margin; reconstruction intervals almost entirely under 3 minutes; representation not held constant between arms |

---

## Intellectual adversarial review

Before finishing, the following questions were put to this draft directly and the answers
are incorporated above, not merely listed here.

**1. Am I telling a satisfying story because RQ1 and RQ2 happen to fit one?** Partly a real
risk. A null-then-positive pair across two related studies is narratively attractive, and
the temptation is to read RQ2's result as "confirming" a preservation hypothesis RQ1's
authors were already reaching for in their own future-work section. The mitigations applied
in this draft: RQ2's positive result is reported with its exact, thin discordant-pair count
and p-value rather than only its verdict string; the minimum-margin fact is foregrounded,
not buried; and the executive conclusion explicitly declines the stronger, cleaner-sounding
formulation offered in the task prompt in favor of a more qualified one.

**2. Is the representation/preservation distinction actually supported by the experimental
designs?** Not cleanly. This is now flagged in the executive conclusion itself (RQ2 is
named there as "a preservation-centered comparison," not an isolated preservation effect)
rather than only surfacing after a cleaner causal story has already been accepted, and it is
addressed at length in "What the two experiments say together" — RQ2 does not hold
representation constant, so some residual representation effect under degraded evidence
cannot be ruled out, only judged less likely given RQ1's result under equivalent evidence.

**3. Am I overinterpreting 8/25 versus 5/25?** The draft treats this as a real, prespecified-
material, guardrail-passing result, while stating as plainly as possible that it is the
smallest margin the 25-pair design could ever call material, and that a single flipped pair
would have reversed the verdict. That is the correct level of weight: material by the
frozen rule, but not treated as strong evidence.

**4. Am I treating the +0.10 materiality threshold as stronger evidence than it is?** The
threshold is a prespecified decision rule, not a strength-of-evidence statement; this draft
uses it to report which frozen verdict fired, while separately and explicitly reporting the
statistical thinness (p = 0.508, 9 discordant pairs) so a reader cannot come away believing
"passed the threshold" means "statistically confident."

**5. Am I underweighting the p = 0.507812 result?** This was checked directly: the exact
p-value is stated in the executive conclusion (not only in the RQ2 section), described
precisely as an observed split entirely compatible with chance under the null rather than as
a stronger significance claim, and used as the primary reason the final conclusion avoids
asserting the durable-capture advantage as anything stronger than a directionally promising,
thin-margin observed result.

**6. Am I improperly describing a mostly-under-three-minute reconstruction experiment as
"durability"?** This was the most important correction made while drafting: earlier framings
risked letting "durable capture" (the apparatus's own verdict-string term) imply long-term
archival value. The dedicated timing section states directly that RQ2 is not evidence about
multi-year durability and characterizes it instead as evidence about immediate/short-term
reconstruction loss following ordinary subsequent system activity.

**7. Could fewer unsupported assertions be a meaningful secondary finding, or is that also
too unstable to emphasize?** It is treated as provisionally supported, not primary — it was
a predeclared RQ2 secondary outcome (unlike RQ1's analogous grounding pattern, which was
purely exploratory), and it is paired with the token-equality fact to rule out the crude
"more context" explanation, which strengthens its evidentiary value somewhat. It is not
elevated above the primary correctness finding at any point in this draft.

**8. Are essentially equal token counts actually informative about the mechanism?** Framed
carefully in "What the two experiments say together": informative against one specific
crude explanation (raw context volume), explicitly not informative about semantic
information density, which is the actual mechanism RQ2 is designed to probe but which no
outcome in this data directly measures.

**9. Did any apparatus correction after primary execution create a plausible post-hoc
pathway that should be disclosed despite independent review?** Yes, and it is disclosed
explicitly in the Methodological lessons section rather than only asserted as "independently
reviewed and therefore fine." The concrete facts: primary execution completed before any
finalization-contract work began; the finalization *interface* (not the scientific rules)
was found defective and corrected after execution; the correction was independently
reviewed twice; and a direct `git diff` between the pre- and post-correction finalizer
confirms the entire estimand/threshold/guardrail/verdict block is byte-identical — only
identity-validation, pricing-representation, and a phantom-field removal changed. This is
the strongest available disclosure short of a fully independent third-party re-execution,
and it is named as a limitation of trust in this draft's own reasoning, not hidden behind
the review verdicts.

**10. What would a skeptical external reviewer say is the strongest reason not to believe
the integrated conclusion?** Most likely: with only 9 discordant pairs and a result sitting
exactly on the minimum materiality boundary, RQ2's "advantage" is not distinguishable from a
lucky draw at n = 25, and the entire preservation-over-representation narrative rests on one
thin, unreplicated result compared against one clean null result from a differently-sized
study (60 pairs). This draft's response is not to argue the skeptic is wrong, but to make
sure the synthesis itself does not overstate the case beyond what a skeptic reading only the
frozen numbers would grant — which is why the executive conclusion, the evidence table, and
the deferred-questions section all foreground replication with more discordant pairs as the
single most important next step before this interpretation should be treated as more than
provisional.
