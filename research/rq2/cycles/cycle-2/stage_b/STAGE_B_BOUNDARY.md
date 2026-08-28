# RQ2 cycle-2 Stage-B boundary

Status: **STAGE-B FROZEN — PRIMARY INFERENCE NOT AUTHORIZED**

Stage B binds the frozen Stage-A scientific contract to Google Gemini
`gemini-3.1-flash-lite`, GenerateContent v1beta, the frozen generation/runtime settings,
the cycle-2 provider state machine, 25 matched events, 50 immutable presentation files,
and one randomized execution order.

Qualification performance is gate-only evidence. The observed 10/25 correctness and 6/10
class span did not filter, weight, stratify, replace, reorder, or otherwise change any
event or scientific rule. All 25 events remain in the primary experiment.

The durable arm is the exact frozen T0 packet. The reconstruction arm uses the same renderer
and changes only the coherent `dbt-manifest`/`dbt-run_results` bundle to its frozen Tn
successor. Every unrelated artifact is unchanged. These properties were checked for all 25
matched events before this freeze.

The order seed is derived exclusively from a fixed domain, the Stage-A content commit, and
the canonical event-manifest hash—all fixed before qualification. It cannot depend on
qualification correctness, ground truth, prior model output, or treatment-effect
expectations. The order must never be regenerated after primary execution begins.

Only `DEFINITELY_NOT_EXECUTED` may be retry-eligible within the frozen bound. Ambiguous
submission consumes the request and makes the primary incomplete-invalid. A persisted
response permits local deterministic recovery only. A received but unpersisted response is
consumed with no retry. Event replacement, substitution, and fallback models are forbidden.

The primary estimand remains mean paired event-level durable correctness minus reconstruction
correctness. Nominal materiality remains ±0.10; with N=25, the first attainable material net
difference is ±0.12 (three net discordant pairs). Guardrails are unchanged, and the exact
discordant-pair McNemar/binomial calculation remains descriptive only.

Scope remains source-native dbt target-bundle replacement, predominantly near-term: minimum
29.821 seconds, median 110.712 seconds, maximum 408,196.277 seconds, 24/25 under 180 seconds,
two capture batches, and one cross-batch event. This does not establish long-term retention
decay or realistic postmortem delay and does not study Airflow log retention, PostgreSQL
drift, or external-reference decay.

This freeze does **not** authorize any provider request. Primary execution requires a new,
explicit user authorization bounded to the frozen Stage-B instrument-contract hash. It does
not authorize reconstruction-arm inference, durable-arm inference, fallback use, or any
other external inference by itself.
