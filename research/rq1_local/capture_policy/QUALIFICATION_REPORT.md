# Local capture-policy qualification report

> LOCAL CAPTURE POLICY QUALIFICATION — NOT RQ1 STUDY DATA

## Decision

**QWEN3.5-4B NOT YET QUALIFIED**

The bounded policy and structured-output mechanism worked, but the predeclared diagnostic criterion did not: both missing-relation outputs labeled the class `dbt SQL/execution failure` and relegated the missing relation to causal explanation/alternative. Exact-class correctness is therefore 2/3, despite strong grounding in 3/3. A telemetry defect also omitted process-tree peak RSS; system-wide RAM was sampled but is not mislabeled as RSS. No outcome-driven prompt tuning or rerun was performed.

| Metric | Result |
|---|---:|
| Qualification cases | 3 |
| Old mean conventional tokens | 5,318 |
| New mean conventional tokens | 2,053 |
| Old mean packet tokens | 5,318 (same-input qualification proxy) |
| New mean packet tokens | 5,341 |
| Context reduction conventional | 61.4% |
| Context reduction packet | -0.4% (packet traceability overhead) |
| Max bounded input tokens | 5,536 |
| Source→packet coverage | 100% |
| Packet→source coverage | 100% |
| 4B correctness | 2/3 exact class in both views |
| 4B schema-valid outputs | 6/6; 3/3 cases |
| 4B mean wall time | 426.6 s/request |
| 4B peak RSS | not recorded (telemetry defect) |
| System RAM used, before/peak | 7.89/10.95 GiB |
| 4B peak swap used | 1.50 GiB |
| Sustained swap I/O observed | no; longest active run 13 s |
| Projected 60-pair runtime | 14.22 h serial |
| External paid calls | **0** |

The historical example contains 455,326 materialized source bytes. `manifest.json` contributes 437,732 bytes (~109,433 bytes/4 tokens), 96.14%; Airflow log 14,205 bytes (3.12%); run results 3,096 bytes (0.68%); Airflow state 145 and PostgreSQL observation 148 bytes (0.03% each). The manifest is project-scoped and dominated by package macros; it is not removed merely for size, but replaced by an auditable execution-derived slice.

## Required answers

1. The complete dbt manifest dominated prior context (96.14% of materialized source bytes in the measured hosted example).
2. It is replaced by run-result unique IDs plus exactly one direct dependency/parent hop and zero child hops.
3. Seeds come from the invocation artifact and graph edges, never a scenario label, truth, failure message branch, or treatment.
4. Package macros/docs, unrelated nodes, grandparents, children, unrelated DAG history/logs, full PostgreSQL catalog, and unreferenced relations are excluded.
5. Original identity, bytes, SHA-256, policy ID, captured/excluded counts, and explicit truncation/gap records audit exclusions without exposing content.
6. No. Both views derive from one canonical hash; qualification coverage is 1.0 in both directions and presentation source-query count is zero.
7. Typical exact inputs are ~2.05K conventional and ~5.34K packet tokens, naturally below the preferred 8K–16K band and below the 24K maximum.
8. Yes: schema validity improved from 1/3 prior 4B outputs to 3/3 cases (6/6 paired outputs), using strict grammar and a 512-token ceiling with zero repairs.
9. Conventional mean dropped materially; packet requests remained larger/slower. Overall paired mean was 853.2 seconds, projecting 14.22 hours for 60 serial pairs.
10. The 32 GiB swap prevented capacity failure. Peak occupancy was 1.50 GiB; paging occurred in 20.3% of one-second intervals but never for 60 seconds continuously (maximum 13), so no sustained thrashing was observed.
11. No.
12. Exact missing-relation classification remains 2/3 rather than 3/3, and peak process RSS telemetry is incomplete. This points to class-boundary/model-output behavior plus a harness measurement defect, not context length, schema enforcement, OOM, or sustained thrashing.
13. The policy implementation and artifacts are ready for adversarial review; the model is not ready for study selection and the policy is not frozen pending that review.
14. No local RQ1 study result was generated. These are synthetic qualification cases only.

NEXT GATE:
Independent review of bounded capture policy before local RQ1 freeze.
