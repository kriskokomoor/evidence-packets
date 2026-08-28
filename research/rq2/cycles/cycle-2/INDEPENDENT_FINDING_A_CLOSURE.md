# RQ2 cycle-2 Finding A — independent closure review

Status: **CLOSURE REVIEW — REPLACEMENT STAGE A NOT FROZEN — NO CANARY, QUALIFICATION,
RECONSTRUCTION-ARM, OR PRIMARY INFERENCE AUTHORIZED BY THIS DOCUMENT**
Reviewer stance: independent, read-only, adversarial verification, narrowly scoped to
Finding A (ambiguous provider outcome) from
`research/rq2/cycles/cycle-2/INDEPENDENT_APPARATUS_REVIEW.md`. No LLM inference was
executed. No provider canary was run. RC1 was not modified. RQ2 scientific semantics were
not modified. Already-closed findings from the prior apparatus review (root-cause fix,
normalization, persistence ordering, provider-response immutability, canary isolation,
scientific-diff, hash identities) were spot-checked for continued validity but not
re-litigated from scratch.

## 1. Finding-A status: **CLOSED**

The remediation is not merely descriptive — it is implemented as a materially new,
independently verifiable state machine (`ProviderCallState`,
`ExecutionClassification`, `_record_state`, `classify_persisted_attempt`,
`reconcile_after_restart`, `execute_with_bounded_retry` in
`src/evidence_packets/rq2/qualification_apparatus.py`), covered by 11 new regression
tests (17 total, up from 6), and reflected consistently across the recovery-rule prose and
the canary contract's retry rule. Every sub-requirement of the original finding — a
conservative default, a materially distinguishing state model, durable in-flight marking,
mechanical failure classification, and canary/qualification retry bounding — is present in
the code, not just asserted in a document, and I independently exercised or read every path
described below rather than trusting the remediation's own summary.

## 2. Consumption-rule verification

The rule "once provider submission may have occurred, the event is consumed unless positive
evidence proves inference definitely did not occur" is enforced by default, not by
allow-listing danger: in `execute_provider_once`, the `except` clause around
`invoke_provider()` treats **any** exception as `AmbiguousProviderOutcome` (recording
`OUTCOME_AMBIGUOUS`, `event_consumed=True`, `provider_retry_permitted=False`) **unless** the
raised exception is specifically `DefinitelyNotExecuted` — a distinct, narrowly-scoped
exception type that only the invocation layer itself may raise, and only when it holds
affirmative evidence. This is the conservative-by-default design the task asks for: an
unrecognized or novel failure mode defaults to the safe (ambiguous/consumed) branch, not the
retryable one. `PROVIDER_RESPONSE_RECOVERY_RULE.md` states explicitly: "The provider adapter
may emit `DEFINITELY_NOT_EXECUTED` only when returned evidence affirmatively establishes a
pre-inference rejection," and "The canary and qualification use this same classification,"
and "The same consumption rule applies to later one-shot primary requests whose frozen
contract prohibits duplicate inference" — covering all three contexts named in the task
(canary, T0 qualification, later one-shot study inference) with one shared mechanism rather
than three separately-asserted policies.

## 3. State-machine verification

`ProviderCallState` (`PREPARED`, `NOT_SENT`, `SUBMISSION_ATTEMPTED`,
`DEFINITIVELY_REJECTED_PRE_INFERENCE`, `RESPONSE_RECEIVED`, `RESPONSE_PERSISTED`,
`OUTCOME_AMBIGUOUS`, `LOCAL_PROCESSING`, `COMPLETE`) exactly covers the requested state set
(the task's "PREPARED / NOT_SENT" collapses two genuinely distinct states here, which is a
strict refinement, not a deviation). I traced the linear control flow in
`execute_provider_once`/`_process_persisted` and confirmed each state is written at the
correct point and that the sequence is baked into unconditional, non-branching code — there
is no code path that writes states out of order. `classify_persisted_attempt` derives a
classification purely from which state files exist on disk (evidence-priority, not
most-recent-wins: `DEFINITIVELY_REJECTED_PRE_INFERENCE` is checked first and overrides an
earlier `SUBMISSION_ATTEMPTED` marker even though both may be present for the same attempt).
I confirmed by direct code inspection that no path can produce a state set from which
`DEFINITIVELY_REJECTED_PRE_INFERENCE` and any of `RESPONSE_RECEIVED`/`RESPONSE_PERSISTED`
both derive for one attempt: `invoke_provider()` either raises (leading only to rejection or
ambiguous branches) or returns (leading only to the response-received branch) — these are
mutually exclusive by construction, so silent regression from an executed/ambiguous state
back to a retryable pre-submission classification is structurally impossible, not merely
untested.

## 4. In-flight-marker verification

`_attempt_identity()` requires `event_id`, `attempt_number`, `requested_provider`,
`requested_model`, `request_payload_sha256`, and `attempt_uuid` on every persisted intent and
every state record (raising `ValueError` if any is missing); `_record_state` additionally
stamps `recorded_at_utc` and an `immutable: True` flag, and writes via `_atomic_write_new`
(refuses to overwrite an existing target or a stale temp file) to a sequentially-numbered,
never-reused filename. This durably satisfies every field the task lists (identity, attempt
number, provider/model, payload hash, timestamp, attempt UUID, state) before any provider
call is made — `PREPARED` and `SUBMISSION_ATTEMPTED` are both persisted, with
`SUBMISSION_ATTEMPTED` written immediately before `invoke_provider()` is entered.

Crash/restart scenarios (task §3, A-D), verified directly:

- **A — crash before submission marker.** If only `intent.json`+`PREPARED` exist (no
  `SUBMISSION_ATTEMPTED`), `classify_persisted_attempt` returns `DEFINITELY_NOT_EXECUTED`
  (confirmed live by `test_restart_before_submission_marker_remains_definitely_not_executed`,
  which constructs exactly this state and asserts the classification). Matches expected
  behavior: retry remains possible in principle (though see §7 on how retry is actually
  re-attempted).
- **B — crash after submission marker, before response persistence.** `SUBMISSION_ATTEMPTED`
  present, nothing from the executed set present → `AMBIGUOUS_EXECUTION_STATUS`
  (confirmed by `test_crash_marker_reconciles_to_persisted_ambiguity_without_invocation`,
  which constructs exactly this state and calls `reconcile_after_restart` — idempotently,
  called twice, confirmed to write `OUTCOME_AMBIGUOUS` exactly once). Matches "ambiguous;
  consumed; no retry."
- **C — response received, persistence fails.** `RESPONSE_RECEIVED` is recorded
  synchronously right after `invoke_provider()` returns, before `response_writer` is even
  attempted — so a persistence failure leaves `RESPONSE_RECEIVED` on disk, which
  `classify_persisted_attempt` maps to `DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED`
  (consumed, never retried — confirmed by
  `test_unpersisted_provider_success_is_terminal_and_not_recoverable`, which also confirms
  `recover_persisted_response` raises `FileNotFoundError` afterward). Matches "consumed; no
  retry."
- **D — complete response persisted, then local processing fails.** `RESPONSE_PERSISTED`
  and `LOCAL_PROCESSING` are both recorded before validation/resolver/grader run; a failure
  there raises `LocalProcessingFailure` and permits only `recover_persisted_response` (no
  `invoke_provider` parameter exists on that function — structurally cannot reach a
  provider). Confirmed via the parametrized
  `test_provider_response_precedes_processing_and_local_recovery_never_reinvokes`
  (`schema`/`resolver`/`grader` failure stages), which asserts the invocation-counter stays
  at 1 across a failure-then-recovery cycle. Matches "local deterministic recovery only; no
  provider retry."

All four crash scenarios were independently traced through the actual code paths, not
inferred from the recovery-rule prose alone, and each maps to its expected outcome exactly.

## 5. Timeout classification — **CLOSED**

`test_post_submission_transport_unknown_is_ambiguous_and_consumed` directly raises
`TimeoutError("provider timed out")` from `invoke_provider()` and asserts
`AmbiguousProviderOutcome` is raised, `classify_persisted_attempt` returns
`AMBIGUOUS_EXECUTION_STATUS`, and the latest state record carries `event_consumed: true`,
`provider_retry_permitted: false`. `PROVIDER_CANARY_CONTRACT.json`'s `retry_rule` now
states this in contract form:
`"generic_timeout_connection_loss_or_unknown_http_outcome_retryable": false` and
`"retryable_only": ["DEFINITELY_NOT_EXECUTED"]` — this directly closes the specific
ambiguity my prior review flagged (whether a client-side timeout counted as a retryable
"transport failure"). It no longer does, unambiguously, in both code and contract.

## 6. Connection-drop classification — **CLOSED**

The same test is parametrized with `ConnectionResetError("connection dropped")` and asserts
identical behavior (ambiguous, consumed, `calls == 1`, no retry). I additionally confirmed
`test_ambiguity_mechanically_prevents_second_provider_invocation` exercises this through the
actual `execute_with_bounded_retry` orchestration path (not just the lower-level
`execute_provider_once`), configured with `maximum_retries=1`, and confirms `calls == 1` —
i.e., even though a retry budget was available, the retry loop's own `except` clause only
catches `DefinitelyNotExecuted` and lets `AmbiguousProviderOutcome` propagate immediately,
so the configured retry budget is never consulted for an ambiguous outcome.

## 7. Restart classification — **CLOSED, with one scoping note (not a defect)**

`reconcile_after_restart` takes no `invoke_provider` argument at all — it is structurally
incapable of calling a provider, so "restart cannot automatically invoke the provider again"
holds by construction for this function, not merely by convention. Both restart tests
(scenario A and B above) independently confirm its output.

**Scoping note, not a finding:** `execute_with_bounded_retry`, if a fresh process attempted
to resume `attempt-NNN` after a crash without first calling `reconcile_after_restart`, would
hit `_atomic_write_new`'s refusal to overwrite the already-existing `intent.json` and raise a
raw `FileExistsError` — which is **not** `DefinitelyNotExecuted`, so the retry loop's except
clause does not catch it, and the loop halts immediately with a loud, unhandled error rather
than silently retrying or silently skipping to a new attempt number. This is the correct
conservative failure mode for a primitives-level module (force operator attention rather
than paper over an unreconciled crash), and it structurally prevents an automatic
double-invocation on naive resumption. It does mean that fully automatic resumption after a
crash requires an orchestration layer (not yet written, out of this candidate's scope, same
as noted in the prior apparatus review) to call `reconcile_after_restart` and allocate a
fresh attempt path before retrying — a reasonable and arguably desirable requirement for a
human-in-the-loop checkpoint after any qualification/canary crash, not a gap in the
primitives themselves.

## 8. Response-persistence-failure classification — **CLOSED**

Unchanged from the prior review and reconfirmed: `execute_provider_once` catches only the
`response_writer` call specifically (not `invoke_provider`), writes
`terminal-unpersisted-provider-success.json` with `event_consumed: true`,
`provider_rerequest_permitted: false`, `qualification_status: "INCOMPLETE_INVALID"`, and
raises `UnpersistedProviderSuccess`, which — like `AmbiguousProviderOutcome` — is not caught
by `execute_with_bounded_retry`'s retry clause. `recover_persisted_response` on such a
request_root correctly raises `FileNotFoundError` (no `provider-response.json` exists).

## 9. Canary retry verification — **CLOSED**

`PROVIDER_CANARY_CONTRACT.json` was rewritten with `ambiguous_outcome_result:
"INCOMPLETE_INVALID_STAGE_A_CYCLE_MUST_CLOSE"` and the `retry_rule` block described in §5.
`test_retry_loop_retries_only_definitely_not_executed[canary]` and
`test_ambiguity_mechanically_prevents_second_provider_invocation[canary]` exercise the
canary case specifically (via the `request_kind` parametrization feeding into
`make_attempt_intent`), confirming: local failure after a successful response → recovery
only (unchanged from before); persistence failure → consumed, no retry; ambiguous transport
outcome → consumed, no retry, even with retry budget configured. `pass_criteria` in the
canary contract contains no diagnostic-correctness-dependent condition, consistent with the
already-closed canary-isolation finding.

## 10. Qualification retry verification — **CLOSED**

`PROVIDER_RESPONSE_RECOVERY_RULE.md` states explicitly: "For each of the 25 T0 qualification
events, a definitely-not-executed failure may use only the already frozen transient retry
allowance. An ambiguous execution consumes that event, invalidates the qualification, and
closes the Stage-A cycle; no replacement or substitution is permitted." This directly
answers the task's requirement that no event may be resent after an ambiguous outcome,
replaced, substituted, or silently skipped while still claiming a valid 25-event gate — an
ambiguous consumption on any one of the 25 T0 events invalidates the entire qualification,
not just that one event, which is the correct (and more conservative than minimally
required) behavior for a fixed one-time 25-event gate. The `qualification`-parametrized
variants of the two retry tests (§6, §9) exercise the identical underlying mechanism that
would back the real 25-event qualification runner (which does not yet exist as a separate
script — same scoping note as the prior apparatus review: the shared primitives are what's
being certified here, and both the canary and the eventual qualification runner are
expected to call them identically, which the parametrization directly demonstrates).

## 11. Test adequacy

All 11 new tests are property-oriented, not vacuous:

| Requirement | Test | Assessment |
|---|---|---|
| Timeout after submission → no retry | `test_post_submission_transport_unknown_is_ambiguous_and_consumed[error0]` | Genuine: asserts exception type, classification, and consumed/no-retry flags |
| Connection loss after submission → no retry | same test, `[error1]` | Same |
| Restart with in-flight marker → no retry | `test_crash_marker_reconciles_to_persisted_ambiguity_without_invocation` | Genuine; idempotency also checked (called twice, one `OUTCOME_AMBIGUOUS` record) |
| Explicit pre-inference rejection → retry-eligible | `test_explicit_pre_inference_rejection_is_the_only_post_marker_retry_class` | Genuine |
| Pre-invocation local failure → definitely not executed | `test_local_failure_before_invocation_is_definitely_not_executed` | Genuine; asserts `calls == 0` |
| Persisted response → local recovery only | `test_provider_response_precedes_processing_and_local_recovery_never_reinvokes` (×3) | Carried over, genuine |
| Response persistence failure → consumed/no retry | `test_unpersisted_provider_success_is_terminal_and_not_recoverable` | Carried over, genuine |
| Ambiguous attempt mechanically prevents second invocation | `test_ambiguity_mechanically_prevents_second_provider_invocation` (×2) | Genuine; asserts `calls == 1` despite configured retry budget |
| Canary retry bounded by classification | `[canary]` parametrizations | Genuine |
| Qualification retry bounded by classification | `[qualification]` parametrizations | Genuine |
| Hash mismatch rejection | `test_persisted_response_hash_mismatch_blocks_recovery` | **New**; directly tampers with persisted content and confirms rejection — closes Finding B from the prior apparatus review |

One methodological note, not a defect: `test_crash_marker_reconciles_to_persisted_ambiguity_without_invocation`
and `test_restart_before_submission_marker_remains_definitely_not_executed` construct crash
state by calling the module's own private functions (`apparatus._atomic_write_new`,
`apparatus._record_state`) directly rather than through the public API, because simulating
an actual process crash mid-attempt cannot otherwise be done in a unit test. This is
implementation-coupled by necessity, not a sign of a hollow test — it exercises the same
on-disk format and the same `classify_persisted_attempt`/`reconcile_after_restart` functions
a real crash would leave behind, and I found no test in this set that merely asserts an
implementation detail without proving one of the task's named properties.

## 12. Scientific-semantic diff — **independently reconfirmed 0**

`git status --short` shows the entire remediation is contained within the three already-new,
previously-untracked paths (`research/rq2/cycles/`, `qualification_apparatus.py`,
`test_rq2_qualification_apparatus.py`) — no pre-existing tracked file was modified. I
independently recomputed the SHA-256 of both files `COMPONENT_HASHES.json` classifies as
"inherited scientific contract"/"inherited scientific inventory" —
`research/rq2/freeze/STAGE_A_FREEZE_RECORD.json` (`25a8583d...`) and
`STAGE_A_COMPONENT_HASHES.json` (`9cd4a1d4...`) — and both match exactly, byte-for-byte,
what was recorded before this remediation and in the prior apparatus review. The finalizer
(`e8bbfc01...`) and event manifest (file and canonical hashes) are likewise unchanged. Since
the research question, event set, manifest, T0/Tn intervention, prompts, schema, grader,
resolver, correctness definition, competence gate, thresholds, sole-model rule, and
finalizer scientific logic all live inside these unchanged, hash-verified files, the
scientific-semantic diff is 0, independently confirmed by content hash rather than by trust
in `CHANGE_CLASSIFICATION.json`'s self-report (which also states 0 and is now consistent
with direct verification).

## 13. Manifest/finalizer identities — all independently reconfirmed

| Item | Cited | Recomputed | Match |
|---|---|---|---|
| Manifest file SHA-256 | `3460543527ecb2e47afe2cf8ad3e9f62e932ca499467e17243fc193498fdc0fc` | same | ✓ |
| Canonical manifest hash | `sha256:64e225733987227bcb379150c37edca6c05c43be5ae2e94e842fb0adb67a8f9d` | same | ✓ |
| Finalizer SHA-256 | `e8bbfc010c88e199724565c599525be771679df53461af857e5636e7c9d4c8b8` | same | ✓ |
| `build_manifest()` regeneration | — | byte-identical to shipped manifest after JSON normalization | ✓ |
| `qualification_apparatus.py` | `8e47920687626cefcee861569d132b97933f865ea8d238059f48701aea8262cd` (per `COMPONENT_HASHES.json`) | same | ✓ |
| `test_rq2_qualification_apparatus.py` | `5a0cfeb5e7508bb00bb47189904bf3732b4afde8804534e4d200a22bc4d1fb19` | same | ✓ |
| `PROVIDER_CANARY_CONTRACT.json` | `eb7175e26fa1bb9630bdbec48f0b10be41c470c110f7b135df1992411fd0e0f9` | same | ✓ |
| `PROVIDER_RESPONSE_RECOVERY_RULE.md` | `7610ee663ff145af651abb28d0b479bf2c57511b2526d42eb54bafdc9664953a` | same | ✓ |
| `STAGE_A_FREEZE_RECORD.json` (inherited, unchanged) | `25a8583d09ecd0f06a7650f332a533fc2542d31f225414a1d2077ee24d71df3e` | same | ✓ |
| `STAGE_A_COMPONENT_HASHES.json` (inherited, unchanged) | `9cd4a1d42d59238f194e41162a8d1b6446c572f89b3342e5371f6168ffe9faca` | same | ✓ |

## 14. Remaining P0/P1: **none**

Finding A is closed. No new P0 or P1 finding was identified in this review.

## 15. Remaining P2/P3 — reassessed, none escalated

The three previously-reported nonblocking items were re-examined against whether they now
undermine one-shot inference integrity, response recoverability, scientific validity, or
freeze readiness. None do:

- **No `fsync`/`os.fsync` before or after atomic rename (P2).** Now explicitly and honestly
  disclosed in `PROVIDER_RESPONSE_RECOVERY_RULE.md` itself ("Directory/file `fsync`
  hardening for sudden power loss remains an explicitly deferred P2 apparatus improvement
  and is not claimed by this candidate"). Atomic rename still fully protects ordinary
  process-crash recovery (the actual threat model exercised by all crash tests in this
  review), and the hash-mismatch check — now regression-tested — independently catches a
  corrupted/truncated response on reload regardless of the write mechanism. Does not
  undermine integrity for the process-crash scenarios this candidate targets; remains a
  named, scoped limitation for true power-loss durability, which the task itself says not to
  demand. **Nonblocking.**
- **Stale-temporary-file / decode-stage audit coverage (P2/P3).** The `_atomic_write_new`
  stale-temp-file guard remains structurally correct (read directly, unchanged since the
  prior review) but still has no dedicated regression test. The `decode()` call used to
  build `normalized` inside `_process_persisted` still sits just outside the `try/except`
  that wraps schema/resolver/grader failures, so a decode-stage failure on a freshly
  persisted response would raise a raw exception rather than a `LocalProcessingFailure` with
  a processing-attempt record. In both cases the underlying provider response remains
  durably persisted and hash-verified regardless of whether decode succeeds — no evidence
  is lost, no double-inference risk is created, and no scientific validity is affected. This
  is a minor audit-trail-completeness gap, unchanged since the prior review, not a new or
  escalating one. **Nonblocking.**
- **Non-finite JSON-number hardening (P3).** `normalize_json_value` still does not pass
  `allow_nan=False` to `json.dumps`. Immaterial to the actual `DiagnosticOutput` schema
  (`confidence` is always a normal finite float in practice); explicitly disclosed as a
  deferred P3 item in the recovery-rule document. **Nonblocking.**

None of the three items bear on the ambiguous-provider-outcome property Finding A concerns,
and none were found to have grown in scope or severity since the prior review.

## 16. Prior scientific closure remains applicable

Yes, unchanged from the prior apparatus review's conclusion. Nothing in this remediation
round touches model output meaning, grader/schema semantics, canary-to-scientific-content
paths, or evidence used by grading — confirmed independently via the unchanged content
hashes in §12-13, not merely by the candidate's own classification.

## 17. Replacement Stage-A freeze recommendation

All freeze-readiness conditions in the task's §12 are independently satisfied: Finding A is
fully closed; no P0/P1 remains; ambiguous provider outcomes fail conservatively by default
(unrecognized failures default to the safe branch); retry is gated on an affirmative,
narrowly-typed positive-evidence signal (`DefinitelyNotExecuted`), never on the absence of a
negative signal; the scientific-semantic diff is independently reconfirmed at 0; every cited
manifest/finalizer/component identity matches exactly; prior scientific closure remains
fully applicable; and the three remaining P2/P3 items are genuinely nonblocking on their own
stated terms, not escalated by this review. I found no reason to withhold a freeze
recommendation on apparatus grounds. (Freezing itself is out of this review's scope, per the
task's instructions, and is not performed here.)

## 18. RC1 integrity

Re-ran RC1's own `integrity()` function live in this session:
`attested_components_matching: 25/25`, `semantic_drift: false`,
`unit_01_sql_matches_frozen_commit: true`, `scenario_classes: 12`, `planned_pairs: 60`,
`planned_requests: 120`, `unique_pair_ids: 60`, `study_plan_sha256` matches the frozen value,
`passed: true`. Matches `CANDIDATE_VALIDATION.json`'s `rc1` block exactly.

## 19. Checks run

- `pytest tests/unit/test_rq2_qualification_apparatus.py -v` — 17/17 passed (matches
  `CANDIDATE_VALIDATION.json`'s claimed count exactly).
- Targeted RQ2 suite (event manifest, fixture validation, primary finalizer, qualification
  apparatus) — 59/59 passed.
- Full `tests/unit` suite — 206/206 passed.
- `ruff check` scoped to all RQ2 paths including the updated apparatus module and test —
  clean.
- `git diff --check` on the untracked cycle-2 tree (`git add -N` with explicit pathspec,
  then `git reset` on the same explicit pathspec) — zero warnings; git state verified
  unchanged afterward.
- Deterministic event-manifest regeneration — `build_manifest()` re-run live, JSON-
  normalized, byte-identical to the shipped manifest.
- Candidate validation — every hash and test count in `CANDIDATE_VALIDATION.json`
  cross-checked against live recomputation with no discrepancy.
- RC1 integrity — re-run live, passed, matches historical record.
- Direct code tracing of every crash/restart/ambiguity scenario named in the task (§3-10
  above), not limited to running the shipped tests.

## 20. Git status

Working tree contains only the pre-existing cycle-2 untracked additions
(`research/rq2/cycles/`, `src/evidence_packets/rq2/qualification_apparatus.py`,
`tests/unit/test_rq2_qualification_apparatus.py`) plus this new closure artifact. No tracked
file was modified by this review; no prior review artifact was altered.

## 21. Artifact path

`research/rq2/cycles/cycle-2/INDEPENDENT_FINDING_A_CLOSURE.md`

## 22. Exact next action

None required on the apparatus side. The candidate's own "Required order after review" in
`STAGE_A_REPLACEMENT_CANDIDATE.md` remains the correct next step: proceed to a new Stage-A
freeze with new apparatus-owned hashes and the same (unchanged, independently reconfirmed)
scientific hashes, then execute the frozen synthetic canary exactly once, then — only after
a canary PASS — separately authorize the one-time 25-event T0 competence gate. This review
does not perform any of those steps.

`RQ2_FINDING_A_CLOSED_WITH_NONBLOCKING_LIMITATIONS`
