# Repetition qualification report

> PRE-FREEZE QUALIFICATION — NOT RQ1 DATA

Each of the 12 neutral scenario drivers has two qualified real executions. Qualified repetitions have distinct actual Airflow run IDs, logical dates, capture hashes, and—where dbt ran—dbt invocation IDs. The executions used Airflow tasks, dbt commands, and PostgreSQL state rather than replayed fixture output.

Three early attempts are retained but invalidated: `impl-008/run-1` (stale dbt target artifacts), `impl-009/run-1` (overbroad leakage vocabulary), and `impl-010/run-1` (missing sequence permission). Corrected executions are `run-2` and `run-3` for those drivers. The matrix is the authoritative machine-readable selection record.
