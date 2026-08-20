# Level C Validation Report v0.1

## Method

Five controlled conditions ran on an isolated namespace in an existing local Docker
Airflow 3.2.2, dbt Core 1.11.5/dbt-postgres 1.10.0, and PostgreSQL 16.2 stack. Airflow
invoked the repository's normal dbt wrapper; dbt artifacts were persisted through the
normal Evidence Packet storage and v0.3.0 assembly path. Baselines were frozen before
adding bounded Airflow state, PostgreSQL connection/relation, dbt status-summary, and
cross-source lifecycle/correlation collection.

The first attempt failed because the worker exposed neither `ep-dbt` nor `dbt` under the
operator's replacement environment. This was classified `ENVIRONMENTAL_LIMITATION`; the
DAG was corrected to use the mounted module entry point and inherit the worker PATH.

## Results

| Scenario | Baseline completeness | Baseline answerability | Improved completeness | Improved answerability |
|---|---:|---|---:|---|
| Healthy execution | 0.50 | NOT_ANSWERABLE | 1.00 | ANSWERABLE |
| dbt model SQL failure | 0.00 | NOT_ANSWERABLE | 1.00 | ANSWERABLE |
| dbt test failure | 0.00 | NOT_ANSWERABLE | 1.00 | ANSWERABLE |
| Missing PostgreSQL relation | 0.00 | NOT_ANSWERABLE | 1.00 | ANSWERABLE |
| Airflow failure before dbt | 0.00 | NOT_ANSWERABLE | 1.00 | ANSWERABLE |

Baseline mean required completeness was 0.10; improved mean was 1.00. Baseline had nine
missing required observations, one correlation failure, and one integrity failure. The
improved evaluations had none of those failures.

## Evidence gaps and collector changes

The dbt-only baseline did not observe Airflow state or PostgreSQL relation state, emitted
aggregate dbt structures whose payload shape did not match status expectations, lacked a
cross-source correlation key, and derived `dbt.invocation` without item-level integrity.
These are classified as nine `COLLECTOR_GAP`, one `CORRELATION_GAP`, and one
`INTEGRITY_GAP`; no expectation error was observed.

The bounded improvement added terminal Airflow task state and attempt metadata, a direct
connection probe, information-schema relation/schema observations, integrity-bearing dbt
status summaries, explicit cross-source collection lifecycle, and exact benchmark-run
correlation. Original raw evidence was preserved.

## Level A versus Level C

Level A correctly predicted the evidence distinctions needed, but materially overstated
the pre-improvement collector's ability to produce them: all five synthetic scenarios
were answerable while none of the baselines were. Real execution also produced useful
`postgres.connection`, `postgres.schema`, collection lifecycle, raw dbt artifacts, and
Airflow log/state evidence beyond the scenario's matched requirements. No historical
Level A result or scenario expectation was changed.

## Deterministic answerability challenge

- Healthy: Airflow task success plus dbt invocation success distinguishes execution from
  orchestration prevention and workload failure; PostgreSQL connection/schema evidence
  supplies useful supporting context.
- SQL failure: Airflow attempted the workload, dbt node status was `error`, PostgreSQL
  connected, and the source schema existed, distinguishing model SQL execution failure.
- Test failure: model execution succeeded while a dbt test node was `fail`, separating
  validation failure from compilation/model execution failure.
- Missing relation: PostgreSQL connected, the source schema/input relation existed, the
  named target relation was absent, and dbt attempted execution with `error`.
- Pre-dbt Airflow failure: Airflow task state was `failed`, no dbt packet existed, and the
  cross-source collection lifecycle completed, separating orchestration failure from dbt.

Ground truth was used to assess these explanations, never as evidence within a packet.

## Evidence minimality

All improved packets are classified `OVER_COLLECTED`, not approximately sufficient. The
matched state summaries, connection/relation observations, lifecycle, integrity, and
correlation are required or useful, but retained manifest/run-results/legacy packet data
and 50 total unexpected/unclassified items across evaluations exceed the apparent minimum.
Raw evidence remains preserved pending a separate ablation study.

## Limitations

This is five artificial faults on one local stack, using Airflow `dags test` rather than a
scheduled production executor run. Airflow task evidence was parsed from bounded run logs;
PostgreSQL observations cover only explicitly queried objects. Adapter behavior, temporal
relationships, retries, remote storage, and other evidence sources remain untested. Five
successful reruns do not generally validate Evidence Packets or automated diagnosis.
