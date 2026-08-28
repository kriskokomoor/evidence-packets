# Independent review of the RQ2 cycle-2 Finalization Input Contract

Date: 2026-08-28

Verdict: **REQUIRES CORRECTION BEFORE IMPLEMENTATION**

Scope: contract/interface review only. I did not invoke a provider, run the finalizer,
inspect or aggregate correctness outcomes, calculate a primary result, implement an
adapter, or modify the completed primary run.

## 1. Provenance and primary immutability

The five contract artifacts exist and their four attested content hashes reproduce. The
worktree was clean at review start. The reported primary hashes reproduce exactly:

- run root: `sha256:4cc33fc7d36c5d6fd1eeb784a92b91d9a29405b2b834f8d82b105f68122796f1`;
- `requests/`: `sha256:9523c889b201bc9e5a53e209076aca5a1edae7155038058307d2031dd2fe105f`.

No result file or `results/` file exists under the run root.
`PRIMARY_EXECUTION_COMPLETE.json` records `status: PASS` and
`finalization_executed: false`.

One provenance discrepancy requires correction. Commit
`dc6980e1e3a48a5aba22cb5b63c997e90b7d5328` contains only the attestation and a one-line
Markdown formatting correction. The four underlying contract artifacts entered history
in `bc13f644d3dd404c021bcabc7e1b289528895263`, whose subject says it records launch logs
and which also contains those logs. The bytes are auditable, but the attestation must state
the two-commit lineage rather than describe `dc6980e` as the sole contract-content commit.

Finding **P1-PROVENANCE**: correct the attestation/record to identify `bc13f64` as the
content introduction and `dc6980e` as the closure attestation. Do not rewrite history.

## 2. `evidence_completeness`

### Adjudication

A. It was not a production grader output. `Grade` in
`src/evidence_packets/rq1/grading.py` has `evidence_support`, not
`evidence_completeness`. Real RQ1 and cycle-2 grading producers serialize that dataclass.
Within the RQ2 apparatus, the per-grade `evidence_completeness` name originated in
`finalize_primary.py` and its synthetic unit fixture in commit `2a0018e`; the synthetic
fixture is its only producer.

B. No primary verdict rule substantively depends on it. The frozen primary is paired
correctness. The directional guardrails use unsupported assertions and justified
abstention. Materiality, the descriptive exact test, and verdict branching do not read
completeness.

C. Removing the per-observation field corrects an invalid interface assumption. It does
not change the estimand, guardrails, threshold, exact test, or verdict. The frozen design
describes “evidence completeness/replacement verification” as a manipulation measure,
not a diagnostic-grade scalar.

D. No replacement response metric is needed. Do not rename `evidence_support`, derive a
new scalar, or backfill values. Report the prespecified replacement/completeness property
through the manipulation checks only.

Conclusion: **APPROVE removal without replacement**. This correction is outcome-independent.

## 3. Field-provenance review

Most mappings are deterministic and scientifically neutral: manifest fields, provider,
requested and returned model, API, renderer, frozen component hashes, completion counts,
request identities, schema/resolver/grader/isolation flags, tokens, latency, persisted
grader fields, and optional-absent SQL input have identifiable sources and correct roles.

The following unresolved defects block a unique implementation:

### P1-ADAPTER-SOURCE — false frozen-source claim

The contract says `src/evidence_packets/rq2/primary_execution.py` is frozen in
`STAGE_B_COMPONENT_HASHES.json`. It is not present there. It was introduced after Stage-B
freeze in operational-prep commit `f9b133faf04e075d9d95f87ecac88deb70687d82` and its
blob bytes currently hash to
`7781408d00a6449a7348202acaf2aed5e0ab22c0b69a113b86ff9ea4f04c9186`.

Minimum correction: identify the operational-prep commit/blob hash as the authoritative
implementation source, explain its post-Stage-B governance, and require a new independent
attestation of the closed adapter-config projection. Do not claim Stage-B inventory
membership.

### P1-GRADER-IDENTITY — ambiguous target value

The producer persisted `grader_identity` as
`evidence_packets.rq1.grading.GroundTruthGrader`; the contract provenance instead names
`GroundTruthGrader.VERSION` (`rq1-grader-v0.2.0`) and says “class/version.” The finalizer
requires exact observation/contract equality, so one target string must be selected.

Minimum correction: retain the persisted class identity verbatim as `grader_identity` and
bind `GroundTruthGrader.VERSION` plus the frozen grader source hash in separate explicit
instrument fields/hashes. Define exact values, not “class/version.”

### P1-PRICING-SHAPE — unavailable representation unspecified

The provenance type is “number or unavailable,” but it does not specify whether unavailable
means omitted, `null`, or a tagged object. Those are not interchangeable, and the current
finalizer coerces the field to `float`.

Minimum correction: choose one machine representation. Recommended: omit per-observation
`provider_cost_usd`, set execution pricing to a tagged `UNAVAILABLE` record, and have the
corrected finalizer emit operational cost status `UNAVAILABLE` without numeric summaries.
When governed rates exist, emit a number explicitly labeled an estimate.

### P1-VIEW-HASH — self-reference and filesystem domain

`VIEW_PROVENANCE.json` must contain `view_tree_sha256`, while the view hash excludes only
`results/`. Hashing a file that contains its own hash is not generally constructible. The
contract also does not explicitly reject symlinks or define treatment of temporary and
hidden regular files. The legacy implementation's `Path.is_file()` follows symlinks.

Minimum correction:

- hash a named payload domain that excludes `VIEW_PROVENANCE.json` and `results/`, then
  store that payload hash in provenance; or define a canonical blank-self-field algorithm;
- reject every symlink, socket, device, FIFO, and unexpected directory;
- reject temporary files and define a closed allowlist of regular paths;
- state whether hidden regular files are forbidden (recommended) rather than silently
  included;
- use POSIX relative paths and exact bytes as already specified;
- retain before/after source-requests hash, view-payload hash, and legacy observation hash
  as three distinct identities.

### P1-LEAKAGE-PROOF — incomplete proof domain

The ground-truth rule says to scan for “private ground-truth content” but does not define
the exact source document, compared fields, canonicalization, or collision policy. The
fixture-metadata rule lists six keys but adds undefined “treatment labels and arm labels.”
Different implementers can therefore produce different booleans.

Minimum correction: define a closed forbidden-key set; exact forbidden literal values and
their source paths; whether comparisons apply to JSON keys, scalar values, or serialized
substrings; normalization/escaping rules; and the exact provider-visible payload bytes.
Regenerate payloads with the operational-prep blob, require their hashes to equal attempt
intents, then evaluate the closed rules. A frozen Stage-B assertion may corroborate but
cannot replace this proof.

### P2-CONTRACT-COVERAGE — grouped rows

Several provenance rows group heterogeneous fields and sources. This is readable but not
ideal for schema generation. After resolving the P1 items, split at least identity fields,
provider-configuration members, completeness flags, and all nine manipulation checks into
one row per target field with an exact JSON type and missing-value rule.

No inspected mapping uses correctness or a derived scientific outcome as a source.

## 4. Manipulation checks

All nine intended checks are outcome-independent and semantically consistent with the
frozen design. Seven are sufficiently grounded in named immutable artifacts; two leakage
checks need the P1 specification correction above.

| Check | Exact proof source | Deterministic | Frozen-intent equivalent | Implementable without outcomes | Conclusion |
|---|---|---:|---:|---:|---|
| `t0_equivalent` | Event-manifest T0 capture; its `source-artifacts.json`; canonical artifact inventory; regenerated T0 presentation; durable presentation and execution-manifest hashes | Yes | Yes | Yes | Approve, but define this as two logical arm inputs derived from one common T0 base, not merely hashing the same file twice. |
| `durable_equals_t0` | T0 source artifacts, frozen renderer/schema, Stage-B durable presentation, its canonical and file hashes | Yes | Yes | Yes | Approve. |
| `reconstruction_only_expected_changes` | Event T0/Tn paths and invocation IDs; both `source-artifacts.json` files; changed set fixed to `dbt-manifest` and `dbt-run_results`; frozen reconstruction presentation hashes | Yes | Yes | Yes | Approve. |
| `unrelated_artifacts_unchanged` | Full serialized envelopes/content for `airflow-log`, `airflow-state`, `postgres-probe`; artifact-set equality | Yes | Yes | Yes | Approve. |
| `same_renderer_schema` | Frozen presentation source hash, execution-manifest renderer identity, Stage-B presentation bytes and hashes, schema `rq1-view-v0.4.0` | Yes | Yes | Yes | Approve. |
| `ground_truth_isolated` | Exact rebuilt provider payload plus attempt-intent payload hash; frozen private ground-truth source and closed leakage rules | Not fully specified | Yes | Yes | P1 correction required; do not accept summary boolean alone. |
| `fixture_metadata_isolated` | Exact rebuilt provider payload plus a closed key/value vocabulary | Not fully specified | Yes | Yes | P1 correction required. |
| `deterministic_replay` | Two fresh T0/Tn loads and reconstructions; canonical artifact inventory and presentation hashes equal each other and frozen Stage-B hashes | Yes | Yes | Yes | Approve. |
| `provenance_preserved` | Per-artifact source/native name/media type/capture time; coherent T0/Tn invocation IDs and event-manifest capture identities | Yes | Yes | Yes | Approve. |

No check needs correctness, discordance, guardrails, p-values, or verdict data.

## 5. `diagnostic_adapter_config`

The proposed projection is scientifically neutral in concept: provider binding,
generation runtime, failure policy, persistence boundary, five scientific hashes,
implementation blob identity, and `SUBJECT_VERSION` all predate primary outcomes. Its
membership is closed in prose and `canonical_json` provides deterministic key ordering and
serialization.

It cannot yet be approved as written because its implementation-source provenance is
false. After correcting P1-ADAPTER-SOURCE, implementation must:

1. enumerate exact JSON paths and retain their complete values without defaults;
2. bind operational-prep commit `f9b133f` and exact implementation blob hash;
3. include the exact adapter identity string;
4. serialize the projection with the repository's frozen `canonical_json` bytes;
5. SHA-256 those bytes once;
6. publish projection bytes and hash in an independent pre-implementation attestation;
7. reject any extra/missing field or source mismatch;
8. never consult observations except later to check equality with the pre-attested identity.

This identity is apparatus-only and must not become an outcome-sensitive inclusion rule.

## 6. Pricing

The frozen design classifies pricing as operational-only. The contract's substantive
disposition is approved:

- emit an estimated cost when a documented applicable schedule exists;
- emit `UNAVAILABLE` otherwise;
- never require cost for scientific finalization validity;
- preserve provider-reported token counts as execution observations;
- record model/tier, source, currency, effective date, retrieval date, and rates separately;
- never label an estimate as billed cost.

The P1-PRICING-SHAPE correction is required only to make this machine-executable.

## 7. Immutable-tree semantics

The three-level structure is sound:

1. source `requests/` hash certifies original execution artifacts;
2. compatibility payload hash certifies deterministic derived input;
3. legacy observations hash certifies only the finalizer's observation subset.

The canonical feed `sorted POSIX relative path + NUL + exact bytes + NUL`, then SHA-256,
is approved. Implementation is blocked until P1-VIEW-HASH supplies a non-self-referential,
closed filesystem domain. The materializer must create a new empty directory atomically,
refuse overwrite, reject links/special/unexpected files, and never write under `requests/`.

## 8. Permissible corrected-finalizer scope

A narrow correction is scientifically possible. The following code-level semantics must
remain byte-equivalent or be proven behaviorally equivalent with exhaustive boundary tests:

- `ARMS == ("durable", "reconstruction")`;
- material threshold exactly `0.10` and comparisons remain inclusive `>=`/`<=`;
- primary difference remains mean paired `durable correct - reconstruction correct`;
- pair construction remains exactly one observation per frozen event and arm;
- durable-only, reconstruction-only, and tie direction remain unchanged;
- unsupported delta remains durable minus reconstruction and the durable/reconstruction
  guardrails remain `<= 0.10` and `>= -0.10`, respectively;
- abstention delta and directional guardrails remain identical;
- verdict branch order and three complete verdict strings remain unchanged;
- exact two-sided discordant-pair binomial/McNemar calculation remains descriptive only;
- no invalid pair can be dropped and no event can be substituted;
- persisted grades remain authoritative; no regrading;
- SQL case remains optional, exactly one pair if present, and excluded from primary;
- secondary versus exploratory classification remains frozen;
- cost remains operational and cannot enter any validity, guardrail, materiality, or
  verdict branch.

Permissible changes are limited to validating the corrected contract/view, reading the
materialized paths, removing the nonexistent completeness scalar/output, representing
unavailable cost, and enforcing the expanded immutable-tree checks.

## 9. Post-hoc contamination assessment

The proposed corrections can all be specified without consulting arm correctness,
discordant direction, unsupported or abstention deltas, exact-test output, materiality, or
verdict. The correction is **outcome-independent**. Implementation and tests must enforce
that property by separating contract/materialization validation from all result reads and
by testing on synthetic/non-primary fixtures first.

## 10. Implementation sequence

The proposed 13-step sequence is adequate after adding one mandatory control between
steps 1 and 2: correct this contract, independently re-review it, and attest a
non-self-referential schema plus the exact adapter-config projection/blob identity. Also
require source and view hashes to be captured before any corrected finalizer opens grader
fields. No primary materialization may occur during adapter development tests.

## 11. Findings and governance conclusion

| Finding | Severity | Effect |
|---|---|---|
| Incorrect claim that `primary_execution.py` is in Stage-B component inventory | P1 | Blocks adapter-config attestation and implementation. |
| Ambiguous class-versus-version grader identity | P1 | Blocks exact instrument projection. |
| Self-referential view hash and incomplete filesystem-domain rules | P1 | Blocks reproducible view identity. |
| Undefined unavailable-cost machine representation | P1 | Blocks a unique corrected-finalizer interface; scientific result remains unaffected. |
| Under-specified ground-truth and fixture-metadata leakage proofs | P1 | Blocks deterministic manipulation verifier. |
| Contract Git lineage not accurately represented by `dc6980e` alone | P1 | Blocks clean provenance attestation; bytes remain recoverable. |
| Grouped provenance rows | P2 | Improve before schema/code generation. |

No P0 finding was identified. The completed primary execution and frozen scientific
analysis are not invalidated. The defects are correctable interface/governance problems,
and none requires provider inference or outcome inspection.

## 12. Required next action

Revise only the finalization contract to:

1. correct the two-commit Git lineage;
2. bind the adapter implementation to operational-prep commit/blob provenance and publish
   the exact canonical projection;
3. separate persisted grader class identity from grader version/hash;
4. define one unavailable-cost JSON representation;
5. define a non-self-referential, closed filesystem hash domain;
6. close the ground-truth and fixture-metadata leakage vocabularies and comparison rules;
7. split grouped provenance rows where needed.

Then conduct a second independent contract review. Do not implement the adapter,
manipulation verifier, or corrected finalizer before that review passes.
