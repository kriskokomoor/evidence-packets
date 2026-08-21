# RQ1 freeze candidate — not yet frozen

Status: `FREEZE_CANDIDATE READY — NOT YET FROZEN` once regenerated against the reviewed commit.

The exact proposed component versions, SHA-256 hashes, resolution states, and source references are recorded in `freeze_candidate/FREEZE_CANDIDATE.json`. The structural gate must return **PASS** after the reviewed commit is recorded.

All local protocol and apparatus components have concrete candidate hashes. The real-stack qualification matrix passes all local checks for 12 primary drivers. The proposed diagnostic subject is OpenAI Responses API, model snapshot `gpt-5.4-2026-03-05`, using the exact prompts, configuration, and schema in `freeze_candidate/`.

Provider qualification passed with two independent, stateless requests against one matched real execution. Both returned the pinned snapshot and distinct response/request IDs, with no conversation or previous response, `store=false`, no tools, parsed structured outputs, and completed resolver/grader plumbing. No comparative quality was computed or used for tuning.

No RQ1 study execution has occurred. This document does not freeze the experiment.
