# RQ2 replacement Stage-A candidate — independent apparatus-only review

Status: **APPARATUS REVIEW — REPLACEMENT STAGE A NOT FROZEN — NO CANARY, QUALIFICATION,
RECONSTRUCTION-ARM, PILOT, OR PRIMARY INFERENCE AUTHORIZED BY THIS DOCUMENT**
Reviewer stance: independent, read-only, adversarial verification of apparatus (engineering)
correctness only. No LLM inference was executed. No provider canary was run. RC1 was not
modified. RQ2 scientific semantics were not modified. Date: 2026-08-27/28.

## Scope

This review is narrow by design: it evaluates whether the cycle-2 apparatus changes are
genuinely execution-only corrections that (a) prevent recurrence of the cycle-1 tuple/array
loss, (b) are auditable and deterministic, and (c) are safe to freeze before the synthetic
provider canary runs. It does not reopen, and found no reason to reopen, RQ2's scientific
design, which was independently closed in `research/rq2/INDEPENDENT_CLOSURE_REVIEW.md` and
is now Stage-A frozen at `research/rq2/freeze/STAGE_A_FREEZE_RECORD.json`.

## 1. Cycle-1 closure preservation — **CLOSED**

`research/rq2/cycles/cycle-1/CYCLE_CLOSURE_RECORD.json` and the underlying qualification
artifacts at `research/rq2/qualification/provider-gemini-3.1-flash-lite/20260827T213026Z/`
(committed at `8fc13dd`, current `HEAD`) were inspected directly, not taken on the closure
record's word:

- `QUALIFICATION_RECORD.json` shows exactly one provider inference attempted
  (`qualification_requests_attempted: 1`), zero completed
  (`qualification_requests_completed: 0`), and `requests: []` — no valid observation was
  persisted.
- `provider_response_recoverable: false` in the closure record; no response body exists
  anywhere under the failed-cycle tree (only `requests/001/failure.json` and
  `requests/001/intent.json`/`model-input.json` exist — no `provider-response.json` or
  equivalent).
- `zero_reconstruction_arm_requests: true` and `reconstruction_constructed: false` in the
  failure record.
- `gate.passed: false`, but `correct`, `incorrect`, `correct_classes`, and every per-class
  `correct` field are `null` — this is a **structural incompleteness** verdict, not a
  competence PASS/FAIL adjudication; no correctness judgment was ever made.
- `closure_status: "PERMANENTLY_CLOSED"`, `prohibitions` explicitly forbid reopening the
  cycle, resending event 1, or reusing the one-time gate.
- I independently recomputed the failed-cycle artifact tree hash (same
  sorted-relative-path/content/null-separator algorithm the finalizer uses, excluding the
  git-ignored `__pycache__` directory) and got
  `sha256:d432c056c21b14c34ed4dcb70044ae84feeb21c7d4c6759a2e17a13ad5b03f80`, matching the
  value recorded in both `CYCLE_CLOSURE_RECORD.json` and `CANDIDATE_VALIDATION.json` exactly.
- `git cat-file -e` confirms all three cited commits
  (`2a0018e…` scientific content, `00ee528…` Stage-A attestation, `8fc13dd…` failed
  qualification) exist and form the claimed direct-parent chain
  (`2a0018e → 00ee528 → 8fc13dd = HEAD`); nothing has been rewritten. `git status` shows
  zero modifications under `research/rq2/qualification/`, `research/rq2/freeze/`, or
  `research/rq2/freeze_candidate/` — cycle 1's evidence and the Stage-A freeze it failed
  against are untouched.
- Cycle 2's own materials (`STAGE_A_REPLACEMENT_CANDIDATE.md`) cite cycle 1 by commit hash
  as **predecessor**, and nothing in cycle 2 overwrites or deletes any cycle-1 path.

## 2. Root-cause reproduction — **CLOSED**

I independently reproduced the exact original failure mechanically, not from the closure
record's prose. Constructing a `DiagnosticOutput` with populated `supporting_references`,
`alternatives_considered`, `factual_claims`, and `factual_claims[].supporting_references`,
then calling `dataclasses.asdict()` and `jsonschema.validate()` directly (the cycle-1
runner's exact sequence at `run_qualification.py:260-261`) reproduces the identical failure
class: `jsonschema.ValidationError: (...) is not of type 'array'` on a Python `tuple`,
because `jsonschema`'s default type checker does not accept `tuple` for JSON Schema's
`"array"` type even though `dataclasses.asdict()` preserves tuples unchanged. I confirmed
all four nested array-typed fields in the frozen schema
(`src/evidence_packets/rq1/diagnosis.py:411-420`: `supporting_references`,
`alternatives_considered`, `factual_claims`, and `factual_claims[].supporting_references`)
are exactly the fields exercised, and no other array field exists in the frozen schema that
the reproduction missed.

`normalize_diagnostic_output()` (round-tripping `asdict()` output through
`json.dumps`/`json.loads`) converts all four fields from tuple to list and the same
`_diagnostic_schema()` (unchanged) then validates successfully. I independently verified
semantic values and ordering survive normalization: diagnosis text (including Unicode),
confidence, abstain flag, reference `quoted_value`s in original order, alternatives in
original order, and claim text/nested references were all compared field-by-field against
the pre-normalization dataclass and matched exactly.

## 3. Normalization implementation — **CLOSED, general-purpose**

`normalize_json_value()` is a blanket recursive JSON-model round-trip
(`json.loads(json.dumps(value, ensure_ascii=False, separators=(",",":")))`), not a
field-by-field special case for the four observed fields — it is applied uniformly to the
entire `asdict()` output. I independently attacked it with: empty tuples, nested tuples,
`None`, `True`/`False`, integers, floats, Unicode strings (including a surrogate-pair
emoji and CJK text), nested dictionaries, pre-existing lists (order preservation), and a
mixed tuple/list/dict structure — every case converted only container types (tuple→list)
while leaving scalar values, key order, and element order unchanged. It does not touch
schema files at all (the same `_diagnostic_schema()` is reused unmodified), so this is not
a schema relaxation. It does not drop any value (a full round-trip is lossless for the JSON
data model) and does not coerce beyond tuple/list conversion. One minor edge case, not
exercised by the actual `DiagnosticOutput` structure (confidence is always a normal float in
practice): `json.dumps` without `allow_nan=False` would silently emit non-standard `NaN`/
`Infinity` literals if a float field were ever non-finite — immaterial to this schema
(confidence is bounded) and flagged only as a **P3** hardening note, not a defect.

## 4. Persistence ordering — **CLOSED for the loss mechanism itself; one real gap remains (→ Finding A, P1)**

I read `execute_provider_once()` and `_process_persisted()` directly rather than trusting
the candidate's description of the sequence. The control flow genuinely enforces
intent → provider call → immutable response persistence → normalization →
schema/resolver/grader → completion:

1. `intent.json` is written via `_atomic_write_new` (refuses overwrite) **before**
   `invoke_provider()` is called.
2. `invoke_provider()` is called exactly once, unconditionally, with no retry loop inside
   this module.
3. On return, `_provider_evidence(success)` is built and `response_writer` (defaulting to
   `_atomic_write_new`) is called **before** any schema/resolver/grader code runs. If this
   raises, a `terminal-unpersisted-provider-success.json` marker is written and
   `UnpersistedProviderSuccess` is raised — no normalization or validation has occurred yet,
   so this cannot recreate cycle 1's specific mechanism (a **successful, capturable**
   response silently discarded because validation ran before persistence). That exact
   mechanism is structurally impossible now: validation code is unreachable until
   `response_writer` has already returned successfully.
4. Only after persistence succeeds does `_process_persisted()` normalize, hash, persist the
   normalized output, then validate/resolve/grade inside a `try/except` that converts any
   failure into a recorded `processing-attempt-NNN.json` plus `LocalProcessingFailure`,
   leaving the original response untouched.

This closes the cycle-1 mechanism specifically. However, a related but distinct gap remains
in the **window during and immediately after `invoke_provider()` itself** — see Finding A.

## 5. Provider-response immutability — **CLOSED, implementation-enforced, not convention-only**

- The persisted `provider-response.json` is written once via `_atomic_write_new`
  (temp-file-then-rename, refuses to overwrite an existing target **and** refuses to reuse a
  stale leftover temp file). Any later code path attempting to write that same path again
  raises `FileExistsError` — immutability is enforced by the filesystem-interaction
  primitive, not merely by the `"immutable": True` field inside the evidence dict (that
  field is descriptive metadata only; I confirmed the actual guarantee comes from
  `_atomic_write_new`'s overwrite refusal).
- `_process_persisted()` recomputes `sha256(response_body_text)` and compares it to the
  stored `response_body_sha256` on **every** read (both the first pass inside
  `execute_provider_once` and every subsequent `recover_persisted_response` call) — recovery
  cannot proceed on a hash mismatch.
- `recover_persisted_response()` has no `invoke_provider` parameter and no code path that
  reaches a provider call; it is structurally incapable of issuing a second provider request.
- Failed processing attempts remain on disk (`processing-attempt-NNN.json`, sequentially
  numbered, never overwritten) and are never deleted by any function in this module.

**Gap:** no test exercises the hash-mismatch branch itself — see §14/Finding C. The
mechanism is implemented and read as correct, but its use as a guard against a genuinely
tampered/corrupted file is unverified by regression test.

## 6-7. Recovery-rule and ambiguous-provider-outcome assessment — **Finding A (P1)**

The two recovery cases the candidate actually defines are each deterministic, non-adaptive,
auditable, and correctly precise:

- **Persisted response + later local failure:** replay-only, original response untouched,
  hash-verified before replay, marked `local_recovery: true`,
  `additional_provider_inference: false` — independently confirmed via direct code reading
  and by running the parametrized `[schema, resolver, grader]` test, which asserts
  `calls == 1` after recovery (the `invoke` closure's call counter never increments a second
  time).
- **Provider success, persistence itself fails:** event consumed, terminal, unrecoverable
  (`FileNotFoundError` on any later `recover_persisted_response` attempt) — independently
  confirmed via the dedicated test, which injects a `response_writer` that raises `OSError`.

**Finding A — P1 (must fix before replacement Stage-A freeze).** Neither the code nor
`PROVIDER_RESPONSE_RECOVERY_RULE.md` nor `PROVIDER_CANARY_CONTRACT.json` defines the
**third**, genuinely ambiguous outcome class the task explicitly asks to be attacked:
`invoke_provider()` itself raising, or the process dying, during or immediately after the
provider call — before a `ProviderSuccess` is ever returned to this module. Concretely:

- `execute_provider_once` writes `intent.json` with a **static** field
  `"processing_state": "INTENT_PERSISTED_BEFORE_PROVIDER_CALL"` and never updates it. There
  is no marker written immediately before or during the call (e.g. a
  `"PROVIDER_CALL_IN_FLIGHT"` state) that a later recovery process could use to distinguish
  "call never issued" from "call issued, outcome unknown."
- If the local process is killed (crash, OOM, power loss) after `success = invoke_provider()`
  is entered but before it returns and before `response_writer` completes, **no file at all**
  records that an attempt was made — not `provider-response.json` (not yet written), not
  `terminal-unpersisted-provider-success.json` (that marker is only written from the
  `except` block around `response_writer`, which never runs if the process itself dies
  rather than the call raising a catchable Python exception). The on-disk state
  (`intent.json` present, nothing else) is then indistinguishable from "never attempted,"
  even though the provider may have already processed — and possibly billed and
  logged — the request.
- Nothing in this module or in `execute_provider_once`'s only caller-visible contract
  prevents a future orchestration script from allocating a **new** `request_root` for the
  same logical event and calling `execute_provider_once` again in that ambiguous state
  (the module only refuses to reuse the *same* `request_root`'s `intent.json`; it has no
  concept of "this logical event already had an attempt at an unknown outcome").
- `PROVIDER_CANARY_CONTRACT.json`'s `retry_rule.retryable_only` includes `"transport
  failure"` as a category, and `semantic_or_local_failure_retryable: false` correctly rules
  out retrying after a *local* processing failure — but it does not say whether a
  client-side **timeout** (request submitted, response not received in time, provider
  processing status genuinely unknown) counts as a retryable "transport failure" or as an
  unretryable ambiguous outcome. A reasonable implementer could read "transport failure"
  broadly enough to retry after a timeout, which is exactly the scenario where a second
  provider call risks double inference against the same logical event.
- I grepped every cycle-2 document, the implementation, and the tests for "timeout,"
  "ambiguous," "connection drop," "process dies," "partial write," and "unknowable" — zero
  matches anywhere. This is not merely under-tested; it is unspecified.

**Required correction:** extend `PROVIDER_RESPONSE_RECOVERY_RULE.md` (and, ideally, the
apparatus itself) with an explicit rule for "provider call issued, outcome undetermined"
that is at least as conservative as the unpersisted-success rule — e.g., any
`request_root` whose `intent.json` exists but which has neither a `provider-response.json`
nor a `terminal-unpersisted-provider-success.json` must be treated as **terminal and
unrecoverable**, never eligible for a fresh provider call under a new or the same
`request_root`, and the canary/recovery contract should explicitly classify a client-side
timeout as this ambiguous case rather than as a retryable transport failure. This does not
require redesigning the module; it requires closing a real, currently-open decision that
the candidate has not yet made, and ideally a pre-call "in-flight" marker so the state is
mechanically detectable rather than relying on a documentation convention a future
implementer must remember unprompted.

This finding does **not** mean the cycle-1 mechanism can recur (§4 confirms it structurally
cannot); it means a *different*, real double-inference/ambiguity risk remains open in
exactly the area the candidate claims to have closed ("recovery never causes duplicate
inference," "ambiguous provider outcomes fail conservatively").

## 8. Persistence atomicity — **P2 (nonblocking)**

`_atomic_write_new` uses temp-file-then-rename and refuses to overwrite either the target or
a stale leftover temp file — a crash mid-write leaves an orphaned `.tmp` file that trips a
loud `FileExistsError` on the next attempt rather than being silently treated as complete or
silently clobbered. Reload validation exists via the hash check in `_process_persisted`
(and, structurally, truncated JSON would fail to parse before even reaching the hash
comparison). This distinguishes complete recoverable responses from partial/corrupt ones
without guessing, for ordinary process-crash scenarios. No explicit `fsync`/`os.fsync` call
exists before or after rename, so true power-loss durability (rename visible in the
filesystem journal before content is flushed, filesystem-dependent) is not guaranteed. Per
the task's own instruction not to demand enterprise-grade transactional durability, I
classify this **P2** — worth a one-line note in the recovery-rule document about the
durability model's scope, not a blocker.

## 9. Canary isolation — **CLOSED**

`PROVIDER_CANARY_CONTRACT.json`'s `canary_input` is a single synthetic record
(`source: "synthetic-canary"`, `value: "unavailable"`) under an explicit watermark
("SYNTHETIC NON-STUDY TRANSPORT CANARY — NO RQ2 EVENT EVIDENCE"); `excluded_content`
explicitly lists all 25 T0 presentations, all Tn/reconstruction evidence, experimental event
identities, and experimental ground truth. `competence_or_correctness_evaluated: false` and
`diagnostic_content_can_change_pass_fail: false` are both asserted, and I found no code path
anywhere in `qualification_apparatus.py` or the cycle-2 documents that would feed canary
diagnostic content into the event manifest, the competence gate, or any scientific metric —
the canary's own test fixture (`_output()` in the test file) similarly uses only synthetic
"widget"/"canary" content. Model, API surface (`generativelanguage.googleapis.com/v1beta:
generateContent`), response schema (hash-pinned to the same frozen
`_diagnostic_schema()`), and generation configuration match the qualification contract, so
the canary genuinely exercises the real parsing/normalization/persistence/reload/plumbing
path, not a stub.

## 10. Canary retry semantics — **mostly CLOSED; shares Finding A's ambiguity**

`semantic_or_local_failure_retryable: false` unambiguously forbids a second canary call
merely because local processing (schema/resolver/grader) failed after a successful
response — this directly satisfies the task's explicit requirement and is consistent with
the apparatus's actual behavior (`recover_persisted_response` cannot reach the provider).
`retryable_only` correctly scopes retries to explicit transient HTTP statuses and generic
"transport failure." The unresolved piece is definitional, not procedural: whether an
ambiguous timeout counts as "transport failure" — see Finding A. I did not find any language
suggesting a second call could occur for a reason other than a strictly transient,
pre-response transport condition, but the boundary of that condition is not precisely drawn.

## 11. Canary sequencing — **CLOSED**

The required order in `STAGE_A_REPLACEMENT_CANDIDATE.md` (independent review → new Stage-A
freeze → execute the frozen canary exactly once → only after PASS, the one-time 25-event T0
gate) is coherent and matches the task's description. `adaptive_tuning_permitted: false` and
`diagnostic_content_can_change_pass_fail: false` explicitly forbid using canary output to
tune prompts, schema, grader, competence gate, model choice, or scientific metrics. I found
no document anywhere permitting scientific-content tuning after seeing canary output; the
canary contract's own `pass_criteria` list is entirely apparatus-focused (persistence,
reload-hash-identity, schema validity, plumbing execution, absence of experimental
evidence) — none of it references diagnostic correctness or content quality.

## 12. Scientific-semantic diff — **independently confirmed 0**

I did not rely on `CHANGE_CLASSIFICATION.json`'s self-report. `git status --short` shows the
entire cycle-2 change set consists exclusively of **new, untracked files**
(`research/rq2/cycles/`, `src/evidence_packets/rq2/qualification_apparatus.py`,
`tests/unit/test_rq2_qualification_apparatus.py`) — there is not a single modified ("M")
entry anywhere in the working tree relative to `HEAD` (`8fc13dd`, which already contains the
frozen Stage-A scientific contract and the failed-qualification record). Since nothing
pre-existing was edited, the scientific-semantic diff is 0 by construction, not merely by
hash-equality bookkeeping. This is independently corroborated by direct hash recomputation
of the two components most likely to silently encode scientific behavior
(`event_manifest.py`'s regenerated manifest and `finalize_primary.py`) — see §13. No
research-question, event-manifest, treatment, renderer/prompt/schema, grader, resolver,
correctness-definition, outcome, materiality, guardrail, exact-test, competence-gate,
model-selection, SQL-boundary, timing-disclosure, or finalizer content differs from the
Stage-A-frozen record.

## 13. Manifest/finalizer identities — **independently reconfirmed, all match**

| Item | Cited | Independently recomputed | Match |
|---|---|---|---|
| Event manifest file SHA-256 | `3460543527ecb2e47afe2cf8ad3e9f62e932ca499467e17243fc193498fdc0fc` | same | ✓ |
| Canonical manifest hash | `sha256:64e225733987227bcb379150c37edca6c05c43be5ae2e94e842fb0adb67a8f9d` | same | ✓ |
| Finalizer SHA-256 | `e8bbfc010c88e199724565c599525be771679df53461af857e5636e7c9d4c8b8` | same | ✓ |
| `qualification_apparatus.py` SHA-256 | `446c7e8d7f2116f8ce31412e31ac95951664d26e3d4eb71b7e7e50328fd6a300` (per `COMPONENT_HASHES.json`) | same | ✓ |
| Test module SHA-256 | `68214c9d83cded8c0cda8ccae40f8f1635ef7bd708370a01aff97e9c713923a1` | same | ✓ |
| `build_manifest()` fresh regeneration | — | byte-identical to shipped `DBT_EVENT_MANIFEST.json` after JSON normalization | ✓ |

## 14. Test adequacy — mostly sound; two coverage gaps (Findings B, C — P2)

The 6 apparatus tests genuinely exercise properties, not just implementation details:
`test_json_normalization_repairs_exact_tuple_array_boundary` reproduces the actual original
failure and proves the fix on all four nested array fields in one assertion chain; the
parametrized `[schema, resolver, grader]` test proves persist-before-process, single
provider invocation across a failure-then-recovery cycle (`calls == 1` asserted after
recovery), and canonical-equivalent replay content; the unpersisted-success test proves
terminality and unrecoverability; the byte/canonical-equivalence test proves persisted
content matches source and the normalized hash is self-consistent.

**Finding B — P2.** No test exercises the hash-mismatch branch in `_process_persisted`
(`if actual_hash != expected_hash: raise ValueError(...)`) — i.e., no test corrupts or hand-
edits a persisted `provider-response.json` and confirms `recover_persisted_response` rejects
it. The code path exists and was read directly and confirmed correct, but the specific
"replay cannot substitute a manually edited diagnostic" property the recovery rule promises
has no regression test.

**Finding C — P2.** No test exercises ambiguous/ordering states: a stale orphaned
`.tmp` file (the `_atomic_write_new` stale-temp guard), a request_root left with only
`intent.json` and nothing else (Finding A's crash-window state), or a decode-stage failure
on the very first `_process_persisted` call (see note below). These are the direct
regression-test counterparts of Finding A/the atomicity discussion and should accompany
Finding A's contract correction, not be treated as a separate blocker.

**Minor implementation note (P2, folds into Finding C):** in `_process_persisted`, the line
`normalized = normalize_diagnostic_output(decode(response_text))` — the `decode()` call used
to build `normalized` — executes **before** the `try/except` block that wraps schema/
resolver/grader execution. A decode-stage failure (e.g. the persisted response's text is not
valid JSON, or lacks the expected Gemini envelope) would therefore propagate as a raw,
unwrapped exception rather than being recorded as a `processing-attempt-NNN.json` and raised
as `LocalProcessingFailure`, unlike every other local-processing failure. The underlying
provider response remains safely persisted and immutable regardless (this does not
reintroduce any evidence-loss risk), but the audit trail's promise of recording every local
processing failure uniformly is not quite met for this one sub-case. Worth tightening
(widen the `try` to include the `decode()`/`normalize_diagnostic_output()` call) before or
shortly after freeze; not scientifically material.

No test in this module was found to merely assert an implementation detail without proving
an intended property — the existing 6 are all property-oriented.

## 15. New P0/P1 findings

- **Finding A (P1).** Ambiguous provider-outcome / crash-during-call-window handling is
  unspecified in code, recovery rule, and canary contract alike (§6-7, §10). Must be closed
  — by an explicit conservative rule (and ideally a pre-call in-flight marker) — before the
  replacement Stage-A candidate is frozen, since this is precisely the class of risk cycle 2
  exists to close and it is not yet closed for this one sub-case.

No P0 finding. No other new P1 finding.

## 16. Remaining P2/P3 findings

- **P2 (Finding B).** No regression test for persisted-response hash-mismatch rejection.
- **P2 (Finding C).** No regression test for stale-temp-file detection, the Finding-A crash
  window state, or a decode-stage failure on first processing; the decode-call's placement
  outside the `try/except` should be tightened for full audit-trail uniformity.
- **P2.** No `fsync` before/after atomic rename; acceptable for the stated non-enterprise-
  grade durability bar, but worth a one-line documented limitation (§8).
- **P3.** `normalize_json_value` does not pass `allow_nan=False`; immaterial to the actual
  `DiagnosticOutput` schema (confidence is always finite) but a minor hardening opportunity
  if the schema ever admits an unbounded float field.

## 17. Whether prior scientific closure remains applicable

Yes. No apparatus change in cycle 2 alters model output meaning, reprocesses outputs under a
changed grader/schema, permits prompt tuning via the canary, or discards evidence used by
grading — normalization is a pure container-type transform (tuple→list) that is
value-and-order-preserving (§3), the schema/grader/resolver/renderer are byte-identical to
the Stage-A-frozen versions (§12-13), and the canary is contractually and mechanically walled
off from all scientific content (§9-11). Replacement Stage A may reuse the existing
scientific closure review (`research/rq2/INDEPENDENT_CLOSURE_REVIEW.md`) unchanged; this
apparatus review is an addendum to it, not a replacement.

## 18. Replacement Stage-A freeze readiness

Not yet a clean PASS. Cycle 1 is properly closed (§1); the original tuple/array defect is
genuinely reproduced and fixed, and cannot recur through the mechanism that caused it (§2-4);
provider-response capture now durably precedes fallible local interpretation (§4-5);
recovery cannot cause duplicate inference **for the two cases the candidate actually
defines** (§6); the canary is synthetic, isolated, and cannot be used for scientific tuning
(§9-11); the scientific-semantic diff is independently confirmed at exactly 0 (§12); every
cited hash/invariant holds (§13). The one open item is Finding A (P1): ambiguous
provider-outcome handling during/after the call itself, before any response is captured,
is not yet defined precisely enough to guarantee "ambiguous outcomes fail conservatively" in
every case the task's own threat model raises — this is a real, not hypothetical, gap in
exactly the property this candidate exists to establish.

## 19. RC1 integrity

Re-ran RC1's own `integrity()` function live in this session:
`attested_components_matching: 25/25`, `semantic_drift: false`,
`unit_01_sql_matches_frozen_commit: true`, `scenario_classes: 12`, `planned_pairs: 60`,
`planned_requests: 120`, `unique_pair_ids: 60`, `study_plan_sha256` matches the frozen value,
`passed: true`. Matches `CANDIDATE_VALIDATION.json`'s `rc1` block exactly.

## 20. Tests/checks run

- `pytest tests/unit/test_rq2_qualification_apparatus.py -v` — 6/6 passed.
- `pytest` targeted RQ2 suite (event manifest, fixture validation, primary finalizer,
  qualification apparatus) — 48/48 passed.
- `pytest tests/unit -q` (full suite) — 195/195 passed.
- `ruff check` scoped to all RQ2 paths including the new apparatus module and test — clean,
  no findings.
- `git diff --check` on the untracked cycle-2 tree (via `git add -N` on exactly the new
  paths, then `git reset` on the same explicit pathspec, not a bare reset) — zero warnings;
  git state verified unchanged afterward.
- Deterministic event-manifest regeneration — `build_manifest()` re-run live, JSON-
  normalized, byte-identical to the shipped manifest.
- Candidate validation — every field in `CANDIDATE_VALIDATION.json` cross-checked against
  live recomputation (hashes, test counts, RC1 block) with no discrepancy found.
- RC1 integrity — re-run live, passed, matches historical record.
- Root-cause reproduction and normalization edge-case attack — executed directly in this
  session against the real `DiagnosticOutput`/`_diagnostic_schema()` (§2-3).

## 21. Git status

Working tree contains only the pre-existing cycle-2 untracked additions
(`research/rq2/cycles/`, `src/evidence_packets/rq2/qualification_apparatus.py`,
`tests/unit/test_rq2_qualification_apparatus.py`) plus this review artifact. No tracked file
was modified by this review. The `git add -N`/`git diff --check`/`git reset` sequence used
an explicit pathspec on both the add and the reset this time, so no other index state was
disturbed (unlike the prior review's incidental rename-unstaging, which is not repeated
here since there was no pre-existing staged content in this session).

## 22. Artifact path

`research/rq2/cycles/cycle-2/INDEPENDENT_APPARATUS_REVIEW.md`

## 23. Exact items required before replacement Stage-A freeze

1. **(P1, required)** Add an explicit, conservative rule to
   `PROVIDER_RESPONSE_RECOVERY_RULE.md` (and, ideally, a corresponding mechanical marker in
   `qualification_apparatus.py`) covering the case where a provider call was issued and its
   outcome is undetermined (timeout, connection drop, or local process death between call
   issuance and response persistence): such a request must be treated as terminal/
   unrecoverable, never eligible for a fresh provider call under the same or a new
   request_root, exactly mirroring the existing unpersisted-provider-success rule. Update
   `PROVIDER_CANARY_CONTRACT.json`'s `retry_rule` to state explicitly whether a client-side
   timeout falls inside or outside "transport failure."
2. (P2, recommended before or shortly after freeze, not strictly blocking) Add regression
   tests for persisted-response hash-mismatch rejection (Finding B) and for the Finding-A
   ambiguous state once its rule is written (Finding C); widen the `try/except` in
   `_process_persisted` to include the `decode()` call.

Item 1 is the only P1. Nothing else found in this review blocks freezing the apparatus
component of replacement Stage A once item 1 is addressed.

`RQ2_APPARATUS_REVIEW_REQUIRES_CORRECTION`
