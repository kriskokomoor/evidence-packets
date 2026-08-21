# Relationship validation report

> PRE-FREEZE QUALIFICATION — NOT RQ1 DATA

Rule under test: `equal-source-native-id`. It may add an explicit relationship only when two independently captured native values are equal; it adds no factual observation.

For every valid execution with dbt artifacts, the Airflow DAG-run ID matched dbt's `vars.operational_run_id`, and the dbt manifest invocation ID matched the run-results invocation ID. Each produced exactly two traceable relationships. `impl-003` and `impl-008` stopped before dbt artifacts existed and correctly produced zero relationships. Across the 24 qualified repetitions there were no observed false-positive or false-negative relationship derivations. Full per-run evidence is preserved in each `packet-presentation.json` and `equivalence-report.json`.
