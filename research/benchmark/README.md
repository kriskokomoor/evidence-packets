# Evidence Packet Benchmark v0.1

Evidence completeness is the degree to which a packet contains independently
specified observations needed to distinguish a known operational condition from
plausible alternatives. It is not the percentage of packet schema fields populated.

Ground truth belongs to versioned scenario definitions in `scenarios/`; it is never
embedded in an Evidence Packet. The deterministic evaluator matches each scenario's
required and optional expectations against packet evidence by source/type, subject,
payload field/value, time, provenance, integrity, and correlation.

## Confidence levels

- Level A creates complete synthetic packets for every canonical scenario. It validates
  schema semantics, matching, scoring, evidence gaps, and answerability deterministically.
- Level B mutates disposable packet copies by removing evidence/provenance/integrity or
  correlation. It validates sensitivity against packet-shaped structures, not collectors.
- Level C drives an explicitly configured isolated local stack through the normal
  collection path. It validates end-to-end observability but remains environment-specific.

Run `evidence-packets benchmark all`, `benchmark scenario ID`, `benchmark level A`,
`benchmark level B`, or `benchmark report`. Level C is deliberately guarded; see
`level_c/harness.py`.

Diagnostic answerability means only that required evidence exists to support a diagnosis.
No diagnostic system, LLM, remediation, or agent is evaluated here.

Known limitations: Airflow and PostgreSQL have bounded structured-artifact adapters but
no site-specific live collectors in this repository; Level C requires local services and was not executed for
the checked-in report; unexpected evidence is reported but not semantically classified;
and temporal matching currently supports within-subject and bounded-near relationships.
