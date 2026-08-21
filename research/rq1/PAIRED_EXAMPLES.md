# Paired pre-freeze examples — v0.3 lossless regeneration

The v0.2 generated outputs were superseded because packet omitted three visible leaves;
they are not retained as valid examples. The regenerated package includes `example_01` (nominal plumbing) and `example_02` (failure
plumbing). Both are synthetic methodological dry runs using the non-study abstaining test
double; neither is evidence about diagnostic performance.

In each pair, `source-artifacts.json` and `factual-inventory.json` are common inputs.
`presentation-a.json` preserves the source-native artifact—including its native name,
timestamp, media type, and content. `presentation-b.json` exposes the same extracted facts
as normalized pointer/value rows and may add relationships only where multiple captured
facts contain an equal native run/invocation/trace ID. `equivalence-derivation.json` maps
each public item back to artifact/fact IDs and reports no extra or omitted observations.

Airflow `/task_id` and `/observed_at` and dbt `/results/0/unique_id` now appear in native
conventional content and normalized packet facts. This follows the general decomposition
rule, not field-specific code. Each example has 2 artifacts, 7 source datums, 7 packet
facts, 1 relationship, and 1.0 coverage in both directions.

What did not change: captured content, timestamps, native identifiers, source identity,
capture notices, diagnostic task, output schema, or underlying facts. What changed:
organization, normalization, and explicit derived relationship presentation. Private
bookkeeping IDs and hashes appear in neither diagnostic input. Presentation files are
named A/B to avoid marketing labels in review artifacts.
