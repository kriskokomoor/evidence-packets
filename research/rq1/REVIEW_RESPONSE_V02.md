# Response to v0.2 dry-run review

| Finding | Severity | Defect | Remediation | Verification | Residual risk |
|---|---|---|---|---|---|
| Selection/representation confound | P0 | Conventional exposed seven leaves; packet exposed four, omitting Airflow `task_id`/`observed_at` and dbt `unique_id`. `SourceCapture` allowed independently authored facts. | Removed facts from adapter API; central deterministic leaf decomposition; independent bidirectional coverage verifier; regenerated dry runs. | Adversarial omission/invention/duplicate/nesting/null tests and dry-run metrics show 7/7 facts and 1.0 coverage both ways. | Non-JSON media need a frozen lossless representation before inclusion; unusual serialization semantics remain reviewable. |
