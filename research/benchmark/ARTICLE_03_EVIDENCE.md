# Can We Trust the Packet? — Article 03 evidence package

| Claim | Status | Evidence |
|---|---|---|
| Synthetic validation alone overstated real collector capability | OBSERVED | Level A: 5/5 answerable; baseline Level C: 0/5 |
| The dbt-only path omitted cross-source evidence | OBSERVED | Nine baseline required-observation gaps |
| Bounded collection improved measured completeness | OBSERVED | Mean 0.10 to 1.00 across five reruns |
| Improved packets supported deterministic distinctions | OBSERVED | 5/5 improved answerable under v0.1 rules |
| Current packets are minimal | OBSERVED FALSE | All five classified `OVER_COLLECTED` |
| Results generalize to production | NOT YET TESTED | One isolated local stack and five artificial faults |
| Answerability implies correct automated diagnosis | NOT YET TESTED | No diagnostic system was used |

## Evidence narrative

1. Synthetic packets necessarily contained every modeled observation; they could not show
   whether collectors actually produced those observations.
2. Airflow introduced healthy execution, invalid SQL, failing uniqueness validation,
   absent relation, and pre-dbt task failure in a dedicated namespace.
3. Level A predicted all five would be answerable at complete evidence.
4. Existing real collection captured only part of healthy evidence and none of the required
   pairs for four faults; the pre-dbt failure produced no packet.
5. Missing Airflow/PostgreSQL evidence, payload-shape mismatch, correlation, and integrity
   gaps were preserved and classified.
6. Bounded task-state, database probes, dbt summaries, lifecycle, and correlation were added.
7. New executions—not modified baseline packets—raised mean completeness from 0.10 to 1.00.
8. All five reruns became answerable under deterministic rules.
9. Level A got the distinguishing concepts right but its implicit collector-availability
   assumption wrong. Real packets also contained useful connection/schema evidence absent
   from required expectations.
10. Generality, scheduling/executor differences, temporal behavior, retries, evidence
    ablation, and automated diagnostic correctness remain unproven.

Machine-readable support is in `reports/level-c-validation.json`, phase-specific packet and
result directories under `level_c/`, and per-scenario comparisons under
`level_c/comparisons/`. These observations support a narrow claim: on this isolated stack,
bounded collector additions made five controlled conditions answerable under Benchmark
v0.1. They do not establish general trustworthiness.
