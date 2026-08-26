# RC1 provider-substitution execution note

The intended primary study remains the experiment frozen by `research/rq1/study/FREEZE_RECORD.json`:

- study-content commit: `023afae15e9f52f41d500e393579a7d135c87945`
- freeze-attestation commit: `cd634700866db82d7bd82efd4b3a6a233ed8f4a6`
- formal freeze-record commit: `5079194411fa4af4c593e3803e4db081f472a3eb`
- 12 primary scenario classes, five genuine repetitions each, 60 matched pairs, and 120 diagnostic requests
- presentation conditions: conventional/raw and Evidence Packet
- immutable randomized order recorded in `research/rq1/study/STUDY_PLAN.json`

Provider substitution may change inference plumbing and provider-required configuration only. It must not change experimental content, prompts, evidence representations, scenario definitions, grading, metrics, equivalence requirements, or interpretation criteria.

The local inference run was not part of the primary study and will not be pooled with hosted-provider results.

Fresh one-shot/stateless contexts, the frozen strict structured-output schema, presentation-neutral citation/reference resolution, evidence-equivalence checks, grader, metrics, scenario configuration, repetition policy, and recorded ordering remain mandatory.

## Pre-substitution drift gate

All 25 freeze-candidate component hashes match their attested values. The post-freeze modification to `research/rq1/reference/models/unit_01.sql` was reconciled on 2026-08-26 by restoring its exact content from the frozen study-content commit. The reconciliation is documented in `research/rq1/audits/2026-08-26-unit-01-freeze-reconciliation/RECONCILIATION_NOTE.md`.

The untracked `research/rq1/study/runs/` and `research/rq1/audits/2026-08-21-cost-pause/` trees are execution/audit outputs, not changes to the attested study definition. The `research/rq1_local/` commits after the primary freeze define a separate local apparatus and do not supersede the frozen primary experiment.
