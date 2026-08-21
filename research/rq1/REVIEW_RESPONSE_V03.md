# RQ1 review response v0.3 — study preparation

Status: **P1-1 CLOSED; P1-2 CLOSED; P1-3 CLOSED**.

## P1-1 — structural freeze resolution

Defect: readiness was inferred from placeholder-like prose. Resolution: `FreezeComponent` now requires an explicit `RESOLVED` enum, concrete version, SHA-256 content hash, and source reference for every required component. Provider aliases are rejected. Missing, duplicate, unresolved, unhashed, or unpinned records fail structurally. Code: `freeze.py`; tests: `test_freeze_refuses_missing_or_unfrozen_components` and `test_freeze_accepts_only_complete_concrete_component_records`. Qualification evidence: `freeze_candidate/FREEZE_GATE_VALIDATION.json`. Remaining risk: none in the gate itself; the current failure is intentional and accurate.

## P1-2 — presentation-neutral evidence references

Defect: packet pointers could make support easier to express than conventional grounding. Resolution: both treatments emit the same public `EvidenceReference` schema; a private resolver maps source/native coordinates, prose-associated quoted values, or pointers to canonical facts. Exactly one match is resolved; zero is unsupported; multiple are ambiguous. The grader uses that result identically for evidence support and unsupported assertions. Code: `references.py`, `diagnosis.py`, and `grading.py`; design: `freeze_candidate/REFERENCE_RESOLUTION.md`; adversarial tests cover equal underlying facts and duplicate values. Remaining risk: natural-language descriptions remain secondary hints; scoring depends on frozen coordinates/value matching, not semantic generosity.

## P1-3 — provider/model/config and adjudication

Defect: no real subject or frozen ambiguity path. Resolution: the candidate selects OpenAI Responses API with snapshot `gpt-5.4-2026-03-05`, low reasoning effort, provider-default temperature, no tools, no retries, `store=false`, no conversation/previous response, a strict shared schema, frozen prompts, and a fresh one-shot runner. Deterministic ontology mapping precedes blinded human ambiguity adjudication. Code/config: `diagnosis.py` and `freeze_candidate/`. Two pre-response mechanical attempts returned HTTP 400. The integration corrections removed the unsupported temperature parameter and restricted citation `quoted_value` to JSON scalars, matching the factual inventory's leaf decomposition and the provider's strict-schema rules. No diagnostic response existed to inspect or tune during these corrections; the complete matched pair was then rerun.

## Real-stack qualification

Twelve neutral drivers executed twice on Airflow 3.2.2, dbt-core 1.11.5/dbt-postgres 1.10.0, and PostgreSQL 16.2. Naming, leakage, bidirectional lossless equivalence, relationship derivation, behavior, and repetition checks pass locally. Three superseded attempts remain preserved and explicitly invalidated. See `qualification/QUALIFICATION_MATRIX.md`.

## Retained P2 limitations

The corpus remains intentionally small; JSON/YAML exhaustive decomposition is better exercised than text/binary losslessness; one provider/model limits external validity; the exploratory sample is not powered for broad significance claims; and manual ambiguity adjudication introduces residual judgment despite blinding. None became an implementation blocker.
