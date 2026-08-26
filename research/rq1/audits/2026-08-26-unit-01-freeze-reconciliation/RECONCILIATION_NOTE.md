# `unit_01.sql` frozen-state reconciliation

Date: 2026-08-26

## Drift found

The working copy of `research/rq1/reference/models/unit_01.sql` contained:

```sql
select id, value from operations_source.unit_input
```

The file at frozen study-content commit `023afae15e9f52f41d500e393579a7d135c87945` contains:

```sql
select operations_source.unit_retry() as id
```

## Frozen intent

The frozen `rq1-real-stack-drivers-v1` registry in `src/evidence_packets/rq1/qualification.py` associates the function call with `impl-010`. Its setup creates `operations_source.unit_retry()`, whose first invocation raises `transient execution error` and whose next invocation succeeds. The Airflow transform task has one retry. The frozen private truth maps the five planned `impl-010` executions to `transient-retry-recovery`, and the qualification documentation identifies `impl-010` as the representative retry-then-success scenario.

The drifted table-select statement is the SQL registered for `impl-001`, the nominal/no-known-defect scenario. Leaving it as the checked-in execution fixture could replace the retry-producing operation with an ordinary successful select if the fixture were consumed before the scenario driver rewrote it.

The driver writes the selected scenario's SQL into this mutable reference path before every controlled execution. The frozen commit nevertheless unambiguously records the retry fixture as the repository baseline, consistent with `impl-010` and its frozen truth.

## Corrective action

Only `research/rq1/reference/models/unit_01.sql` was restored, byte-for-byte, to its content at the frozen study-content commit. No scenario, prompt, presentation, schema, grader, ontology, metric, equivalence rule, reference resolver, study plan, or preserved execution artifact was changed.

This restores the current execution state to the already-frozen experiment; it does not define a new experiment. Study semantics relative to the frozen experiment changed by this reconciliation: **no**.

## Verification

Post-reconciliation verification confirmed:

- `unit_01.sql` has no diff from the frozen study-content commit;
- all 25 attested freeze-candidate components hash-match;
- scenario corpus and drivers, prompts, grader, ontology, metrics and thresholds, evidence-equivalence machinery, and citation/reference resolution match their frozen hashes;
- the frozen plan remains 12 primary classes, 60 pairs, and 120 diagnostic requests;
- relevant RQ1 unit tests pass;
- no tracked study-semantic working-tree drift remains.

The preserved local run remains **engineering/apparatus evidence only — excluded from the primary RC1 study** and was not modified or pooled with primary-study data.
