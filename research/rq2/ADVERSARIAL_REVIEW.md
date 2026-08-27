# RQ2 adversarial mechanism and selection review

Status: **PRE-FREEZE REVIEW — NO PRIMARY EXECUTION AUTHORIZED**
Date: 2026-08-27

## Verdict in brief

The two transforms are deterministic and source-grounded, but the four validation
fixtures are not four independent degradation events. The current dbt validation examples
overlap (`dbt-replacement-01.Tn` is `dbt-replacement-02.T0`), and both SQL fixtures repeat
one audited working-tree drift event. They establish implementation behavior, not an
independent sample.

The dbt mechanism supports a mechanically selectable replacement experiment after one
small correction: use disjoint adjacent bundles, not a rolling successor window. The SQL
mechanism supports one bounded case study. It cannot currently support a general or
replicated source-drift causal claim.

The formal primary design has since been narrowed accordingly. The selector implementation
and full 25-event manifest are now `src/evidence_packets/rq2/event_manifest.py` and
`research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json`. SQL remains outside primary N.

## 1. Atomic dbt target-bundle replacement

### Operational basis

The RQ1 apparatus uses one fixed dbt project and target path. Before each controlled
execution, `qualification.py` removes `research/rq1/reference/target`; the DAG command also
runs `rm -rf target`, after which dbt writes new `manifest.json` and `run_results.json`
files to that logical location. A later invocation therefore can occupy the same logical
role while containing a different invocation's state.

The corpus contains 50 complete bundles. In every eligible bundle:

- manifest and run-results invocation IDs agree;
- the 50 invocation IDs are unique;
- bundle capture timestamps are unique;
- manifest project identity is `rq1_operations` / project ID
  `544a0702b3dce4b8ffddbdaf67acb1f6`;
- native artifact names remain `manifest.json` and `run_results.json`.

The replacement is intentionally atomic. A manifest-only or run-results-only successor
would create an artifact combination not demonstrated as the later target-directory
state.

### Adversarial findings

| Risk | Assessment and control |
|---|---|
| Scenario-outcome leakage | Selection needs no grader, diagnosis, ontology, or private truth. Artifact content may naturally contain SQL/error semantics; that is genuine evidence, not a fixture hint. |
| Benchmark-aware selection | Paths contain `impl-*` bookkeeping outside the renderer. The selector must not filter or rank on implementation ID, diagnosis, correctness, or magnitude of change. |
| Non-independence | The current rolling examples overlap. Correct by partitioning the ordered eligible sequence into disjoint adjacent pairs. |
| Cross-run contamination | Later dbt evidence intentionally conflicts with T0 Airflow/Postgres evidence. That inconsistency is the artifact-replacement treatment. Unrelated artifacts must stay byte-identical so no other degradation is introduced. |
| Impossible combination | Tn manifest and run results must share invocation ID, invocation-start time, dbt version, project identity/path, and captured source path role. Replace both together. |
| Wrong logical role | Require the same project ID/name, selected model identity, native filenames, adapter family, and target/project path. |
| Hidden unrelated change | Expected changed IDs are exactly `dbt-manifest` and `dbt-run_results`; all other T0 artifact envelopes and content hashes must match. |
| Identity/timing leakage | Source-native invocation IDs and times are legitimate evidence. Fixture IDs, `impl-*` paths, mechanism names, T0/Tn labels, and selection ordinal must remain outside the rendered input. |

### Predeclared selection rule: DBT-NEXT-DISJOINT-v1

1. Enumerate only `research/rq1/study/runs/impl-*/run-*/source-artifacts.json` records
   watermarked as genuine study captures, never qualification, pilot, local-model, primary
   diagnostic observations, or aborted-primary artifacts.
2. A capture is eligible only when it contains exactly one `dbt-manifest` and exactly one
   `dbt-run_results` artifact; both must parse as JSON and carry the same non-null
   `metadata.invocation_id` and `metadata.invocation_started_at`.
3. Require unique invocation ID, the same manifest project ID/name, adapter type, dbt
   version, native filenames, project directory, profiles directory, and selected resource
   role across the eligible set. A mismatch blocks candidate construction rather than
   being silently excluded.
4. Define bundle time as the later of the two source-artifact `captured_at` timestamps.
   Require valid UTC timestamps. If two eligible bundles have the same bundle time, stop as
   ambiguous; do not resolve chronology with a benchmark identifier.
5. Sort strictly by bundle time. Partition the complete sequence into adjacent,
   non-overlapping pairs: `(0,1), (2,3), ...`. The first is T0 and the second is Tn.
6. If the eligible count is odd, leave the final unpaired bundle unused and record it. Do
   not search forward for a more severe or semantically different successor.
7. No capture or invocation may appear in more than one pair or arm. No degradation event
   is shared across pairs.
8. Missing-at-T0 or partial bundles are ineligible, not “lost.” A partial Tn bundle makes
   the adjacent block ineligible and must be reported; it may not be filled from another
   invocation.
9. Insufficient later-state evidence yields no pair. It does not authorize hand selection.
10. Ties and every exclusion are persisted before qualification. The selector imports no
    ground truth, grader records, RC1/RQ2 diagnostic results, or scenario labels.

Applied mechanically to the current corpus, the rule finds 50 coherent complete bundles,
50 unique times/invocations, and 25 disjoint replacement events. No capture is unused or
reused. This is the complete draft candidate inventory; it remains unauthorized until the
two-stage freeze completes.

## 2. Bounded `unit_01.sql` drift

### Historical basis

The frozen T0 Git blob and current reconciled file contain:

```sql
select operations_source.unit_retry() as id
```

The reconciliation audit records that the same logical path was later observed as:

```sql
select id, value from operations_source.unit_input
```

The scenario driver, frozen commit, manifests, and logs corroborate the retry-function
semantics at T0. The audit records the later working-copy state and restoration. A later
investigator reading only that mutable path could therefore reconstruct different source
semantics.

### Adversarial findings

- T0 and Tn are historically grounded and preserve one logical path.
- Tn is realistic as diagnosis-time working-tree reconstruction, but the record does not
  prove a production deployment executed the later file.
- The two validated SQL fixtures are **technical manifestations of one drift event**, not
  two independent events. Counting both as independent is pseudoreplication.
- The exact replacement text is naturally diagnostic-bearing source evidence. This is not
  leakage. Adding labels such as `drift`, `retry recovery`, expected diagnosis, fixture ID,
  or arm name to model-facing input would be leakage and is prohibited.
- One incident proves possibility, not prevalence or general source-code durability.
- The mechanism must remain a bounded case study unless independent, historically observed
  source-revision events are documented before freeze.

### Predeclared selection rule: UNIT01-AUDITED-DRIFT-v1

1. The sole eligible degradation event is the 2026-08-26 reconciliation incident recorded
   in `audits/2026-08-26-unit-01-freeze-reconciliation/RECONCILIATION_NOTE.md`.
2. The logical source identity is exactly
   `research/rq1/reference/models/unit_01.sql`.
3. T0 is the exact blob at study-content commit
   `023afae15e9f52f41d500e393579a7d135c87945`, corroborated by an `impl-010`
   genuine capture. Tn is exactly the later content quoted in the audit.
4. Choose one anchoring capture: the first `impl-010` entry in frozen
   `STUDY_PLAN.json` order with a complete coherent dbt bundle. Do not inspect diagnostic
   output. Additional `impl-010` captures are technical replays, not additional events.
5. If the frozen blob, audit text, path identity, or corroborating capture cannot be
   verified byte-for-byte, the case is unavailable. No substitute revision is allowed.
6. Missing source evidence at T0 is a no-op and cannot be converted into drift.
7. The event may appear once. It cannot be shared or replicated to inflate sample size.
8. Ties do not arise because frozen plan ordinal is unique; a duplicate ordinal blocks
   construction.

## 3. Experimental unit and independence

One matched RQ2 experimental unit is **one independently identified T0-to-Tn source-state
event anchored to one T0 genuine capture**, diagnosed twice:

```text
same T0 canonical evidence
  -> durable arm retains T0
  -> reconstruction arm receives that event's documented Tn source state
  -> identical renderer/schema/prompt
  -> two isolated one-shot diagnoses
```

It is not merely a scenario, artifact file, model response, or repeated serialization.
The two diagnostic observations are paired measurements, not independent observations.

The 25 disjoint dbt pairs use 50 unique source invocations and can be treated as 25
replacement events within this controlled reference stack. They are not independent
deployments or organizations; inference must be clustered conceptually within one stack
and limited to this corpus. The SQL evidence contributes one event. Its repeated fixture
applications test determinism only.

Pooling 25 dbt events and duplicated SQL fixtures would overweight a single anecdote.
Accordingly, the SQL event must be reported separately unless additional independent drift
events are obtained. It cannot supply a replicated mechanism-level estimate.

## 4. Scope consequence

The mechanically supportable broadest question is:

> For captured executions in this dbt/Airflow/PostgreSQL reference stack, does preserving
> the execution-time dbt target bundle improve later diagnostic correctness relative to
> reconstruction after that bundle is replaced by the next source-native dbt invocation?

The audited SQL incident may accompany that experiment as a bounded case study:

> In the single documented `unit_01.sql` drift event, do diagnoses differ when source state
> is preserved at T0 versus reconstructed from the audited later revision?

The current evidence does not support a population-level claim about source drift, loss,
retention, PostgreSQL mutation, or external-reference durability.
