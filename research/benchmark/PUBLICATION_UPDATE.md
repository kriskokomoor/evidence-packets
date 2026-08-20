# Research-page publication update

## Technical Research Path status

- Evidence completeness: **controlled fault-injection validation completed for five
  PostgreSQL/dbt/Airflow scenarios; baseline gaps and bounded collector improvements are
  documented**. Retain “in progress”; generality is not established.
- Synthetic/fault-injected testing: **Level A covers 10 scenarios, Level B covers mutation,
  and five isolated Level C scenarios were executed and rerun after bounded improvements**.

## Draft research log entry

Evidence Packet Benchmark v0.1 introduced independent ground-truth scenarios, expressive
expected-evidence contracts, deterministic completeness and answerability evaluation, and
JSON/Markdown reporting. Ten PostgreSQL/dbt/Airflow conditions have synthetic coverage.
Disposable mutations exercise missing evidence, provenance, integrity, and correlation.
A Docker-isolated Level C run executed five Airflow/dbt/PostgreSQL conditions. Baseline
mean completeness was 0.10 with 0/5 answerable; nine collector gaps, one correlation gap,
and one integrity gap were observed. New executions after bounded collection reached mean
completeness 1.00 and 5/5 answerable under deterministic v0.1 rules. Packets remained
over-collected. These findings apply only to this controlled local stack.

## Artifact references

- Packet schema: `src/evidence_packets/schemas/evidence-packet-v0.3.0.schema.json`
- Scenario schema and corpus: `src/evidence_packets/schemas/benchmark-scenario-v0.1.0.schema.json`, `research/benchmark/scenarios/`
- Result schema: `src/evidence_packets/schemas/benchmark-result-v0.1.0.schema.json`
- Methodology: `research/benchmark/methodology/METHODOLOGY.md`
- Representative report: `research/benchmark/reports/generated/benchmark-report.md`
- Reference implementation: `src/evidence_packets/benchmark/`
- Level C methodology: `research/benchmark/level_c/README.md`
- Level C results: `research/benchmark/reports/level-c-validation.json`
- Baseline/improved comparisons: `research/benchmark/level_c/comparisons/`
- Validation report: `research/benchmark/reports/level-c-validation.md`

## Article 03 — “Can We Trust the Packet?” outline

1. Define completeness against independent ground truth.
2. Describe the 10-condition corpus and critical evidence contracts.
3. Show deterministic Level A completeness and answerability results.
4. Demonstrate how Level B omissions change answerability despite packet size.
5. State provenance, integrity, correlation, adapter, and Level C limitations.
6. Specify the live experiments required before broader trust claims.
