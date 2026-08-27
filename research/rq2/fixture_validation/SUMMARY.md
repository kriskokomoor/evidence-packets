# RQ2 fixture validation

Status: **DESIGN VALIDATION — NOT AN RQ2 EXECUTION**

| Fixture | Mechanism | Changed | Unchanged | T0 equal | Replay | Same representation | Valid |
|---|---|---|---:|---|---|---|---|
| `dbt-replacement-01` | atomic-dbt-target-bundle-replacement | dbt-manifest, dbt-run_results | 3 | PASS | PASS | PASS | PASS |
| `dbt-replacement-02` | atomic-dbt-target-bundle-replacement | dbt-manifest, dbt-run_results | 3 | PASS | PASS | PASS | PASS |
| `unit-01-sql-drift-01` | bounded-unit-01-sql-substitution | source-model-unit-01-sql | 5 | PASS | PASS | PASS | PASS |
| `unit-01-sql-drift-02` | bounded-unit-01-sql-substitution | source-model-unit-01-sql | 5 | PASS | PASS | PASS | PASS |

No model inference was executed. Fixture metadata and ground truth are not model-facing.
