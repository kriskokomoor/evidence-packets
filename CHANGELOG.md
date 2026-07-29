# Changelog

## Unreleased

- Repository reorganized into a public-facing layout with consolidated
  documentation, split test directories, CI for unit tests, and moved research
  materials.
- Standardized the atomic evidence object on `Evidence Packet`, `evidence_packet`,
  `evidence_packets`, and `evidence-packets`.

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
