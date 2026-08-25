# Relationship rules v0.2

Relationships are emitted only when two canonical fact values are exactly equal under one of three general rules: execution run ID equals Airflow DAG run ID; execution run ID equals dbt invocation ID; or a dbt result unique ID equals a manifest-entry unique ID. Every record contains its rule, relation kind, exact canonical fact references, and shared value.

Validation requires every reference to resolve within canonical bounded facts and equal the recorded value. Relationships cannot add source observations, diagnose, encode causal meaning, or reference truth/scenario metadata. With no qualifying equality, no relationship is emitted.

