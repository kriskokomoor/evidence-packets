# RQ1 Local v0.2 execution-apparatus revision

This is a new freeze candidate, not an in-place mutation of the prior freeze. The prior methodology, model/runtime pins, 60-pair manifest, 120-trial order, and randomization seed remain authoritative and unchanged.

The sole methodological addition is the missing subject-execution apparatus. A scenario-aware controller establishes each prospectively frozen operational condition in a fresh local PostgreSQL container and invokes dbt through a real Airflow DAG. The existing v0.2 collector remains scenario-blind and creates one canonical bounded capture. The existing v0.2 presentation implementation derives both presentations from that capture.

All 60 subject executions and bindings are generated before any diagnostic inference. This sequencing prevents diagnostic results from influencing later subject executions. Every accepted binding is immutable, atomically written, and gated on execution validity, artifact hashes, same-evidence equivalence, leakage, and relationship traceability. The binding-gated diagnostic runner refuses to begin unless the complete 60-pair corpus validates.

Each repetition uses the unique execution identity already frozen in the manifest, a fresh Airflow run, and a fresh ephemeral PostgreSQL 16.2 container. The container is removed after each execution, providing reset and cross-run isolation. Scenario truth remains in the controller/setup side and is never passed to the scenario-blind collector or either diagnostic presentation.

This candidate is ready for independent re-freeze review. It is not frozen, and no diagnostic study request has been executed.
