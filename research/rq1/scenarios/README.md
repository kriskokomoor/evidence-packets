# Planned controlled-condition corpus

The 13 implemented neutral descriptors are listed in `scenarios.py`. At runtime each is bound to
a neutral implementation ID (`impl-001`, etc.) inside the privileged controller. Fault
code receives the implementation instruction; only the private registry receives the
diagnostic label. Workload, DAG, task, schema, model, paths, environment variables,
correlation keys, logs, packet IDs, and run IDs remain condition-neutral.

Twelve belong to the primary open-set corpus. Fixture 13 is instrumentation/capture
degradation and is analyzed separately because it partly tests the apparatus. Confusable pairs include missing relation/database
unavailable/invalid SQL, schema incompatibility/source-column change, test failure/source
data anomaly, pre-workload failure/model failure, timeout/retry-success, and nominal/no
known defect. “Nominal” never means proven healthy. Implementations require idempotent
setup and teardown, but are intentionally not executed in this increment.
