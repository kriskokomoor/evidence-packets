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
| `ground_truth_isolated` | Scan the exact provider-visible serialized presentations and reconstructed request payloads; require absence of private ground-truth content and forbidden ground-truth keys. Confirm payload hashes against each immutable attempt intent. |
| `fixture_metadata_isolated` | Require absence of `fixture_id`, `mechanism`, `category`, `grounding_level`, `expected_diagnosis`, `scenario_class`, treatment labels, and arm labels from provider-visible payload content. |
| `deterministic_replay` | Rebuild reconstruction twice independently from immutable T0/Tn source artifacts; require identical canonical artifact inventory and presentation hashes, both equal the frozen reconstruction presentation hash. |
| `provenance_preserved` | For unchanged artifacts require all source/native-name/media-type/captured-at fields unchanged; for the replaced dbt pair require source/native-name/media-type preservation and a single coherent Tn `invocation_id`, with the exact T0 and Tn capture/invocation identities from the event manifest. |

Additional pair gates remain mandatory: 25 distinct event IDs; no reused T0/Tn capture;
exactly one durable and reconstruction observation per event; exact frozen randomized
request order; and no extra request or event.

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

Stage B freezes an adapter identity string in execution code and freezes the behavior in
`provider_binding`, `generation_runtime`, `failure_policy`, `audit`, and the prompt/schema
hashes, but it contains no standalone `diagnostic_adapter_config` hash. The narrow neutral
correction is to define a canonical adapter-configuration projection containing exactly:

- Stage-B `provider_binding`;
- Stage-B `generation_runtime`;
- Stage-B `failure_policy`;
- Stage-B `audit.persist_complete_response_before_local_processing`;
- Stage-B hashes for system prompt, task prompt, structured schema, renderer, and grader;
- the execution implementation file hash for `src/evidence_packets/rq2/primary_execution.py`
  from `STAGE_B_COMPONENT_HASHES.json`;
- adapter identity string
  `gemini-generate-content-gemini-3.1-flash-lite-rq2-primary-v1`.

Canonicalize this projection with `canonical_json` and SHA-256 it. Independent review must
approve and attest both the projection and resulting hash before an adapter or corrected
finalizer uses it. This restates frozen execution behavior and adds no outcome-dependent
choice. Until attested, the field is specified but not finalization-ready.

## Pricing and cost

Gemini responses contain provider-reported token usage and latency but no billed dollar
amount. `provider_cost_usd` is therefore a deterministic operational estimate, calculated
as `(input_tokens * input_rate + output_tokens * output_rate) / 1_000_000` from a separately
persisted, cited price schedule. It is not captured provider billing and must be labeled
`estimated_provider_cost_usd` in provenance even if the compatibility field remains named
`provider_cost_usd` for the legacy finalizer. Rates, currency, tiers, effective date,
retrieval date, and source must be present. No currently frozen cycle-2 artifact supplies
that complete rate record, so cost is currently unresolved. Missing pricing must block
operational cost reporting, not the scientific verdict. A corrected finalizer must permit
scientific finalization with cost marked unavailable rather than fabricate or verdict-gate
a rate.

## Immutability and hashes

Both trees are immutable, for different reasons:

1. **Authoritative completed requests tree** — `RUN_ROOT/requests`. Hash every regular
   file in sorted POSIX relative-path order by feeding `relative_path`, NUL, exact bytes,
   NUL into SHA-256. This certifies the persisted execution evidence. Record the hash
   before adapter execution and again after finalization; any difference is fatal.
2. **Compatibility materialized view** — the new view root, excluding any `results/`
   directory. Use the same algorithm. This certifies deterministic mapping. Record the
   hash immediately after creation and before/after finalization; any difference is fatal.

The legacy finalizer's `observations/` before/after hash remains a narrower third check,
not a substitute for either tree hash. The view provenance must also list every output
file with its SHA-256 and every source file used. Rebuilding the view from the same source
tree and contract must yield the same view hash.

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

