# RQ2 Airflow log-retention validation

Status: **NOT VALIDATED FOR TRANSFORMATION**
Date: 2026-08-27

Repository and project-local configuration inspection found no concrete Airflow task-log
retention duration, cleanup schedule, remote-log lifecycle rule, `delete_local_logs`
setting, or equivalent backend policy for the RQ1 reference stack.

The repository does contain execution-scoped Airflow log captures and prose proposals in
`DESIGN.md` that describe log rotation/expiration. Those establish that logs are a
real source class and that retention loss is a plausible candidate. They do not establish
which configured source-native event would make an RQ1 log unavailable at a particular
diagnosis time. The reference runner sets the DAG folder for `airflow dags test`; it does
not declare a log lifecycle policy.

Therefore:

- a specific retention/cleanup rule is **not currently documented or configured**;
- loss is currently assumed from Airflow operational semantics, not demonstrated by this
  project;
- the existing T0 log corpus is sufficient input for a future deterministic fixture, but
  not sufficient grounding for choosing its expiration trigger;
- no log-loss transform is implemented in this milestone.

Before log loss becomes primary-study-ready, preserve one of:

1. the actual Airflow deployment's effective log-backend configuration plus an
   authoritative lifecycle rule and a predeclared diagnosis time beyond it; or
2. a source-native before/after accessibility record showing that the exact run log is no
   longer retrievable because that policy fired.

The future reconstruction output should then use a neutral typed availability state such
as `not_retained`. It must not silently omit the artifact or disclose the experimental
condition.
