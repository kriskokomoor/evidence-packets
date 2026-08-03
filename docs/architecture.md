# Architecture

The current implementation is a dbt-focused reference implementation of the
broader Evidence Packets concept. It preserves a strict separation between
source-neutral collection infrastructure and the current dbt-specific packet
projection.

> Evidence Packets are the atomic unit of observation. Incident Packets will be
> the atomic unit of incident-level reasoning.

## Layer Model

The current architecture should be read as six distinct layers:

1. source-neutral collection infrastructure;
2. source-specific evidence extraction;
3. dbt-specific packet projection (version `0.2.0`, unchanged and still live);
4. source-adapter translation (`evidence_packets.adapters`);
5. source-neutral packet assembly (`evidence_packets.assembly`,
   `evidence_packets.domain`, version `0.3.0`);
6. later diagnostic-context projection.

Layers 1 through 5 are implemented today. Layer 6 remains a design target for
a later increment.

```text
Source records and captured artifacts
  (evidence_source, collection_run, evidence_artifact,
   the existing evidence_packet 0.2.0 projection)
              |
              v
Source-specific adapter
  (evidence_packets.adapters.dbt — the only adapter implemented so far)
              |
              v
Source-neutral Evidence Packet assembler
  (evidence_packets.assembly.Assembler)
              |
              +--> completeness
              +--> provenance
              +--> integrity
              |
              v
Versioned durable packet
  (evidence_packets.domain.EvidencePacketV030, schema_version "0.3.0")
              |
              v
Future deterministic evaluation
  (evidence_packets.domain.DiagnosticEvaluation / DeterministicFinding —
   types and schemas exist; no rules engine is implemented yet)
              |
              v
Future governed diagnostic projection
  (not implemented; explicitly out of scope for this increment)
```

Version `0.3.0` packets are assembled read-only today (via the
`evidence-packets assemble-packet` CLI command or
`evidence_packets.compatibility.v020.translate_legacy_context`); nothing is
persisted yet. See
[docs/design/v0.3.0-evidence-packet-model.md](design/v0.3.0-evidence-packet-model.md)
and
[docs/design/v0.2.0-to-v0.3.0-mapping.md](design/v0.2.0-to-v0.3.0-mapping.md)
for the model and field-by-field mapping.

## Source-Neutral Collection Infrastructure

The source-neutral collection substrate consists of:

- `evidence_source`
- `collection_run`
- `evidence_artifact`

This layer is responsible for source identity, collection lifecycle, artifact
capture outcomes, replay linkage, conflict metadata, integrity hashes, and
redaction provenance. Its job is to retain what was collected, what was
missing, and how the collection attempt resolved. It does not force every
source into dbt-specific packet fields.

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

## Source-Specific Evidence Extraction

The current extraction layer is dbt-specific. It understands:

- dbt artifact file names and schemas;
- dbt invocation identity;
- dbt target derivation;
- dbt node identity and status vocabulary;
- dbt adapter responses and relation metadata.

This layer converts dbt artifacts into a packet-shaped observation and its
normalized node projection.

## Current dbt-Specific Packet Projection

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

## Source-Adapter Translation

`evidence_packets.adapters.base.EvidenceSourceAdapter` is a `Protocol` that
turns one `AssemblyContext` (a source, a collection run, its captured
artifacts, and the current packet projection when one exists) into
source-neutral `SubjectEvent`, `EvidenceItem`, `ExpectedEvidence`, and
`CorrelationKey` values. An adapter never decides packet identity, schema
version, final integrity, cross-adapter deduplication, or completeness — the
assembler owns those so behavior stays consistent no matter how many
adapters contribute.

`evidence_packets.adapters.dbt.DbtSourceAdapter` is the only adapter
implemented so far. It confines every dbt-specific concept (invocation IDs,
node unique IDs, adapter responses, dbt exit codes, artifact file names) to
`adapters/dbt/mapping.py` and namespaced identifiers (`dbt.*`, `git.*`). It
also wraps the complete, unmodified `0.2.0` (or `0.1.0`) packet document as
one `legacy.evidence_packet.v0_2_0` evidence item, so a field this adapter
does not individually promote is never silently dropped.

## Source-Neutral Packet Assembly

`evidence_packets.assembly.Assembler` combines one or more adapters over an
`AssemblyContext` into a single `EvidencePacketV030`
(`evidence_packets.domain`, schema version `0.3.0`). No required field on
that model may depend on a specific source. The assembler:

- selects the adapter(s) whose `supports()` matches the context, and raises
  `AssemblyError` if none or more than one do;
- always adds one source-neutral `collection.run` evidence item straight
  from the `collection_run` row, independent of which adapter ran, so
  collection lifecycle status (`running`/`success`/`partial`/`failed`/
  `conflict`, replay linkage, conflict hashes) stays distinguishable from
  subject execution status for every current and future adapter;
- combines and deduplicates correlation keys;
- computes `PacketCompleteness` from the adapter's `ExpectedEvidence`
  declarations (`complete`, `partial`, `incomplete`, or `unknown`);
- derives a stable `packet_id` (`uuid5` of the legacy packet id or collection
  run id), so repeated read-only assembly of the same collection run is
  idempotent rather than fabricating a new identity every time;
- computes a reproducible `packet_content_hash` over the canonical `0.3.0`
  document, excluding `packet_id`, `created_at`, and the `integrity` block
  itself — the same pattern the `0.2.0` `packet_hash` already uses for
  `identity.packet_id` / `identity.packet_created_at`.

`evidence_packets.compatibility.v020` reads the sanitized fixture corpus or a
live database into an `AssemblyContext` (`reader.py`), runs it through the
dbt adapter and assembler (`translator.py`), and — separately from JSON
Schema validation, which can only prove shape, not content — an explicit
`SEMANTIC_COVERAGE_MATRIX` (`semantic_coverage.py`) classifies every
meaningful `0.2.0` semantic as `preserved_directly`,
`preserved_in_source_specific_evidence`, `preserved_in_legacy_payload`,
`explicit_missing_evidence`, or `intentionally_unsupported`, with a checker
that fails the moment a category silently regresses.

This is entirely additive: the existing `evidence_source` / `collection_run`
/ `evidence_artifact` / `evidence_packet` / `node_execution` tables and the
`0.2.0` collection flow are unchanged. Version `0.3.0` packets are assembled
read-only today (no new table, no migration); the architecture does not
block adding persistence for them later.

## Deterministic Evaluation (Types Only)

`evidence_packets.domain.DiagnosticEvaluation` and `DeterministicFinding`
(with `schemas/diagnostic-evaluation-v0.1.0.schema.json` and
`schemas/deterministic-finding-v0.1.0.schema.json`) establish the identifiers
and separation a future rules engine needs: an evaluation is keyed to a
`packet_id` and a `ruleset_id`/`ruleset_version`; a finding cites the
`evidence_refs` it was derived from. Findings are judgments, never treated as
immutable source evidence, and are never embedded inside
`EvidencePacketV030` itself — they belong to a separate, re-runnable
evaluation lifecycle. No rules engine is implemented in this increment.

## Later Diagnostic-Context Projection

Diagnostic-context projection is explicitly later work. It is expected to sit
beside the durable evidence model rather than replacing it. Examples include:

- incident-oriented projections;
- assistant-facing summaries;
- deterministic finding bundles;
- later PostgreSQL-native runtime correlation.

Those projections should consume retained evidence and identifiers from the
durable layers above rather than mutating the stored Evidence Packet itself.
