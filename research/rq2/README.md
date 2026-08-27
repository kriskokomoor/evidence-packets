# RQ2 — evidence durability

Status: **DRAFT / PRE-FREEZE — NO PRIMARY EXECUTION HAS OCCURRED**

RQ2 studies whether preserving execution-time evidence improves later diagnostic
correctness when source-native evidence is replaced. RQ1 is complete and supplies an
immutable source corpus for some RQ2 fixtures; its captures, audits, references, and study
records remain under `research/rq1/`.

Canonical RQ2 artifacts:

- design: `DESIGN.md`;
- durability matrix and retention validation: `EVIDENCE_DURABILITY_MATRIX.md` and
  `AIRFLOW_RETENTION_VALIDATION.md`;
- reviews: `ADVERSARIAL_REVIEW.md` and `INDEPENDENT_REVIEW.md`;
- fixture validation: `fixture_validation/`;
- freeze candidate: `FREEZE_CANDIDATE_DRAFT.md` and `freeze_candidate/`;
- result-finalizer contract: `RESULT_FINALIZER_SPEC.md`.

RQ2 may consume immutable RQ1 source captures; RQ1 does not depend on RQ2.
