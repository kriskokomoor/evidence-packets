# RQ2 cycle-2 Finalization Input Contract

Status: **CONTRACT CANDIDATE — READY FOR INDEPENDENT REVIEW — NOT AN ADAPTER**

This contract repairs the missing executable boundary between the immutable cycle-2
primary execution tree and RQ2 finalization. It does not authorize inference, regrading,
result calculation, or mutation of the primary run. The field-by-field normative mapping
is in `FINALIZATION_FIELD_PROVENANCE.json`; that file is part of this contract.

## Bound sources and target view

The authoritative execution root is
`research/rq2/primary/provider-gemini-3.1-flash-lite/rq2-primary-20260828T152030Z`.
Its `requests/` subtree is evidence, never an adapter output. The target finalizer input
is a new, empty compatibility materialized-view directory outside that execution root.
The eventual adapter must be pure, deterministic, outcome-blind, refuse overwrite, and
make no provider call. It may copy, rename, serialize, or derive only what this contract
enumerates.

The view has this shape:

```text
EVENT_MANIFEST.json
INSTRUMENT_CONTRACT.json
EXECUTION_RECORD.json
observations/<event-id>--<durable|reconstruction>/completion.json
manipulations/<event-id>.json
sql-case-study/<event-id>--<arm>/completion.json  # absent for cycle 2
VIEW_PROVENANCE.json
```

`EVENT_MANIFEST.json` is a byte copy of
`research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json`. The adapter must verify its file
hash and canonical `manifest_sha256` before copying it.

`INSTRUMENT_CONTRACT.json` is deterministic serialization of a finalizer-facing
projection of the frozen Stage-B contract. It is not a byte copy because the frozen
Stage-B document and the legacy finalizer use different schemas. Every projected value
must trace to `STAGE_B_INSTRUMENT_CONTRACT.json`; the only new value permitted is the
independently governed adapter-configuration identity described below. A new self-hash
must be stored as `contract_sha256`, while the source Stage-B self-hash remains recorded
in `source_stage_b_instrument_contract_sha256` and view provenance.

`EXECUTION_RECORD.json` is deterministically derived from `EXECUTION.json`,
`PRIMARY_EXECUTION_COMPLETE.json`, the randomized order, the execution manifest, and the
persisted attempt/state records. It must describe completion and identities, never infer
scientific outcomes.

Each observation is deterministically serialized from one request-level
`observation.json` plus its matching immutable attempt `intent.json`,
`provider-response.json`, `processing-attempt-*.json`, and `completion.json`. The adapter
must preserve the persisted grader result without regrading. No absent scientific value
may be defaulted.

Each manipulation record is a deterministic verification result over frozen source
artifacts, frozen Stage-B presentations, and the frozen execution manifest. It is not a
copy of the execution manifest's summary boolean. It must carry proof hashes and the
per-check evidence described below.

The SQL case-study root must be absent for cycle 2. If a future separately frozen input
exists, it must use the observation contract and must contain exactly two arms for one
event. Absence means `NOT_EXECUTED`, never zero effect.

## Transformation classes

- **byte copy**: target bytes equal the authoritative source bytes.
- **rename/path remap**: bytes or a complete JSON value are moved without semantic change.
- **deterministic serialization**: selected source values are encoded as UTF-8 JSON with
  sorted keys, two-space indentation, and one trailing newline.
- **deterministic derivation**: a specified pure calculation over named immutable inputs.
- **independently governed semantic assertion**: a scientific or identity assertion that
  must be reviewed and attested before use; construction alone is not evidence.

No transformation may inspect aggregate correctness, discordance, arm-level correctness,
or a prospective verdict.

## Manipulation proof rules

For every event, the adapter must recompute and persist the following proofs. Every proof
must be verified from bytes or canonical values; `PRIMARY_EXECUTION_MANIFEST.json`'s
`manipulation_check.valid` is corroboration, not sufficient evidence by itself.

| Finalizer check | Required proof |
|---|---|
| `t0_equivalent` | Rebuild two canonical T0 inventories from the event's `t0_capture_path/source-artifacts.json`; require identical artifact IDs, full serialized artifact hashes, inventory path-aware hash, and rendered presentation hash. The durable Stage-B presentation must equal the rebuilt T0 presentation canonically. |
| `durable_equals_t0` | Canonically rebuild the frozen T0 diagnostic presentation with the frozen renderer and require equality to the event's `*-durable-t0.json`; also require both the canonical and file hashes recorded in the execution manifest. |
| `reconstruction_only_expected_changes` | Rebuild reconstruction by atomically replacing only `dbt-manifest` and `dbt-run_results` from the named Tn capture; require the changed-artifact set to equal exactly those two IDs and equality to the frozen reconstruction presentation. |
| `unrelated_artifacts_unchanged` | Compare full serialized artifact hashes and envelope fields for `airflow-log`, `airflow-state`, and `postgres-probe`; require equality and no artifact additions/removals. |
| `same_renderer_schema` | Verify both Stage-B presentations were regenerated by `evidence_packets.rq1.presentations.build_packet`, have schema `rq1-view-v0.4.0`, and match the frozen renderer hash and both manifest presentation hashes. |
| `ground_truth_isolated` | Rebuild the exact outbound payload and require its hash to equal the immutable attempt intent. Apply the closed ground-truth vocabulary and comparison algorithm below to every payload key and string leaf; require zero matches. |
| `fixture_metadata_isolated` | Apply the closed fixture-metadata vocabulary and comparison algorithm below to the same hash-verified outbound payload; require zero matches. |
| `deterministic_replay` | Rebuild reconstruction twice independently from immutable T0/Tn source artifacts; require identical canonical artifact inventory and presentation hashes, both equal the frozen reconstruction presentation hash. |
| `provenance_preserved` | For unchanged artifacts require all source/native-name/media-type/captured-at fields unchanged; for the replaced dbt pair require source/native-name/media-type preservation and a single coherent Tn `invocation_id`, with the exact T0 and Tn capture/invocation identities from the event manifest. |

Additional pair gates remain mandatory: 25 distinct event IDs; no reused T0/Tn capture;
exactly one durable and reconstruction observation per event; exact frozen randomized
request order; and no extra request or event.

### Closed isolation vocabularies and comparison algorithm

The scan domain is the complete outbound JSON value produced by `_payload()` in the
operational-prep implementation: `systemInstruction`, `contents`, and all of
`generationConfig`, including the response schema. Re-serialize it with that implementation
and require its SHA-256 to equal `intent.json.request_payload_sha256` before scanning.
There are no excluded or permitted-match paths.

Normalize each JSON object key and each JSON string leaf with Unicode NFC followed by
Unicode `casefold()`. Key matching is exact equality of the normalized whole key. For
string leaves, extract tokens with the ASCII regular expression
`[a-z0-9]+(?:[-_][a-z0-9]+)*` after normalization and compare each complete token by exact
equality. Do not stem, split hyphen/underscore compounds, use substrings, or apply a
semantic classifier. Non-string scalar values are not vocabulary matches. Any match is a
hard failure and must persist the JSON path, match class (`key` or `token`), and matched
vocabulary item; it must not persist private answer data beyond the matched fixed token.

The closed **ground-truth field-name vocabulary** is:
`ground_truth`, `ground_truth_class`, `expected_diagnosis`, `expected_class`, and
`adjudicated_class`.

The closed **ground-truth answer-label token vocabulary**, taken from the frozen
`research/rq1/study/_private/ground-truth.json` registry values, is:
`data-quality-null`, `data-quality-unique`, `database-unavailable`,
`execution-time-limit`, `invalid-sql`, `nominal-execution`,
`numeric-computation-error`, `orchestration-preflight-stop`, `relation-absence`,
`transient-retry-recovery`, and `upstream-schema-change`.

The closed **fixture/treatment/arm field-name vocabulary** is:
`fixture_id`, `mechanism`, `category`, `grounding_level`, `scenario_class`, `treatment`,
`arm`, `provider_visible_arm_label`, `manipulation_check`, `implementation_class`,
`event_id`, `t0_capture_id`, `tn_capture_id`, `request_id`, `execution_ordinal`, and
`presentation_sha256`.

The closed **fixture/treatment/arm token vocabulary** is:
`durable`, `reconstruction`, `durable_t0`, `reconstruction_tn`,
`atomic-dbt-target-bundle-replacement`, `replacement`, `impl-001`, `impl-002`,
`impl-004`, `impl-005`, `impl-006`, `impl-007`, `impl-009`, `impl-010`, `impl-011`, and
`impl-012`.

## `grader_result.evidence_completeness`

Disposition: **remove it from the corrected observation contract and correct the
finalizer accordingly after independent review**.

The production `Grade` dataclass has `evidence_support` but no `evidence_completeness`.
Real RQ1 and cycle-2 grading records therefore never produced this field. The field enters
the RQ2 finalizer only through synthetic unit-test fixtures. The frozen scientific design
defines evidence completeness/replacement verification as a manipulation measure, not a
per-response grader score. Backfilling a number would invent a post-execution scientific
rule. The corrected finalizer must remove the per-observation read, the arm mean, and that
secondary output. It must report the prespecified completeness/replacement construct from
the validated manipulation records. Existing `evidence_support` may remain exploratory
only if a later reviewed reporting correction explicitly maps it; it is not a synonym and
must not be renamed to completeness.

## Diagnostic-adapter configuration identity

Stage B freezes the adapter behavior in
`provider_binding`, `generation_runtime`, `failure_policy`, `audit`, and the prompt/schema
hashes, but it neither contains `primary_execution.py` nor a standalone
`diagnostic_adapter_config` hash. The execution implementation was introduced afterward
by operational-prep commit `f9b133faf04e075d9d95f87ecac88deb70687d82`; its exact blob
SHA-256 is `7781408d00a6449a7348202acaf2aed5e0ab22c0b69a113b86ff9ea4f04c9186`.
The narrow neutral
correction is to define a canonical adapter-configuration projection containing exactly:

- Stage-B `provider_binding`;
- Stage-B `generation_runtime`;
- Stage-B `failure_policy`;
- Stage-B `audit.persist_complete_response_before_local_processing`;
- Stage-B hashes for system prompt, task prompt, structured schema, renderer, and grader;
- operational-prep commit `f9b133faf04e075d9d95f87ecac88deb70687d82` and the exact
  blob SHA-256 above for `src/evidence_packets/rq2/primary_execution.py`;
- adapter identity string
  `gemini-generate-content-gemini-3.1-flash-lite-rq2-primary-v1`.

The projection is a JSON object with exactly the keys `provider_binding`,
`generation_runtime`, `failure_policy`, `persist_complete_response_before_local_processing`,
`scientific_hashes`, `operational_prep_commit`, `primary_execution_blob_sha256`, and
`adapter_identity`. `scientific_hashes` has exactly `system_prompt`, `task_prompt`,
`structured_output_schema`, `renderer`, and `grader`. Source objects are copied in full;
no defaults or omissions are permitted. Canonicalize this projection with the repository's
`canonical_json` and SHA-256 those exact bytes. Independent review must
approve and attest both the projection and resulting hash before an adapter or corrected
finalizer uses it. This restates frozen execution behavior and adds no outcome-dependent
choice. Until attested, the field is specified but not finalization-ready.

## Grader identities

`grader_identity` is the implementation/class identity persisted by the producer and must
equal exactly `evidence_packets.rq1.grading.GroundTruthGrader` in the projected instrument
and every observation. It is sourced from the literal written by operational-prep
`primary_execution.py`; it is not the grader version.

`grader_version` is a separate required projected-instrument and observation field. It is
sourced from `GroundTruthGrader.VERSION` in frozen `src/evidence_packets/rq1/grading.py`
and must equal exactly `rq1-grader-v0.2.0`. The existing `hashes.grader` remains the third,
separate implementation-source hash
`0be2a41fdc5a407ee0e28b661c06ea5296324e34aa964bde1c4cde97e3ec5e5c`.
The corrected finalizer must validate all three independently; none substitutes for
another.

## Pricing and cost

Gemini responses contain provider-reported token usage and latency but no billed dollar
amount. When pricing is available, `provider_cost_usd` is a deterministic operational
estimate, calculated
as `(input_tokens * input_rate + output_tokens * output_rate) / 1_000_000` from a separately
persisted, cited price schedule. It is not captured provider billing and must be labeled
`estimated_provider_cost_usd` in provenance even if the compatibility field remains named
`provider_cost_usd` for the legacy finalizer. Rates, currency, tiers, effective date,
retrieval date, and source must be present. No currently frozen cycle-2 artifact supplies
that complete rate record, so cost is currently unavailable. Every observation must use
`pricing_status: "UNAVAILABLE"`, `provider_cost_usd: null`, and
`pricing_source_id: null`. `EXECUTION_RECORD.json.pricing` must be
`{"status": "UNAVAILABLE", "source_id": null}`. The corrected finalizer must emit no
numeric cost total/mean when status is unavailable.

When a governed schedule exists, every observation instead uses
`pricing_status: "ESTIMATED"`, numeric `provider_cost_usd`, and a non-null
`pricing_source_id` equal to `EXECUTION_RECORD.json.pricing.source_id`; the pricing object
contains the cited model/tier, currency, effective and retrieval dates, source, and rates.
Mixed statuses are invalid. Unavailable never means zero. Either status is operational
only and cannot affect scientific validity or verdict.

## Immutability and hashes

Both trees are immutable, for different reasons:

1. **Authoritative completed requests tree** — `RUN_ROOT/requests`. Hash every regular
   file in sorted POSIX relative-path order by feeding `relative_path`, NUL, exact bytes,
   NUL into SHA-256. This certifies the persisted execution evidence. Record the hash
   before adapter execution and again after finalization; any difference is fatal.
2. **Compatibility payload** — hash only these materialized inputs consumed by
   finalization: root `EVENT_MANIFEST.json`, `INSTRUMENT_CONTRACT.json`, and
   `EXECUTION_RECORD.json`; `observations/*/completion.json`;
   `manipulations/*.json`; and, only when separately authorized,
   `sql-case-study/*/completion.json`. Call this `compatibility_payload_hash`.
   Explicitly exclude `VIEW_PROVENANCE.json`, all attestation/hash files, and `results/`.
   This avoids self-reference and certifies the deterministic mapping.

For both domains, accept regular files only and reject rather than follow every symlink.
Reject sockets, devices, FIFOs, unexpected directories/files, temporary names ending in
`.tmp`, `.temp`, or `~`, editor/OS artifacts `.DS_Store`, `Thumbs.db`, and names beginning
`.#`, and every dotfile. Generated result artifacts are outside both hash domains. Sort
relative POSIX path strings by their UTF-8 byte sequence; feed UTF-8 path bytes, NUL, exact
file bytes, NUL to SHA-256. Empty domains are invalid. No recursive/self hash is defined.

`VIEW_PROVENANCE.json` records the source requests-tree hash,
`compatibility_payload_hash`, per-file source/output SHA-256 values, the attested adapter
identity, and the contract identity. It is created only after the compatibility payload
hash and is not part of that hash. If a full-view hash is ever desired, it may be computed
after provenance creation and stored outside the view; it is not part of this contract.

The legacy finalizer's `observations/` before/after hash remains a narrower third check,
not a substitute for either tree identity. Rebuilding the payload from the same source
tree and contract must yield the same compatibility payload hash.

## Contract Git provenance

The four initial contract content files were introduced by commit
`bc13f644d3dd404c021bcabc7e1b289528895263` (a mixed commit whose subject records primary
launch logs). Commit `dc6980e1e3a48a5aba22cb5b63c997e90b7d5328` added
`FINALIZATION_CONTRACT_ATTESTATION.json` and finalized one Markdown formatting byte. Thus
contract content spans both commits; `dc6980e` alone is not the content commit. History is
not rewritten. The current contract payload identity is independently computed over the
four canonical contract files named in the attestation, using the same sorted-relative-
path/NUL/exact-bytes/NUL SHA-256 algorithm, and recorded as
`contract_payload_sha256` in the updated attestation.

## Validation and stopping rules

The future adapter must fail before finalization on an unresolved field, hash mismatch,
extra/missing request, nonuniform returned model identity, failed manipulation proof,
unattested adapter-config identity, or mutation of either immutable tree. The corrected
finalizer must validate this contract identity and the source Stage-B identity before
reading any grader outcomes.

Current disposition: all scientific observation fields required for the frozen primary
estimand and guardrails are source-resolvable. Finalization still requires independent
approval of (1) removal of synthetic `evidence_completeness`, (2) the adapter-config
projection, (3) manipulation verifier implementation, and (4) non-gating unavailable-cost
behavior. No missing item justifies a new provider request.

## Subsequent remediation plan (not implemented here)

1. Independently review and freeze this contract and its machine-readable provenance.
2. Correct the finalizer to consume this contract, remove synthetic completeness, validate
   both tree hashes, and treat unavailable pricing as operational-only.
3. Implement a read-only adapter and deterministic manipulation verifier against fixtures
   and disposable copies; prohibit all network modules and primary-result calculations.
4. Independently review and hash-lock the adapter, verifier, and corrected finalizer.
5. Materialize a new compatibility view, validate exact provenance and immutability, then
   seek separate authorization to run finalization only.
