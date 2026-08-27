# RQ2 Evidence Durability Matrix

Status: **DESIGN EVIDENCE — TWO MECHANISMS FIXTURE-VALIDATED; NOT FROZEN OR EXECUTED**
Date: 2026-08-26

Update, 2026-08-27: atomic dbt target-bundle replacement and the bounded
`unit_01.sql` substitution now pass the mechanical fixture validation recorded in
`research/rq2/fixture_validation/`. Both arms use the same packet renderer/schema.
Airflow log loss remains unimplemented because no concrete local retention policy was
found; see `AIRFLOW_RETENTION_VALIDATION.md`.

This document is the first RQ2 design step. It inventories evidence that actually exists
in the RQ1 corpus, distinguishes realistic degradation from arbitrary missing-data
mutation, and recommends a minimal validation milestone. It does not change RC1, define a
frozen RC2 protocol, implement degradation, or authorize model inference.

## Decision standard and scope

An RQ2 degradation is admissible only when a named operational process can cause evidence
available at execution time (T0) to differ from evidence recoverable at diagnosis time
(Tn). Random deletion, percentage-based removal, field corruption, and degradation chosen
after inspecting ground truth are excluded.

Grounding levels used below are:

- **A — directly observed:** the repository records the degradation event itself.
- **B — demonstrable:** existing captures contain source-native states or versions from
  which the change can be reproduced.
- **C — source-semantic:** the source is inherently retention-bound, mutable, or
  replaceable, but this repository has not recorded the relevant operational policy/event.
- **D — external validation needed:** realism is plausible but is not established by this
  repository or its captured source semantics.

The corpus inspection found 60 genuine execution sets under `research/rq1/study/runs/`:

| Captured artifact ID | Source | Captures | Distinct content | Native identity |
|---|---|---:|---:|---|
| `airflow-log` | Airflow | 60 | 60 | DAG/task/run IDs and bounded capture time |
| `airflow-state` | Airflow metadata | 60 | 60 | `dag_id`, `dag_run_id`, logical date |
| `dbt-manifest` | dbt target directory | 55 | 55 | manifest metadata and node unique IDs |
| `dbt-run_results` | dbt target directory | 50 | 50 | invocation ID and result unique IDs |
| `postgres-probe` | PostgreSQL | 60 | 60 | database, observation time, backend PID |

The missing dbt artifacts are structurally meaningful: five preflight-stop executions
have neither dbt artifact, and five additional executions have no run-results artifact.
They are not post-execution degradation and must not be relabeled as such.

The canonical model gives every captured artifact a source, artifact ID, native name,
media type, capture time, and content. Its production domain model separately defines
explicit availability states including `not_retained` and `inaccessible`. Conventional
and packet renderers are deterministic projections of the same canonical evidence set.

## Evidence-class inventory

| Evidence class | What exists at T0 | Source and identity | Durability character | Corpus adequate for degradation? |
|---|---|---|---|---|
| Airflow task/DAG log | Exact run log, bounded to the captured execution | `airflow-log`; run ID parsed from log; native `dag-run.log` | Retention-bound, append-oriented while active, deletable/rotatable later | Yes for deterministic loss; policy realism still needs validation |
| Airflow DAG-run state | DAG ID, run ID, logical date, return code | `airflow-state`; native `dag-run-state.json` | Mutable while running; history can later be pruned | Yes for loss; no captured pruned/coarse successor state |
| dbt manifest | Full captured `manifest.json`, including nodes, dependency maps, metadata, SQL/config fields | `dbt-manifest`; metadata plus dbt unique IDs | Replaceable generated file in `target/` | Yes; 55 source-native versions exist |
| dbt run results | Full invocation result document | `dbt-run_results`; metadata invocation ID and result unique IDs | Replaceable generated file in `target/` | Yes; 50 source-native versions exist |
| dbt/source SQL | Execution fixture rewritten by the scenario driver; execution SQL is also represented in manifest/log evidence | repository path, Git blob, dbt node identity | Mutable/replaceable working-tree and deployment state | Yes for the documented `unit_01.sql` case; generalization needs more examples |
| dbt schema/config | Mutable `schema.yml` is rewritten/restored by the execution apparatus; selected configuration appears in captured manifests | repository path and dbt node identity | Mutable/replaceable deployment state | Partly; versions are entangled with scenario setup |
| PostgreSQL runtime observation | Database name, observation time, backend PID, schema/relation existence | `postgres-probe`; observation-scoped, not a durable database version | Mutable live state | No for row/value drift: current captures are too coarse |
| Execution/correlation metadata | Run IDs, invocation IDs, timestamps, capture hash and logical date | source-native IDs plus `reproducibility.json` | Mostly immutable once durably recorded; operational metadata rows may be pruned | Useful for validation, not itself a primary degradation target |
| Capture notices / expected absence | Collector supports explicit unavailable notices; corpus has structural dbt non-production | source and availability/reason | Durable description of a gap | Useful output vocabulary; not evidence that aged out |
| External references | No primary source artifact depends on a recoverable external URL/object reference | none in the genuine corpus | Externally controlled in principle | No |

## Degradation taxonomy

- **Loss:** a source-native artifact is no longer retrievable, such as an expired log or
  pruned metadata row. The reconstruction must emit an explicit neutral availability
  notice; silent omission is not acceptable.
- **Drift:** the source can still be queried, but it reports later state rather than T0
  state, such as changed SQL/config or mutated database contents.
- **Replacement:** the same logical/path-based artifact now contains a later invocation or
  deployment version, such as dbt's `target/manifest.json` and `run_results.json`.
- **Non-production (not degradation):** an artifact never existed at T0 because execution
  stopped before the producing step. This is a baseline evidence condition, not an RQ2
  treatment.
- **Access loss:** a reference exists but authorization or the external object is gone.
  This remains excluded until the corpus contains such a reference and recoverability
  evidence.

## Evidence Durability Matrix

`Corpus status` uses the requested classifications. “Same format” means both arms can be
rebuilt into the same packet-style diagnostic representation; this replaces the
format-asymmetric recommendation currently proposed in `DESIGN.md`.

| Evidence class / concrete artifact | T0 state and durability type | Real mechanism; category; trigger | Grounding and supporting evidence | Corpus status | Proposed deterministic simulation (not implemented) | T0 equivalent? / same format? | Major confound or risk | RQ2 suitability |
|---|---|---|---|---|---|---|---|---|
| Airflow log — `airflow-log` | Complete execution-scoped text retained in each of 60 captures; retention-bound | Log retention expiration or backend rotation; **loss**; time/config | **C**. `DESIGN.md` and the source semantics identify retention; the corpus proves the exact T0 log but records no active retention setting or expired example | `READY_FROM_EXISTING_CORPUS` for simulation; operational trigger needs validation | Replace the reconstruction copy of the log with `{availability: not_retained}` under one frozen retention-expired rule; never edit the durable copy | Yes / yes | Removing a whole log is defensible only after documenting a real backend retention policy and diagnosis time beyond it; may overlap strongly with state loss | `POSSIBLE_WITH_VALIDATION` |
| Airflow DAG-run state — `airflow-state` | 60 exact run records; mutable during execution, retention-bound history afterward | Metadata cleanup (`db clean`/history pruning); **loss**; time/admin event | **C**. Run-scoped identity is captured; no pruned record or configured cleanup policy is preserved | `REQUIRES_SMALL_ADDITIONAL_FIXTURE` | Emit `not_retained` for the exact run record, optionally retaining only a separately justified coarse execution index | Yes / yes | Inventing a “coarse summary” would be synthetic unless its real schema is captured; correlated with log loss | `POSSIBLE_WITH_VALIDATION` |
| dbt target bundle — `dbt-manifest` + `dbt-run_results` | 55 manifests and 50 run-results documents; generated path-based invocation artifacts | A later dbt invocation overwrites both files in `target/`; **replacement**; event | **B**. Many later source-native artifact versions with invocation IDs and timestamps exist; the gap analysis independently records that hashes/paths alone cannot reconstruct raw artifacts | `READY_FROM_EXISTING_CORPUS` | Treat manifest and run-results as one atomic bundle; replace a T0 bundle with the chronologically next complete captured bundle selected by a predeclared, ground-truth-blind rule | Yes / yes | A successor from another scenario/deployment can introduce new diagnostic facts, not merely remove old ones. Pairing rule must avoid selection by outcome and validate whether real overwrite is atomic enough | `STRONG_CANDIDATE` |
| dbt manifest alone — `dbt-manifest` | Same as above | Later invocation replaces only the observed manifest; **replacement**; event | **B** | `READY_FROM_EXISTING_CORPUS` | Replace only with next captured manifest | Yes / yes | Produces an inconsistent manifest/run-results pair and may test cross-artifact inconsistency rather than durability | `WEAK_CANDIDATE` |
| dbt run results alone — `dbt-run_results` | Same as above | Later invocation replaces only observed run results; **replacement**; event | **B** | `READY_FROM_EXISTING_CORPUS` | Replace only with next captured run-results | Yes / yes | Same inconsistency confound; five T0 executions legitimately never produced the file | `WEAK_CANDIDATE` |
| Model SQL — `reference/models/unit_01.sql` and manifest SQL | Scenario driver writes a mutable path; frozen Git blob and execution artifacts preserve T0 content | Working-tree/deployment revision changes the SQL later read by an investigator; **drift/replacement**; deployment/file-write event | **A**. The reconciliation audit records retry-function SQL replaced by nominal table-select SQL and its restoration; Git and captured manifests/logs preserve corroborating versions | `READY_FROM_EXISTING_CORPUS` for the incident fixture | For the affected fixture, substitute the specifically documented later SQL revision for the exact T0 revision and preserve revision/hash metadata in both arms | Yes / yes | One audited incident is narrow; the working copy was restored, and the audit does not prove a production deployment consumed the wrong file. Must not generalize it to every SQL scenario | `STRONG_CANDIDATE` as a bounded case study |
| dbt schema/config — `reference/models/schema.yml`, manifest node config | Mutable path rewritten by drivers; selected state embedded in manifests | Later source/deployment config replaces execution config; **drift/replacement**; deployment event | **B/C**. The apparatus explicitly rewrites/restores the file and manifests retain configurations, but no accidental diagnosis-time drift incident is documented | `REQUIRES_SMALL_ADDITIONAL_FIXTURE` | Use two known committed/captured revisions of the same logical config selected without ground-truth access | Yes / yes | Scenario setup and degradation can become the same manipulation; config changes may alter what executed rather than only what is later reconstructable | `POSSIBLE_WITH_VALIDATION` |
| PostgreSQL probe — `postgres-probe` | 60 observations, but only database/existence/runtime metadata; no relevant row snapshots | Later writes/deletes make a re-query reflect Tn state; **drift**; event/time | **B** for repeated observations, but they differ mainly in PID/time and all report schema/relation existence; insufficient evidence of diagnostic row/value drift | `REQUIRES_NEW_EXECUTION_CAPTURE` | Capture one named T0 relation/value set, apply a documented transaction, and capture Tn; then substitute only the source-native Tn observation | Potentially yes / yes | Current corpus cannot support the proposed mutation; fabricated row changes would be arbitrary and could leak ground truth | `POSSIBLE_WITH_VALIDATION`, not primary-ready |
| Temporary/generated dbt artifacts absent after preflight failure | No manifest/run-results at T0 in five `impl-008` captures | Artifact was never produced; **non-production**, not degradation; execution event | **A**. Directly visible in the corpus | `READY_FROM_EXISTING_CORPUS` as a control only | Preserve the T0 absence identically in both arms | Yes / yes | Treating this as later loss would falsify temporal ordering | `EXCLUDE` as degradation; retain as control |
| Execution IDs/timestamps/capture hashes | Persisted provenance for all 60 captures | Operational history row pruning; **loss**; time/admin event | **C** for operational stores, but the durable corpus itself is the measurement authority | `REQUIRES_SMALL_ADDITIONAL_FIXTURE` | None recommended as an independent treatment | Yes / yes | Removing identifiers can break pairing/resolution and create an identity-confounding study | `EXCLUDE` as a primary mechanism |
| External object/reference | No applicable T0 source in the genuine corpus | Link expiry, object deletion, access revocation; **access loss**; time/policy | **D** only | `NOT_CURRENTLY_DEFENSIBLE` | None | Unknown / unknown | Would invent a source class and access behavior absent from RQ1 | `EXCLUDE` |
| Packet/presentation/result files | Durable derived experiment artifacts | File deletion/corruption; **loss/other** | Repository files exist, but they are the treatment product or study record, not an operational evidence source | `NOT_CURRENTLY_DEFENSIBLE` for the causal question | None | No | Would define away the durable-capture arm or damage experimental records | `EXCLUDE` |

## T0, Tn, and representation symmetry

The required causal pipeline is:

```text
one immutable T0 CanonicalEvidenceSet
             ├─ durable path: exact T0 source artifacts ───────┐
             └─ reconstruction path: source-aware Tn rule ────┤
                                                               ↓
                     same deterministic packet renderer and schema
                                                               ↓
                                    paired diagnosis
```

For every included pair, both branches must record the same T0 inventory hash before the
reconstruction rule is applied. The durable branch retains the T0 artifacts. The
reconstruction branch contains only what the named operational mechanism would return at
Tn, including neutral, typed unavailability notices. Both branches must then be rendered
through the same final representation builder and diagnostic prompt/schema.

This is achievable for log loss, dbt bundle replacement, the bounded SQL-drift case, and
future PostgreSQL snapshots. It is not achieved by the current `DESIGN.md` proposal to
present capture as packet and reconstruction as conventional/raw. RC1's null result does
not prove representation has zero effect, and its exploratory grounding differences make
format asymmetry especially risky. The format-controlled design should be mandatory, not
an optional robustness arm.

## `unit_01.sql` case study

- **T0:** the frozen baseline and retry scenario used
  `select operations_source.unit_retry() as id`; the driver and captured execution evidence
  preserve the intended retry behavior.
- **Later state:** the working path contained
  `select id, value from operations_source.unit_input`, the nominal scenario SQL.
- **Potential diagnostic error:** an investigator reading only the later working file could
  infer an ordinary table-select execution and miss the retry-producing function call.
- **Durable capture:** a content-hashed T0 SQL/manifest/log snapshot preserves the executed
  revision and makes the mismatch detectable.
- **Category and grounding:** source/deployment **drift/replacement**, level **A**.
- **Use in RQ2:** defensible as a bounded direct fixture or manipulation-validation case.
  It is not evidence that a production deployment actually executed the wrong revision,
  does not establish a frequency distribution, and should not be copied across all
  scenarios. The repository restored the file, so the two states must be derived from the
  frozen Git blob/captured artifacts and the audit record, never by changing RC1.

## Recommended minimal degradation set

The smallest convincing set spans three distinct operational behaviors:

1. **dbt target-bundle replacement — replacement, B, ready.** Use the next complete,
   source-native captured manifest/run-results bundle under a frozen chronological rule.
   This is controllable, replayable, and models dbt's path-based generated artifacts rather
   than arbitrary fact deletion. Candidate support: executions that produced both dbt
   artifacts; preflight stops remain untouched controls.
2. **bounded `unit_01.sql` revision substitution — drift/replacement, A, ready.** Use the
   exact audited T0 and later revisions only for a case-study fixture whose execution
   evidence corroborates the SQL. This directly tests source-code reconstruction without
   inventing content. It most naturally supports the retry/nominal distinction around
   `impl-010`/`impl-001`, but scenario selection must be frozen before diagnostic outcomes
   are inspected.
3. **Airflow log retention loss — loss, C, conditionally ready.** The deterministic
   transform is technically derivable from every existing log, but before primary-study
   use the project must record one real Airflow log-backend retention configuration or an
   authoritative operational policy and choose a Tn beyond that window. Then the transform
   emits typed `not_retained`, not silent deletion. It could support log-dependent retry,
   timeout, preflight, and database-failure scenarios.

Do not include PostgreSQL value drift in the first implementation. The current probe does
not contain the values that would have to drift. Add it later only if a small, source-native
T0/Tn fixture proves a real transaction-driven state change.

## Mechanisms requiring validation or exclusion

- **Validate before primary use:** actual Airflow log retention/backend behavior; Airflow
  metadata cleanup semantics and any surviving coarse record; whether dbt bundle selection
  should use the next global invocation or next invocation of the same deployment/scenario;
  one paired source/config revision beyond `unit_01.sql` if generalization is desired.
- **Require new capture:** PostgreSQL row/value drift. A coarse existence probe cannot be
  promoted into a database-state experiment.
- **Exclude:** external-reference loss (no corpus source), random/percentage deletion,
  random field mutation, manifest-only or run-results-only replacement as a primary
  mechanism, identity/provenance deletion, post-hoc scenario-specific degradation,
  preflight non-production mislabeled as loss, and deletion of packet/study artifacts.

## Threats to validity

1. **Simulated time:** deterministic substitution does not measure the frequency or messy
   partial nature of real retention and overwrite events.
2. **Successor-selection confounding:** a later dbt bundle may encode a different scenario,
   code revision, or environment. The pairing policy must be source-native and frozen, and
   the resulting differences must be itemized as the intended replacement, not hidden.
3. **Correlated loss:** Airflow logs and metadata may share cleanup schedules. Treating
   them as independent mechanisms could overcount one operational event.
4. **Representation confounding:** using packet versus conventional formats would mix
   durability with RC1's treatment and with RC1's observed grounding differences.
5. **Ground-truth leakage:** rules or scenario selection based on which artifact carries
   the known answer would manufacture an effect. Rule authorship and fixture selection need
   a ground-truth-blind attestation.
6. **Baseline absence:** dbt artifacts that were never produced must remain absent in both
   T0 branches and cannot count as degradation.
7. **Single-incident generalization:** `unit_01.sql` proves possibility, not prevalence.
8. **Instrument floor:** RC1's low absolute accuracy may mask durability effects; this is a
   diagnostic-instrument limitation, not permission to alter rules after results.
9. **Availability semantics:** typed `not_retained` is necessary but itself provides a clue.
   Wording and schema must be arm-neutral, source-native, and leakage-tested.

## Smallest next implementation milestone

Do not build a full RQ2 runner. Build a fixture validator and transform specification for
three mechanisms over **three to four existing captures**, with no model calls:

1. one complete dbt execution with a source-native successor bundle;
2. the bounded `unit_01.sql` incident fixture;
3. one log-bearing execution plus a documented retention-policy fixture;
4. optionally one preflight-stop execution as a no-op/non-production control.

The coding task should define typed, source-aware rules and produce derived output only in
a new RQ2 scratch/fixture directory. Tests must prove:

- both arms have the identical T0 inventory hash;
- only the reconstruction path receives the declared Tn transform;
- the durable input and all RQ1/RC1 artifacts remain byte-identical;
- output is byte-deterministic across repeated builds;
- bundle replacement uses a real captured successor and keeps manifest/run-results paired;
- log loss produces explicit `not_retained`, not silent absence;
- ground truth is neither imported nor serialized by transform code;
- both arms pass through the same renderer/schema;
- the preflight control is unchanged because its dbt artifacts were not produced at T0.

Before that task starts, resolve only two design questions: document the log-retention
policy used as the realism predicate, and freeze the source-native successor-selection
rule for dbt bundles. No Airflow/dbt/PostgreSQL execution and no LLM inference are needed.

## Repository basis

This matrix is grounded in:

- `research/rq2/DESIGN.md` (proposal and durability claim);
- `research/rq1/RC1_CONCLUSION.md` and the completed primary result (RC1 boundary);
- `docs/research/current-state-and-gap-analysis.md` (raw-artifact retention gap);
- `research/rq1/audits/2026-08-26-unit-01-freeze-reconciliation/RECONCILIATION_NOTE.md`;
- `research/rq1/study/runs/*/run-*/source-artifacts.json` and associated inventories,
  equivalence reports, and reproducibility records;
- `src/evidence_packets/rq1/canonical.py`, `collector.py`, `presentations.py`, and
  `equivalence.py` (actual RQ1 evidence and rendering abstractions);
- `src/evidence_packets/domain/evidence.py` (availability and storage semantics);
- `research/rq1_local/capture_policy/SOURCE_RULES.md` and
  `research/rq1_local/v02/CAPTURE_POLICY_V02.md` (capture bounds and absence semantics).
