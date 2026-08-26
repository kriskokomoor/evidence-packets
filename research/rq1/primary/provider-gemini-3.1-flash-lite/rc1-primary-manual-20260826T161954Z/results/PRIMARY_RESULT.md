# RC1 frozen primary result

Execution: `rc1-primary-manual-20260826T161954Z`

Validity: **PASS** — 60 pairs / 120 observations.

## Frozen Primary Results

Primary outcome: paired repetition-level diagnostic correctness. The effect is packet correctness minus conventional correctness; |effect| >= 0.10 is material only with the frozen unsupported-assertion and justified-abstention guardrails.

| Condition | Correct | Rate | Mean unsupported assertions | Mean evidence support |
|---|---:|---:|---:|---:|
| conventional | 13/60 | 0.217 | 1.867 | 0.047 |
| packet | 12/60 | 0.200 | 1.150 | 0.569 |

Packet-minus-conventional correctness: **-0.017**.
Matched pairs: 2 packet-only correct, 3 conventional-only correct, 55 ties.
Formal interpretation: **no_demonstrated_packet_advantage**.

No statistical significance test or additional standardized effect size was predeclared.

### Scenario classes

| Scenario | Reps | Conventional | Packet | Difference | Direction |
|---|---:|---:|---:|---:|---|
| impl-001 (nominal-execution) | 5 | 1/5 | 1/5 | 0.000 | tie |
| impl-002 (relation-absence) | 5 | 1/5 | 0/5 | -0.200 | conventional |
| impl-003 (database-unavailable) | 5 | 0/5 | 0/5 | 0.000 | tie |
| impl-004 (invalid-sql) | 5 | 5/5 | 5/5 | 0.000 | tie |
| impl-005 (upstream-schema-change) | 5 | 0/5 | 1/5 | 0.200 | packet |
| impl-006 (data-quality-unique) | 5 | 1/5 | 0/5 | -0.200 | conventional |
| impl-007 (numeric-computation-error) | 5 | 5/5 | 5/5 | 0.000 | tie |
| impl-008 (orchestration-preflight-stop) | 5 | 0/5 | 0/5 | 0.000 | tie |
| impl-009 (execution-time-limit) | 5 | 0/5 | 0/5 | 0.000 | tie |
| impl-010 (transient-retry-recovery) | 5 | 0/5 | 0/5 | 0.000 | tie |
| impl-011 (upstream-schema-change) | 5 | 0/5 | 0/5 | 0.000 | tie |
| impl-012 (data-quality-null) | 5 | 0/5 | 0/5 | 0.000 | tie |

## Operational Results

- conventional: 9,033,005 input tokens, 39,305 output tokens, mean/median latency 3.146/2.869s, cost $2.3172.
- packet: 18,045,426 input tokens, 40,271 output tokens, mean/median latency 3.805/3.589s, cost $4.5718.
- Total primary spend: $6.8890.
- Input-token packet/conventional ratio: 1.998.
- Output-token packet/conventional ratio: 1.025.

## Exploratory Observations

No exploratory metric is used to alter the frozen verdict. Scenario heterogeneity above is the predeclared scenario-level direction report.

## Limitations

Citation resolution is a frozen secondary measure. Unresolved citations remain unresolved and diagnoses were not modified. This exploratory RC1 makes no high-powered significance claim.

Final verdict: `RC1_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE`
