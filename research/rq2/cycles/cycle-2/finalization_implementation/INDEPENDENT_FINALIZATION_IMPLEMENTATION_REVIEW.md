# Independent review of the frozen RQ2 finalization compatibility implementation

Date: 2026-09-01

Verdict: **PASS — FINALIZATION IMPLEMENTATION AUTHORIZED**

**The frozen implementation is authorized to execute deterministic finalization against
the immutable RQ2 primary run and produce the first RQ2 primary result.** This task did
not execute that finalization.

Reviewer stance: independent, read-only, adversarial verification of the implementation
layer only. I did not invoke a provider, run `finalization_compat.materialize()` or
`finalize_primary.finalize()` against the real primary run, mutate any apparatus/contract/
implementation file, or inspect any aggregate correctness value, discordant-pair direction,
effect size, exact-test statistic, or scientific verdict for the real RQ2 primary data
(none exists — see §8). I treated the prior existence of this implementation and its own
freeze attestation as a claim to verify, not as evidence of its own correctness, per this
task's explicit instruction.

## 1. Scope and method

Read in full: `src/evidence_packets/rq2/finalization_compat.py` (668 lines),
`src/evidence_packets/rq2/finalize_primary.py` (740 lines),
`IMPLEMENTATION_FREEZE_ATTESTATION.json`, `IMPLEMENTATION_RECORD.json`,
`SCIENTIFIC_SEMANTIC_DRIFT.json`, `IMPLEMENTATION_NOTES.md`,
`tests/unit/test_rq2_finalization_compat.py` (235 lines),
`tests/unit/test_rq2_primary_finalizer.py` (581 lines), the authorized
`FINALIZATION_INPUT_CONTRACT.md`/`.json`, `FINALIZATION_FIELD_PROVENANCE.json`,
`FINALIZATION_CONTRACT_ATTESTATION.json`, and both prior independent contract reviews.

Independently reproduced, live in this session, rather than taken on trust:

- Both implementation file hashes recomputed from disk and compared against
  `IMPLEMENTATION_FREEZE_ATTESTATION.json` — exact match (§2).
- `git diff dc6980e 69ba6a0 -- src/evidence_packets/rq2/finalize_primary.py` — read the
  **entire** diff (108 changed lines) rather than trusting `IMPLEMENTATION_NOTES.md`'s
  description of it, to confirm exactly what changed and, just as importantly, what did
  **not** change (§5).
- The `diagnostic_adapter_config` projection and its SHA-256, recomputed live by importing
  `finalization_compat.adapter_config_identity()` against the real, frozen
  `STAGE_B_INSTRUMENT_CONTRACT.json` — a pure function over apparatus-only, pre-execution
  data, touching no primary observation or grader outcome — and compared against the
  checked-in `IMPLEMENTATION_RECORD.json.adapter.config_sha256` (§7).
- `pytest tests/unit/test_rq2_finalization_compat.py tests/unit/test_rq2_primary_finalizer.py`
  — 35 passed, matching the attested `"focused": "35 passed"` exactly.
- `pytest tests/unit/test_rq2_finalization_compat.py tests/unit/test_rq2_primary_finalizer.py tests/unit/test_rq2_primary_execution.py`
  — 37 passed, 1 failed (the known preflight test; see §6).
- `ruff check` scoped to `src/evidence_packets/rq2/` and `tests/unit/test_rq2_*.py` — clean.
- `grep`-confirmed `finalize_primary.py` (Stage-B-inventoried) and
  `tests/unit/test_rq2_primary_finalizer.py` (also Stage-B-inventoried) both appear by path
  in `STAGE_B_COMPONENT_HASHES.json`, explaining exactly why the preflight test's
  "Stage-B component mismatch" fires (§6).

I did not open any `observation.json`/`completion.json` under the real primary run, and did
not call `materialize()` or `finalize()` against it — see §8.

## 2. Implementation hashes verified

| File | Attested SHA-256 | Independently recomputed | Match |
|---|---|---|---|
| `src/evidence_packets/rq2/finalization_compat.py` | `c51da9f7d05df6069db59d5de500ce082d5a2095866b661abaa19f15ab8bfafe` | `c51da9f7d05df6069db59d5de500ce082d5a2095866b661abaa19f15ab8bfafe` | ✅ |
| `src/evidence_packets/rq2/finalize_primary.py` | `ce2ffe65ad2d505b9009919996fdb2f5642203e1631504ec6be1ba755df85031` | `ce2ffe65ad2d505b9009919996fdb2f5642203e1631504ec6be1ba755df85031` | ✅ |

Both match exactly. `git status --porcelain` shows a clean tree apart from this review's own
new file and the prior contract review's new file — the implementation has not drifted
since it was frozen at commit `69ba6a0` / attested at `d8fb8bf`.

## 3. Contract → implementation traceability

| # | Contract requirement/decision | Implementation | Authoritative input | Transformation | Verdict | Comments |
|---|---|---|---|---|---|---|
| 1 | Compatibility view materialization: new, empty, outside execution root; pure, deterministic, outcome-blind, refuses overwrite, no provider call | `finalization_compat.materialize()` (compat.py:467-668), `default_view_path()` (compat.py:452) | `run_root` (`requests/`, `PRIMARY_EXECUTION_COMPLETE.json`) read-only | deterministic derivation | **PASS** | `view_root.mkdir(parents=True)` with no pre-`exists()` bypass raises `FileExistsError` on reuse (compat.py:474-475); `default_view_path` returns a **sibling** of `run_root`, never nested inside it; `test_materializer_module_has_no_network_provider_call_path` statically greps for `urllib`/`requests.`/`http.client`/`socket`/`urlopen` in both modules — none present. |
| 2 | `evidence_completeness` removed, no substitute proxy | `value["grader_result"].pop("evidence_completeness", None)` (compat.py:593); `_condition()` no longer reads it (finalize_primary.py:161-190) | persisted `observation.json.grader_result` | mechanical removal | **PASS** | Diffed against pre-correction `finalize_primary.py` (at `dc6980e`): the old `evidence_completeness_mean`/`secondary_results.evidence_completeness` block is deleted outright, replaced by `replacement_verification` (event-count/all-valid from the manipulation records) — not a renamed or backfilled scalar. `test_unavailable_pricing_is_null_and_non_gating` asserts `"evidence_completeness" not in result["secondary_results"]`; `test_materialization_is_one_to_one_deterministic_and_read_only` asserts the string is absent from every materialized observation file. |
| 3 | Manipulation verification: all nine checks, proof-backed, fail closed | `verify_manipulation()` (compat.py:362-449) | `t0`/`tn` `source-artifacts.json`, frozen Stage-B presentations, attempt intents | deterministic derivation | **PASS** | See §4 for the full per-check review. |
| 4 | Manipulation-field mappings (`manipulations/<event-id>.json`) | `materialize()` writes `view_root/manipulations/<event_id>.json` from `verify_manipulation()`'s return value (compat.py:608-613) | event manifest + execution manifest + verify_manipulation output | deterministic serialization | **PASS** | One record per of the 25 manifest events; `record_sources()` logs full source provenance (t0/tn source-artifacts, factual-inventory, both presentation files, both attempt intents) per record. |
| 5 | `diagnostic_adapter_config` identity/hash | `_adapter_projection()` (compat.py:215-235), `adapter_config_identity()` (compat.py:238-242) | `STAGE_B_INSTRUMENT_CONTRACT.json` + pinned `primary_execution.py` blob hash | independently-governed semantic assertion, now mechanically computed | **PASS** | See §7 — independently recomputed and attested in this review. |
| 6 | Provenance preservation (per-artifact source/native-name/media-type/captured-at; coherent Tn `invocation_id`) | `_replace_bundle()` (compat.py:302-314) enforces single coherent `invocation_id` as a hard precondition (raises, does not soft-fail); `provenance_preserved` check (compat.py:419-423) compares full `asdict()` equality with `zip(..., strict=True)` | t0/tn `SourceArtifact` records | deterministic derivation | **PASS** | Stricter than the literal contract text (full dataclass equality, not just four named fields); `strict=True` prevents a length mismatch from silently truncating the comparison. |
| 7 | Observation/view hashing (`strict_tree_hash`, `compatibility_payload_hash`) | `strict_tree_hash()` (compat.py:137-166), `compatibility_payload_files()`/`compatibility_payload_hash()` (compat.py:169-191) | `requests/` tree; materialized view tree | deterministic derivation | **PASS** | Rejects symlinks, forbidden names (dotfiles, `.tmp`/`.temp`/`~`, `.DS_Store`/`Thumbs.db`), non-regular files, and any file outside the closed `PAYLOAD_FILES`/regex allowlist (raises `unexpected compatibility-view artifact`), matching every P1-VIEW-HASH requirement from the contract review. `VIEW_PROVENANCE.json` is excluded from its own hash domain (compat.py:184) — no self-reference. |
| 8 | Immutable-input handling: `requests/` never mutated | `materialize()` opens `requests/` only via `_load`/`_file_sha256` (read-only); hashes it before (compat.py:478) and after (compat.py:664) materialization, raising `RuntimeError` on any difference | `run_root/requests` | integrity check | **PASS** | See §6 for the structural argument (not just the hash check) for why `requests/` cannot be written by either module. |
| 9 | Pricing/cost: `UNAVAILABLE` (null triple) or `ESTIMATED` (full record), never gating, never zero-for-unavailable | Materializer emits the exact `unavailable_observation`/`unavailable_execution_record` triples (compat.py:544, 589-591); finalizer's `_condition()` (finalize_primary.py:162-173) rejects mixed status and rejects null-cost-under-ESTIMATED / non-null-cost-under-UNAVAILABLE | `EXECUTION_RECORD.json.pricing`, per-observation `pricing_status`/`provider_cost_usd` | deterministic derivation + validation | **PASS** | Byte-for-byte match against `FINALIZATION_INPUT_CONTRACT.json.decisions.pricing.unavailable_observation`/`unavailable_execution_record`. `test_pricing_is_reported_but_does_not_affect_scientific_verdict` and `test_unavailable_pricing_is_null_and_non_gating` both assert the verdict is identical regardless of pricing state. |
| 10 | Finalizer verdict inputs vs. operational/non-verdict inputs | `analyze()` (finalize_primary.py:193-454) — verdict computed solely from `grader_result.correct`/`unsupported_assertions`/`justified_abstention` across matched pairs; `pricing`/`total_provider_cost_usd`/token/latency fields live only under `operational_results`, never referenced in the guardrail/threshold/verdict block | persisted `grader_result` vs. token/latency/pricing fields | unchanged | **PASS** | Confirmed by diff: the untouched core block (`differences = ...` through `verdict = ...`, `finalize_primary.py:331-353`) contains zero references to any pricing/token/latency identifier. |

No traceability item is FAIL or unresolved.

## 4. Manipulation-verifier review

Per-check review of `verify_manipulation()` against the authorized contract's proof rules:

| Check | Authoritative evidence | Implementation logic | As strict as contract | Silent-pass on absent/ambiguous evidence |
|---|---|---|---|---|
| `t0_equivalent` | Two independent rebuilds of the T0 artifact inventory from `source-artifacts.json` | `_inventory(durable_left) == _inventory(durable_right)`, two independent `deepcopy`s of the loaded T0 tuple, each hashed via `_artifact_hash`/`canonical_json` | Yes, for the determinism property this check targets | No — `_load_artifacts` raises `FileNotFoundError`/`json.JSONDecodeError` on missing/malformed source; `_inventory` raises on malformed `SourceArtifact` construction |
| `durable_equals_t0` | Rebuilt T0 presentation vs. frozen Stage-B `*-durable-t0.json` | `canonical_json(durable) == canonical_json(frozen_durable)` | Yes | No — `_load` raises on a missing frozen file |
| `reconstruction_only_expected_changes` | Exactly `dbt-manifest`/`dbt-run_results` replaced; result equals frozen reconstruction | `_replace_bundle` raises unless Tn supplies exactly those two IDs with one coherent `invocation_id`; `changed == [...]` and presentation equality both required | Yes | No — raises rather than defaulting on an incoherent or partial Tn bundle |
| `unrelated_artifacts_unchanged` | Full artifact-set/hash equality for every non-dbt artifact | `unchanged == expected_unchanged and set(before) == set(after)` | Yes (more general than the three hardcoded names in the contract prose, but equivalent for the actual corpus) | No |
| `same_renderer_schema` | Both presentations built by `build_packet`, schema `rq1-view-v0.4.0`, frozen renderer hash | Schema-tag equality directly; "built by `build_packet`" is true by construction (no other code path); renderer-hash drift is caught transitively by the presentation-equality checks, not by a redundant explicit hash comparison here | Functionally yes — see note | Not directly falsifiable if a renderer producing byte-identical output to the frozen one were substituted, but that scenario is already foreclosed by Stage-B's independent component-hash pinning of the renderer file |
| `ground_truth_isolated` | Exact rebuilt payload, hash-verified against the intent, scanned against the closed vocabulary | `_scan(document, GROUND_KEYS, GROUND_TOKENS)` after a hard `raise` on payload-hash mismatch | Yes | No — payload mismatch raises before scanning; any single match is recorded and fails the check |
| `fixture_metadata_isolated` | Same, closed fixture vocabulary | `_scan(document, FIXTURE_KEYS, FIXTURE_TOKENS)` | Yes | No |
| `deterministic_replay` | Independent second reconstruction equals the first | `canonical_json(reconstruction) == canonical_json(replay)`, `replay` built from wholly separate `deepcopy`s | Yes | No |
| `provenance_preserved` | All non-dbt fields unchanged; coherent Tn identity | Full `asdict()` equality with `zip(strict=True)`; coherence enforced as a hard precondition in `_replace_bundle` | Yes (stricter — full-record equality, not just four fields) | No — `strict=True` prevents silent truncation; incoherent identity raises before this check even runs |

**Overall**: all nine checks are proof-backed against named immutable sources, none can pass
on missing or ambiguous evidence (every failure path is an exception or an explicit `False`
that then blocks `materialize()` via `if not all(checks.values()): raise ValueError(...)`),
and `provenance_preserved` and `reconstruction_only_expected_changes` are demonstrably
stricter than the contract's literal text. The one non-blocking observation is that the
boundary between the `t0_equivalent` and `same_renderer_schema` proof-rule text and their
concrete implementation is not perfectly literal — both properties are still fully enforced,
just partly through the transitive effect of the presentation-equality checks rather than a
dedicated comparison inside each named boolean. This does not create any path by which a
genuine manipulation defect could pass undetected.

## 5. Finalizer-diff review

Read the complete diff `git diff dc6980e 69ba6a0 -- src/evidence_packets/rq2/finalize_primary.py`
(108 changed lines) rather than the prose description in `IMPLEMENTATION_NOTES.md`. Changes
fall into exactly four categories, all authorized:

1. **New imports** of five identity/hash functions from `finalization_compat`.
2. **Strengthened identity validation**: `grader_version` added to both
   `_instrument_hash`'s required-field set and `_observation_identity_errors`'s per-field
   check — this *adds* a required cross-check, it does not relax any existing one.
3. **`evidence_completeness` removed, pricing states added**: covered in §3, row 2 and 9.
4. **`finalize()`'s entry validation** (finalize_primary.py:657-685): four new
   `BLOCKED_BY_RQ2_STUDY_DRIFT` gates — contract identity, Stage-B identity, compatibility
   payload hash, and diagnostic-adapter-configuration equality — all *additional* fail-closed
   checks run before any grader field is read. The prior single
   `instrument != authoritative_instrument_document` byte-equality gate is preserved,
   now optional (`authoritative_instrument: Path | None = None`) since the view's own
   provenance-chain checks now subsume it for the real run; still exercised by both test
   files with an explicit authoritative document.

**Confirmed unchanged, byte-for-byte, by the diff's absence of any hunk touching these
lines**: `ARMS = ("durable", "reconstruction")` (line 27); `MATERIAL_THRESHOLD = 0.10`
(line 28); the entire pair-construction/delta/guardrail/verdict block
(finalize_primary.py:321-353, including `durable_guardrails = unsupported_delta <= 0.10
and abstention_delta <= 0.10`, `reconstruction_guardrails = unsupported_delta >= -0.10 and
abstention_delta >= -0.10`, and all three verdict-branch strings); `_exact_two_sided_binomial`
(lines 134-149); all `BLOCKED_BY_RQ2_PRIMARY_DATA_INVALID` validation logic in `analyze()`
(lines 200-319, other than the two added `grader_version` checks); the SQL-case-study
handling (lines 355-376); and the observation-tree before/after hash mechanism
(finalize_primary.py:650, 719-724).

No result-dependent branching was introduced anywhere in the diff — every new conditional
(`pricing_status`, the four new `BLOCKED_BY_RQ2_STUDY_DRIFT` checks) branches on identity,
provenance, or operational metadata, never on `grader_result`, `correct`, discordance, or
any derived scientific quantity. Missing/mismatched required scientific inputs (wrong
pricing status combination, wrong instrument identity, wrong compatibility payload hash)
all raise rather than default — fail-closed is preserved and, in the four new checks,
extended.

`tests/unit/test_rq2_primary_finalizer.py`'s guardrail/materiality/verdict tests
(`test_durable_advantage_verdict_and_exact_test`,
`test_25_pair_materiality_boundary_requires_net_three_pairs`,
`test_guardrail_blocks_apparent_durable_advantage`,
`test_abstention_heavy_degraded_arm_does_not_veto_durable_advantage`,
`test_abstention_guardrail_vetoes_only_credited_arm_worsening`, and their mirrors) all pass
against the corrected code, exercising the exact boundary values
(`0.08` fails materiality, `0.12` passes it at N=25) that the frozen semantics require —
independently confirmed live in this session (§6), not merely read as asserted.

## 6. Primary-run immutability assessment

**What is certified as unchanged, by which mechanism, and why it cannot be bypassed:**

- **`RUN_ROOT/requests`** (the true, authoritative, immutable primary execution evidence) —
  certified by `strict_tree_hash(requests_root)`, computed and compared before (compat.py:478)
  and after (compat.py:664) `materialize()`, raising `RuntimeError` on any difference.
  Beyond the hash check, this is **structurally enforced**: every access to `requests/`
  inside `finalization_compat.py` goes through `_load()` (`path.read_text()`) or
  `_file_sha256()` (`path.read_bytes()`) — both read-only — and I found no `write_text`,
  `write_bytes`, `open(..., "w")`, `unlink`, `rename`, or `shutil` call anywhere in the file
  targeting any path under `run_root`. All `_write()` calls target `view_root` paths, and
  `view_root` is a **sibling** of `run_root` (`default_view_path` returns
  `run_root.parent / f"{run_root.name}-finalization-input-v1"`), never nested inside or
  aliased to it.
- **The compatibility view's `observations/` subtree** — certified separately by
  `finalize_primary.finalize()`'s own before/after `_tree_hash()` check
  (finalize_primary.py:650, 719-724), which is a narrower, secondary check over the
  *derived* view, not the primary run itself (matching the contract's own characterization
  of this as "a narrower third check, not a substitute for either tree identity").
  `finalize()` **never references `run_root` or any `requests/` path at all** — its `run`
  parameter is the compatibility view directory, whose shape (`EVENT_MANIFEST.json`,
  `INSTRUMENT_CONTRACT.json`, `EXECUTION_RECORD.json`, `observations/`, `manipulations/`) is
  structurally incompatible with the primary run root's shape (`EXECUTION.json`,
  `PRIMARY_EXECUTION_COMPLETE.json`, `requests/`). Pointing `finalize()` at the real primary
  run root by mistake would fail immediately on the first `_load(run / "EVENT_MANIFEST.json")`
  call (no such file exists there) rather than silently operating on or mutating it.

**The known, unrelated preflight-test failure**: `test_preflight_is_local_only_and_binds_frozen_50_request_contract`
fails for two reasons, both independently confirmed and both structurally unrelated to
whether the finalization implementation is correct:

1. `Stage-B component mismatch: ['src/evidence_packets/rq2/finalize_primary.py', 'tests/unit/test_rq2_primary_finalizer.py']`
   — both paths are confirmed present in `STAGE_B_COMPONENT_HASHES.json` (grepped directly),
   pinned to their **pre-correction** content from Stage-B freeze commit `357d544`. The
   finalization contract explicitly authorized changing `finalize_primary.py` after Stage B
   was frozen (that is the entire point of the finalization-contract/implementation stages);
   its hash necessarily now differs from that old snapshot. A preflight gate whose sole
   purpose is to prevent an accidental *second primary launch* checking a *pre-finalization*
   component snapshot is not a signal about finalization correctness.
2. `existing primary provider attempt(s): [...]` — the primary run has already completed
   (50/50 requests). A preflight literally designed to block re-launching primary execution
   correctly refuses to pass once a primary run exists; this is its intended behavior now
   that a primary run exists, not a regression.

I confirm, independently, that this failure is unrelated to the implementation under review
and does not indicate any defect in `finalization_compat.py` or `finalize_primary.py`. I did
not modify this test or the implementation to make it pass, consistent with the task's
instruction.

## 7. Diagnostic adapter configuration hash — resolved and attested

The second independent contract review left this pending: the projection's *identity*
(source commit, blob hash, adapter identity string) was verifiably correct, but the
projection's *hash* had not yet been computed or attested.

I independently recomputed it live in this session, by importing
`finalization_compat.adapter_config_identity()` and calling it against the real, frozen
`STAGE_B_INSTRUMENT_CONTRACT.json` (a pure, deterministic function over apparatus-only data
— `provider_binding`, `generation_runtime`, `failure_policy`,
`audit.persist_complete_response_before_local_processing`, five Stage-B scientific hashes,
and two fixed constants; it touches no primary observation, no grader field, and no
provider):

```
projection keys: ['adapter_identity', 'failure_policy', 'generation_runtime',
  'operational_prep_commit', 'persist_complete_response_before_local_processing',
  'primary_execution_blob_sha256', 'provider_binding', 'scientific_hashes']
adapter_config_sha256: sha256:436f104a470961f0c7d80267f947d5b8621f183f377743cbfccbccbdec45150e
```

This matches, exactly, the value already checked into git as
`IMPLEMENTATION_RECORD.json.adapter.config_sha256`
(`sha256:436f104a470961f0c7d80267f947d5b8621f183f377743cbfccbccbdec45150e`) at commit
`69ba6a0`. The projection contains exactly the eight keys the contract specifies, no more
and no fewer. `adapter_config_identity()` also fails closed if `primary_execution.py`'s
current bytes ever drift from the pinned `PRIMARY_IMPLEMENTATION_SHA256` constant
(compat.py:239-240), so this identity cannot silently go stale.

**This review hereby independently attests**: the `diagnostic_adapter_config` projection and
its SHA-256 (`sha256:436f104a470961f0c7d80267f947d5b8621f183f377743cbfccbccbdec45150e`) are
correctly and deterministically computed from the authorized contract's rules, reproduce
exactly from the frozen source data, and are already correctly embedded in both
`INSTRUMENT_CONTRACT.json.hashes.diagnostic_adapter_config` (materializer) and `finalize()`'s
entry-validation gate (which recomputes and equality-checks this same value before reading
any grader output). No further mechanical attestation artifact is required before
finalization may be authorized — the pending requirement identified by the second contract
review is satisfied by this review.

## 8. Test evidence

| Suite | Result | Notes |
|---|---|---|
| `test_rq2_finalization_compat.py` + `test_rq2_primary_finalizer.py` | **35 passed** | Matches attested `"focused": "35 passed"` exactly. |
| Same two files + `test_rq2_primary_execution.py` | **37 passed, 1 failed** | The 1 failure is the known, unrelated preflight test (§6). |
| `ruff check` (scoped to `src/evidence_packets/rq2/`, `tests/unit/test_rq2_*.py`) | **clean** | |

Tests were read in full (not just executed) and used as corroboration, not substitute, for
direct source review — every claim in §3-§7 above is backed by a specific line reference in
the implementation, independently traced by me, not merely by a passing assertion. Notably,
`test_manipulation_verifier_recomputes_all_nine_checks` and
`test_adapter_projection_is_closed_and_deterministic` in `test_rq2_finalization_compat.py`
exercise the manipulation verifier and adapter projection against the **real, frozen**
Stage-B/event-manifest data (not synthetic fixtures), which is meaningful corroboration that
these functions actually work against the genuine apparatus, not just a hand-built test
double. `test_materialization_is_one_to_one_deterministic_and_read_only` and the pricing/
missing/ambiguous-input tests use a synthetic, disposable run (fabricated `correct: False`
grades), consistent with never touching the real primary data.

One incidental improvement noted, not required by this review: the historical P3 concern
from `INDEPENDENT_REVIEW.md`/`INDEPENDENT_CLOSURE_REVIEW.md` about
`test_nonprimary_qualification_artifacts_are_not_consumed` placing its excluded fixture
outside the finalizer's actual glob root is now moot — the corrected test places the foreign
observation *inside* the `observations/` tree matching the real glob pattern, and the
corrected `finalize()` now catches it via a hard `compatibility payload hash mismatch`
rather than by directory-placement luck.

## 9. Contamination / post-hoc-risk assessment

I confirm this review was completed without inspecting: aggregate durable/reconstruction
correctness, discordant-pair direction, final effect size, exact-test result, or final
scientific verdict for the real RQ2 primary run — because none of these exist yet
(`finalization_executed: false`; no `results/` artifact anywhere under the primary run root,
independently reconfirmed by directory listing in this session). I did not call
`materialize()` or `finalize()` against the real run, and did not open any
`observation.json`/`completion.json` under it.

I did read *synthetic* correctness values inside the test files (e.g.,
`_dataset([True] * 5, [False, False, True, True, True])`) — these are fabricated test
fixtures with no relationship to the real primary data, used only to verify the guardrail/
threshold/verdict *formula*, and I did not use them to form any expectation about the real
result's direction or magnitude. No incidental exposure to real scientific information
occurred during this review.

## 10. New findings by severity

No P0 or P1 finding. No finding from either prior independent review (contract-layer) was
found to be unaddressed at the implementation layer.

**P3 (non-blocking, observational).** The `t0_equivalent` and `same_renderer_schema`
manipulation checks enforce their intended properties partly through the transitive effect
of adjacent checks (`durable_equals_t0`, `reconstruction_only_expected_changes`,
`deterministic_replay`) rather than through a fully self-contained comparison matching the
contract's per-check proof-rule prose literally. This creates no strictness gap (§4) and
requires no correction; noted for documentation completeness only, should the contract's
proof-rule table ever be revised.

**Reaffirmed, not re-litigated**: the P3 `canonical_json`/`util.py` inventory-completeness
observation from the second contract review remains non-blocking at the implementation
layer too. Every hash this implementation computes (`stage_b_identity`, `contract_identity`,
`adapter_config_identity`, `compatibility_payload_hash`, `strict_tree_hash`) is recomputed
and equality-checked at multiple points — before and after materialization, and again at
finalizer entry — so any drift in `canonical_json`'s serialization would surface immediately
as a `RuntimeError`/`ValueError` (`BLOCKED_BY_RQ2_STUDY_DRIFT`, "identity mismatch", "changed
during materialization"), not as silent corruption. This review did not expand scope to add
`util.py` to the component inventory, per the task's instruction not to do so.

## 11. Verdict

**PASS — FINALIZATION IMPLEMENTATION AUTHORIZED.**

**The frozen implementation is authorized to execute deterministic finalization against the
immutable RQ2 primary run and produce the first RQ2 primary result.**

Every substantive contract decision traces to an exact, verifiable implementation location;
no scientific synthesis, backfilling, or outcome-dependent behavior was found anywhere in
`finalization_compat.py`; the primary run's `requests/` tree is both hash-certified and
structurally impossible for either module to write to; all nine manipulation checks are
proof-backed and fail closed; the finalizer diff is limited to exactly the changes the
authorized contract required, with the core estimand/threshold/guardrail/verdict logic
confirmed byte-unchanged; the one item the contract review left pending (the
`diagnostic_adapter_config` hash) is independently recomputed, matches the checked-in
record, and is hereby attested by this review; and the one observed test failure is
independently confirmed unrelated to this implementation. This task did not execute
finalization against the real primary run.

No code, contract, apparatus, execution, or result artifact was modified in the course of
this review. No provider was invoked.
