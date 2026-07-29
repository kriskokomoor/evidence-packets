# Architecture

The current implementation is a dbt-focused reference implementation of the
broader Evidence Packets concept. It preserves a strict separation between
generic evidence ingestion and dbt-specific projection.

> Evidence Packets are the atomic unit of observation. Incident Packets will be
> the atomic unit of incident-level reasoning.

## Evidence Sources

An evidence source is the stable logical identity for a configured collector
origin. In the current implementation that source type is `dbt`, keyed by a
stable source key resolved before collection begins.

`evidence_source` exists so repeated executions from the same logical dbt
project or environment do not need to infer identity from a single packet row.

## Collection Runs

`collection_run` is the durable record of one collection attempt. It is created
before artifact parsing so the system can retain failed attempts instead of
silently disappearing when required files are missing or invalid.

Current statuses are:

- `running`
- `success`
- `partial`
- `failed`
- `conflict`

The run is finalized independently from packet persistence, which allows the
lifecycle itself to become evidence.

## Evidence Artifacts

`evidence_artifact` stores the retained artifact outcome for each expected dbt
JSON artifact:

- `manifest.json`
- `run_results.json`
- `catalog.json`
- `sources.json`

Valid artifacts are sanitized and stored as canonical JSONB. Missing or invalid
artifacts still produce durable rows with explicit capture outcomes and
redacted error metadata.

## Evidence Packets

`evidence_packet` is the validated dbt-specific packet projection. It remains
invocation-centric: one packet represents one dbt invocation and includes the
derived invocation summary, runtime context, evidence descriptors, and node
execution payloads.

This table is immutable by design. Replay either points back to the existing
packet or records a conflict; it does not overwrite prior packet content.

## Node Executions

`node_execution` is the normalized relational projection of the packet's node
results. Each row is independently addressable by `(packet_id, unique_id)` and
retains relational fields such as status, relation name, adapter response, and
the collector-defined node payload.

This projection makes downstream querying practical without changing the packet
into a warehouse-specific relational model.

## Collection Lifecycle

The current service flow is:

```text
resolve source
-> create running collection_run
-> capture and persist artifact outcomes
-> require valid manifest.json and run_results.json
-> build dbt Evidence Packet
-> validate packet
-> persist inserted packet or classify replay/conflict
-> finalize collection_run
```

Required artifact failure terminates the run as `failed`. Optional artifact
failure can still produce a valid packet and a `partial` run.

## Generic Ingestion Versus dbt Projection

The critical architectural boundary is:

- generic ingestion: `evidence_source`, `collection_run`,
  `evidence_artifact`;
- dbt projection: `evidence_packet`, `node_execution`, dbt artifact parsing,
  target derivation, dbt-specific schema validation.

That separation allows new evidence sources to reuse the collection lifecycle
without forcing them into the dbt packet schema, while still preserving the
current dbt execution evidence shape.
