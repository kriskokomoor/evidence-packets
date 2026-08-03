# Evidence Packets

Evidence Packets are immutable records of operational evidence, designed to
preserve what was observed, what was missing, how it was collected, and how
replay was resolved.

This repository is the current reference implementation. Its present scope is
dbt execution evidence captured into PostgreSQL.

> Evidence Packets are the atomic unit of observation. Incident Packets will be
> the atomic unit of incident-level reasoning.

## Why Evidence Packets

Operational systems usually optimize for successful execution summaries. This
project takes a different stance:

> The project does not merely collect successful dbt results. It records the
> lifecycle, provenance, availability, integrity, and quality of the evidence
> itself.

That distinction matters when failures, missing artifacts, redaction, retries,
and conflicting replays become more important than the happy path.

## Current Scope

Implemented today:

- dbt artifact collection from `manifest.json`, `run_results.json`,
  `catalog.json`, and `sources.json`;
- a generic evidence-ingestion foundation with `evidence_source`,
  `collection_run`, and `evidence_artifact`;
- immutable dbt-specific `evidence_packet` and `node_execution` projections in
  PostgreSQL (schema version `0.2.0`, unchanged);
- packet validation, replay detection, conflict retention, and redaction;
- an optional `ep-dbt` wrapper plus post-run collection through the
  `evidence-packets` CLI;
- a read-only corpus assessment module and sanitized version `0.2.0` fixture
  corpus;
- a source-neutral version `0.3.0` Evidence Packet domain model
  (`evidence_packets.domain`), a source-adapter protocol with dbt as the
  first adapter (`evidence_packets.adapters`), a source-neutral packet
  assembler (`evidence_packets.assembly`), and a version `0.2.0`
  compatibility layer with a test-enforced semantic-coverage matrix
  (`evidence_packets.compatibility.v020`) — see
  [docs/design/v0.3.0-evidence-packet-model.md](docs/design/v0.3.0-evidence-packet-model.md).

Planned but not implemented here:

- a PostgreSQL-native runtime evidence adapter (the next planned evidence
  source), Airflow, Git-repository, or other adapters;
- persistence of version `0.3.0` packets (assembly is read-only today);
- a deterministic diagnostic rules engine (only the `DiagnosticEvaluation` /
  `DeterministicFinding` types and schemas exist);
- Incident Packets;
- policy evaluation;
- LLM recommendations or assisted diagnosis;
- automated remediation;
- a stable public API guarantee.

## Core Guarantees

- Collection attempts are durable when a DSN is configured, including failures.
- Required and optional artifacts are tracked separately.
- Exact replay creates another collection run without duplicating packets.
- Conflicting replay is visible and never overwrites the original packet.
- Sanitized retained artifacts and packets use stable content hashing.
- Redaction is explicit, versioned, and bounded to implemented rules.

## Architecture Overview

The implementation separates generic evidence ingestion from dbt-specific
projection, and separates the dbt-specific packet from a source-neutral
packet assembled above it:

```text
dbt invocation
  -> collection_run
  -> evidence_artifact rows
  -> validated evidence_packet (version 0.2.0, dbt-specific)
  -> node_execution projection
       |
       v
  dbt source adapter (evidence_packets.adapters.dbt)
       |
       v
  source-neutral packet assembler (evidence_packets.assembly)
       |
       v
  EvidencePacketV030 (version 0.3.0, source-neutral, read-only today)
```

`evidence_source`, `collection_run`, and `evidence_artifact` provide the
generic ingestion lifecycle. `evidence_packet` and `node_execution` remain the
current dbt-specific evidence model and are unchanged. The `0.3.0` assembly
path is additive: it reads existing collection records and does not persist
anything new.

See [docs/architecture.md](docs/architecture.md) for the detailed model,
[docs/design/v0.3.0-evidence-packet-model.md](docs/design/v0.3.0-evidence-packet-model.md)
for the `0.3.0` domain model, and
[docs/design/v0.2.0-to-v0.3.0-mapping.md](docs/design/v0.2.0-to-v0.3.0-mapping.md)
for the field-by-field compatibility mapping.

## Evidence Lifecycle

1. A source is resolved to a stable logical identity.
2. A `running` collection run is committed before artifact parsing.
3. Each artifact is captured as `captured`, `missing`, or `invalid`.
4. Required artifacts must be valid before packet construction continues.
5. The packet is validated and persisted or classified as replay/conflict.
6. The collection run is finalized as `success`, `partial`, `failed`, or
   `conflict`.

See [docs/evidence-model.md](docs/evidence-model.md) and
[docs/replay-and-conflict.md](docs/replay-and-conflict.md).

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

createdb operational_intelligence
psql operational_intelligence -f sql/001_evidence_packets.sql
psql operational_intelligence -f sql/002_evidence_ingestion_foundation.sql
psql operational_intelligence -f sql/003_rename_legacy_packet_objects.sql

export EVIDENCE_PACKETS_DSN='postgresql://localhost:5432/operational_intelligence'
```

Use Python `3.11` or newer. For local tooling, prefer `python -m pytest` and
`python -m ruff` so the active virtualenv interpreter is used consistently.

## CLI Usage

Preferred wrapper flow:

```bash
ep-dbt --project-dir /path/to/dbt_project build --select tag:daily
```

Post-run collection flow:

```bash
dbt build --project-dir /path/to/dbt_project
evidence-packets collect --project-dir /path/to/dbt_project
```

Actual supported behavior:

- `ep-dbt` invokes the installed `dbt` executable and preserves dbt's exit code.
- The wrapper still attempts evidence collection after failed dbt executions.
- `evidence-packets collect` can also run without a DSN, preserving file-only
  packet generation behavior.
- `evidence-packets assess-corpus` inspects the live evidence store and emits
  text or JSON assessment output.
- `evidence-packets export-corpus-fixtures` writes a sanitized representative
  fixture corpus for compatibility testing.
- `evidence-packets assemble-packet` assembles a validated version `0.3.0`
  Evidence Packet from an existing collection run or packet identity. It is
  read-only: it never writes to the database. Pass either `--dsn` (uses
  `EVIDENCE_PACKETS_DSN` by default) or `--fixtures-root` (e.g.
  `tests/fixtures/corpus/v0.2.0`) to read from the sanitized fixture corpus
  instead of a live database, and either `--collection-run-id` or
  `--packet-id` to select the record:

  ```bash
  evidence-packets assemble-packet \
    --fixtures-root tests/fixtures/corpus/v0.2.0 \
    --collection-run-id 00000000-0000-0000-0000-000000000001 \
    --validate --output /tmp/packet_v0.3.0.json
  ```

## Database Model And Migrations

- [sql/001_evidence_packets.sql](sql/001_evidence_packets.sql) creates the
  dbt packet and node projection tables.
- [sql/002_evidence_ingestion_foundation.sql](sql/002_evidence_ingestion_foundation.sql)
  adds source, collection-run, and artifact tracking.
- [sql/003_rename_legacy_packet_objects.sql](sql/003_rename_legacy_packet_objects.sql)
  renames legacy generic packet objects in existing databases without rewriting
  evidence rows.
- [sql/optional_002_dbt_invocation_marker.sql](sql/optional_002_dbt_invocation_marker.sql)
  remains optional and is not the collector.

Historical `0.1.0` packet and node rows are preserved. New packets use schema
`0.2.0` with `sorted-json-v2` hashing.

## Redaction And Security

Implemented behavior includes recursive key-based redaction, dbt argument
allowlisting, default redaction of `vars`, SQL-bearing field hashing, bounded
command and error sanitization, and Git remote credential stripping.

See [docs/security-and-redaction.md](docs/security-and-redaction.md).

## Replay And Conflict Semantics

Material packet hashing excludes nonmaterial identifiers such as random packet
IDs and packet creation timestamps. Replays and conflicts are therefore judged
against stable packet content rather than incidental metadata.

See [docs/replay-and-conflict.md](docs/replay-and-conflict.md).

## Repository Structure

```text
.github/workflows/
dbt_integration/
docs/
examples/
sql/
src/evidence_packets/
    adapters/       source-specific adapters (dbt is the only one implemented)
    assembly/       source-neutral packet assembler
    assessment/     read-only corpus assessment
    compatibility/  version 0.2.0 -> 0.3.0 compatibility layer
    domain/         source-neutral Evidence Packet domain model
    schemas/        versioned JSON Schemas
    serialization/  deterministic JSON serialization
tests/
```

## Research Documents

- [docs/research/current-state-and-gap-analysis.md](docs/research/current-state-and-gap-analysis.md)
- [docs/research/current-evidence-inventory.json](docs/research/current-evidence-inventory.json)
- [docs/research/target-evidence-inventory.json](docs/research/target-evidence-inventory.json)
- [docs/research/evidence-gap-matrix.csv](docs/research/evidence-gap-matrix.csv)

## Current Limitations

- No Incident Packet implementation.
- No policy or recommendation engine.
- No automated remediation.
- No PostgreSQL operational telemetry collector.
- No retained dirty diff content or arbitrary full SQL text.
- File-only mode cannot make failed collection attempts durable.
- Key-based redaction does not prove that arbitrary free text is secret-free.

The dated implementation record also documents the migration backfill defect,
its guarded cleanup, and the post-cleanup verification outcome:
[docs/development/2026-07-lossless-dbt-evidence-ingestion.md](docs/development/2026-07-lossless-dbt-evidence-ingestion.md).

## Roadmap

- Add a migration ledger and isolated database test workflow.
- Add bounded dbt source-file evidence capture under a reviewed security policy.
- Add more normalized projections for timing and test outcomes.
- The next planned evidence source is a PostgreSQL-native runtime adapter
  (`evidence_packets.adapters.postgres`, not implemented yet), followed by a
  small deterministic cross-source evaluation over the version `0.3.0`
  model. Airflow, Git-repository, and other adapters remain later work.
- Persist version `0.3.0` packets once a second adapter justifies it; the
  architecture does not block this, but it is out of scope for the current
  read-only assembly increment.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for environment setup, test commands,
migration expectations, and schema-change guidance.

## License

`pyproject.toml` documents Apache-2.0 for the package metadata, and
[LICENSE](LICENSE) contains the repository license text.
