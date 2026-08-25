# Diagnostic contract v0.2

`execution_outcome` describes the terminal operational manifestation: nominal execution, Airflow failure, dbt SQL/execution failure, dbt test failure, or non-execution. `root_cause` describes the deepest causal condition justified by visible evidence. They are non-overlapping: a missing relation can cause a dbt execution failure without competing with it.

The complete hosted planned ontology was mapped prospectively in `ontology-v0.2.json`: nominal, missing relation, database unavailable, invalid SQL, upstream schema change, null/unique data-quality failures, orchestration preflight stop, time limit, transient retry recovery, numeric error, and permission denial. Outcome and cause are independently exact-enum graded. Reasoning and alternative prose cannot earn correctness. If causal depth is unsupported, the model must abstain; intermediate manifestations never substitute for supported deeper causes. `important_alternative` was removed because it has no scoring role under the explicit causal split.

