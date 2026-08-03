# 2026-08 Source-Neutral Packet Assembly Implementation Note

This increment adds a source-neutral version `0.3.0` Evidence Packet domain
model and a read-only assembly path above the existing collection substrate.
It does not change collection, persistence, or the version `0.2.0` packet
format.

## Selected approach

- Keep `evidence_source`, `collection_run`, and `evidence_artifact` as the
  authoritative collection substrate. The new assembly layer is built
  entirely from the existing `StoredSource` / `StoredCollectionRun` /
  `StoredArtifact` / `StoredPacket` models already defined in
  `evidence_packets.assessment.models`, rather than introducing a second,
  parallel substrate representation.
- Introduce `evidence_packets.domain` as dependency-free frozen dataclasses
  (`SubjectEvent`, `SourceIdentifier`, `CorrelationKey`, `EvidenceItem`,
  `EvidenceStorage`, `EvidenceProvenance`, `EvidenceIntegrity`,
  `ExpectedEvidence`, `PacketCompleteness`, `PacketProvenance`,
  `PacketIntegrity`, `EvidencePacketV030`, `DiagnosticEvaluation`,
  `DeterministicFinding`). No field is required to be dbt-specific.
- Introduce `evidence_packets.adapters.base.EvidenceSourceAdapter` as a
  `Protocol`, and `evidence_packets.adapters.dbt` as the first (and only)
  implementation. All dbt vocabulary (`manifest.json`, `invocation_id`,
  `unique_id`, adapter responses, dbt exit codes, ...) is confined to
  `adapters/dbt/mapping.py` and namespaced evidence types (`dbt.*`) /
  namespaced identifiers (`dbt.*`, `git.*`).
- The dbt adapter maps each known `0.2.0` packet section into either a
  namespaced `EvidenceItem` (`dbt.manifest`, `dbt.run_results`,
  `dbt.catalog`, `dbt.sources`, `dbt.invocation`, `dbt.node_executions`,
  `git.working_tree_state`) or an `ExpectedEvidence` record when the
  underlying `evidence_artifact` row was not captured. It always adds one
  additional evidence item, `legacy.evidence_packet.v0.2.0`, embedding the
  complete original packet document unchanged, so no legacy field is ever
  silently dropped even if a future field is added to the dbt packet that
  this adapter does not yet promote individually.
- `evidence_packets.assembly` is source-neutral: `AssemblyContext` is a
  plain bundle of substrate rows (source, collection run, artifacts,
  optional legacy packet), `Assembler.assemble()` selects the single
  supporting adapter, combines subject/evidence/expected-evidence/
  correlation keys, computes completeness, and computes a reproducible
  packet identity and content hash. It raises `AssemblyError` for no/multiple
  supporting adapters rather than guessing.
- `evidence_packets.compatibility.v020` is a thin orchestration layer, not a
  second copy of the mapping logic: `reader.py` turns a `CorpusSnapshot`
  (from either the sanitized fixture corpus or a live database) plus a
  `collection_run_id`/`packet_id` into an `AssemblyContext`; `translator.py`
  runs that context through the dbt adapter and the assembler;
  `semantic_coverage.py` is an explicit matrix classifying every meaningful
  `0.2.0` semantic category (packet identity, invocation identity, target
  identity, node status, replay, conflict, historical non-retention,
  required-artifact failure, invalid JSON, redaction provenance, integrity,
  ...) as `preserved_directly`, `preserved_in_source_specific_evidence`,
  `preserved_in_legacy_payload`, `explicit_missing_evidence`, or
  `intentionally_unsupported`, with a test helper that fails when a category
  is left unclassified.
- Packet identity is a deterministic `uuid5` derived from the legacy packet
  id (or collection run id when no packet exists yet), so re-assembling the
  same collection run is idempotent and does not fabricate a new identity on
  every read-only CLI invocation.
- Packet integrity hashing excludes `packet_id`, `created_at`, and the
  `integrity` block itself from the canonical document before hashing —
  the same pattern `util.packet_hash` already uses for `0.2.0` — so the hash
  reflects material evidence content rather than assembly-time metadata.
- `OPTIONAL_ARTIFACT_UNAVAILABLE` with no per-artifact error code cannot
  prove whether dbt never produced the file (e.g. `catalog.json` requires
  `dbt docs generate`) or whether the collector failed to retrieve it, so it
  maps to `unknown` rather than guessing `not_produced`. This is recorded as
  an intentional, conservative choice in the semantic coverage matrix and in
  `docs/design/v0.2.0-to-v0.3.0-mapping.md`.
- `REQUIRED_ARTIFACT_MISSING` maps to `collection_failed`;
  `HISTORICAL_CONTENT_NOT_RETAINED` maps to `not_retained`; `INVALID_JSON`
  (bytes captured, content unparseable) maps to `inaccessible`, distinct from
  both.
- No migration was added. The read-only assembler consumes existing rows
  in-process; nothing new needs to be durable yet, and the architecture does
  not block adding persistence for `EvidencePacketV030` later.
