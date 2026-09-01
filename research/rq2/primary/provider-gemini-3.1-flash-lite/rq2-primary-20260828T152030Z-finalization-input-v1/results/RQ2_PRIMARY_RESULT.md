# RQ2 dbt replacement primary result

## Execution validity and completeness

Validity: **PASS** — 25 matched pairs, 50 observations, 0 failures, 0 retries; response/context IDs unique; requests stateless and isolated.

## Manipulation checks

All 25 per-pair manipulation records passed; their T0/durable/reconstruction hashes, changed/unchanged artifacts, deterministic-replay results, and common renderer/schema checks are preserved in JSON.

## Frozen primary result

| Arm | Correct | Rate | Mean unsupported assertions | Justified abstention |
|---|---:|---:|---:|---:|
| durable | 8/25 | 0.320 | 0.720 | 0.000 |
| reconstruction | 5/25 | 0.200 | 1.320 | 0.000 |

Durable-minus-reconstruction correctness: **0.120**.
Materiality threshold: 0.100; decisions use unrounded values. Durable guardrail: True; reconstruction guardrail: False.

## Paired and matched outcome summary

Durable-only correct: 6; reconstruction-only correct: 3; ties: 16.
Paired correctness differences: `[0, 0, 0, 0, 0, 1, 0, 1, -1, -1, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, -1, 0, 1]`.

## Secondary outcomes

Replacement verification — 25 events; all valid: True.
Justified abstention — durable 0.000; reconstruction 0.000; paired difference 0.000.
Unsupported assertions — durable 0.720; reconstruction 1.320; paired difference -0.600.

## Operational results

Durable input tokens: total 8204048.000, mean 328161.920, median 327769.000; output tokens: total 16046.000, mean 641.840, median 627.000; latency seconds: total 111.324, mean 4.453, median 4.207; retries 0; cost USD UNAVAILABLE.
Reconstruction input tokens: total 8203837.000, mean 328153.480, median 327749.000; output tokens: total 15390.000, mean 615.600, median 606.000; latency seconds: total 124.070, mean 4.963, median 4.203; retries 0; cost USD UNAVAILABLE.
Provider failures: 0; total provider cost USD: UNAVAILABLE; pricing metadata: `{"source_id": null, "status": "UNAVAILABLE"}`. Pricing is operational metadata and is not a scientific verdict gate.

## Statistical descriptive exact-test result

exact binomial/McNemar: 9 discordant pairs; two-sided p-value 0.507812. Descriptive only; not a verdict gate.

## Bounded SQL case-study result

Status: NOT_EXECUTED; never pooled into the primary estimate.

## Limitations and scope

- Verified dbt T0-to-Tn timing: minimum 29.821 seconds; median 110.712 seconds; maximum 408196.277 seconds (~4.72 days); 24/25 events under 180 seconds; 2 capture batches; 1 cross-batch event.
- The study primarily tests near-term source-native dbt target replacement.
- It does not establish long-term durability or represent realistic postmortem diagnosis delays generally.
- It does not test retention expiration, log loss, PostgreSQL drift, or external-reference decay.
- Results are limited to one reference stack, simulated reconstruction from captured successors, and the qualified instrument's competence.
- The single SQL event is a bounded case study and is not replicated primary evidence.

## Exploratory findings

EXPLORATORY — NOT A FROZEN PRIMARY RESULT: none reported.

## Integrity, immutability, and provenance

Finalizer: `evidence_packets.rq2.finalize_primary:v0.1.0`; event manifest: `sha256:64e225733987227bcb379150c37edca6c05c43be5ae2e94e842fb0adb67a8f9d`; instrument contract: `sha256:944fb9183f050976cfe38c9a493118bc01e34b3eda6039e07289981625189b7e`.
Observation tree before: `sha256:bfa82193e1dca33b9e1835b5ff28ffe6b792d0cdd5e0886692cba6de486d288d`; after: `sha256:bfa82193e1dca33b9e1835b5ff28ffe6b792d0cdd5e0886692cba6de486d288d`; unchanged: True.

## Final frozen verdict

Final verdict: `RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE`
