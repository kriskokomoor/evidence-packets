# Changelog

## Unreleased

- Repository reorganized into a public-facing layout with consolidated
  documentation, split test directories, CI for unit tests, and moved research
  materials.
- Standardized the atomic evidence object on `Evidence Packet`, `evidence_packet`,
  `evidence_packets`, and `evidence-packets`.
- Added a read-only corpus assessment module, versioned assessment schema,
  CLI assessment/report/export commands, and a sanitized compatibility corpus
  baseline for version `0.2.0`.
- Added a source-neutral version `0.3.0` Evidence Packet domain model
  (`evidence_packets.domain`), a source-adapter protocol
  (`evidence_packets.adapters`), the first adapter implementation
  (`evidence_packets.adapters.dbt`), a source-neutral packet assembler
  (`evidence_packets.assembly`), deterministic `0.3.0` serialization and
  integrity hashing, and a version `0.2.0` compatibility layer
  (`evidence_packets.compatibility.v020`) with an explicit, test-enforced
  semantic-coverage matrix.
- Added versioned schemas `evidence-packet-v0.3.0.schema.json`,
  `diagnostic-evaluation-v0.1.0.schema.json`, and
  `deterministic-finding-v0.1.0.schema.json`.
- Added the read-only `evidence-packets assemble-packet` CLI command, which
  assembles a validated version `0.3.0` packet from an existing collection
  run or packet identity (live database or the sanitized fixture corpus)
  without modifying the database.
- This is architectural only: dbt is now implemented as a source adapter
  over the unchanged version `0.2.0` collection substrate and packet
  format; no second live evidence source, persistence for `0.3.0` packets,
  diagnostic rules engine, or assistant-facing functionality is included.
  See `docs/design/v0.3.0-evidence-packet-model.md` and
  `docs/design/v0.2.0-to-v0.3.0-mapping.md`.

## 0.1.0

- Added dbt Evidence Packet collection and validation.
- Added PostgreSQL persistence for immutable Evidence Packets and node
  projections.
- Added `ep-dbt` and `evidence-packets` entry points.
- Added evidence ingestion foundation for source identity, collection runs, and
  retained artifact outcomes.
- Added replay detection, conflict retention, target provenance, and Git
  provenance capture.
- Added recursive redaction, dbt argument allowlisting, and SQL field hashing.
