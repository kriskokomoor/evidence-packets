# Lossless dbt Evidence Ingestion

> Editorial note added on July 28, 2026: this dated record preserves the
> implementation terminology that was current when the increment was delivered.
> The repository later standardized the atomic evidence object on
> "Evidence Packet" and retired "Execution Packet" as a current architectural
> term.

**Repository path:** `/home/kokomk/Projects/execution-packets/execution-packets-mvp`  
**Starting branch/commit:** unavailable; supplied `.git` directory is empty  
**Ending branch/commit:** unavailable; no commit created  
**Working-tree state:** not determinable through Git; files listed in
`next_increment_files_changed.txt` before repository reorganization, now stored
outside the public repository root  
**Migration:** `002_evidence_ingestion_foundation.sql` applied to the configured
database  
**Database used for testing:** `operational_intelligence` on local PostgreSQL
(credentials omitted)  
**Collector version:** `0.1.0`  
**Packet schema version:** `0.2.0` for new packets; historical `0.1.0`
retained  
**Implementation timestamp:** 2026-07-28T10:42:34-04:00

## 1. Executive Summary

The increment adds durable source, collection-attempt, and sanitized artifact
records around the existing dbt packet/node projection. Required and optional
artifact outcomes survive failures; successful raw JSON is retained after
redaction; retries distinguish exact replay from conflict; target and Git
provenance are explicit; historical packet/node JSON remains unchanged.

The full suite passes (18 tests), and acceptance queries confirm durable
success, partial, failure, replay, and conflict outcomes while preserving the
original 12 packets and 150 nodes.

An idempotency check exposed and fixed a missing v1-only filter in the migration
backfill. After explicit approval, a guarded transaction deleted exactly the
five generated v2 descriptor runs and 20 associated descriptors. The
post-cleanup isolation query returned zero.

## 2. Final Scope

Implemented:

- generic evidence-source registry;
- durable collection runs with the required five statuses;
- immutable sanitized JSONB artifact capture;
- versioned recursive redaction and dbt-argument allowlisting;
- explicit lifecycle and independently committed failure outcomes;
- stable replay hashing, exact replay, conflict, and concurrent serialization;
- deterministic target derivation/provenance;
- safe Git repository identity, dirty-diff hash, and reconstruction limitation;
- historical backfill;
- centralized collector version accessor;
- unit and live PostgreSQL integration tests;
- acceptance queries and documentation.

Excluded as requested: PostgreSQL runtime telemetry, Incident Packets, policy,
LLM recommendation, and remediation.

## 3. Architecture Changes

`service.py` now executes:

```text
resolve source
-> commit running collection_run
-> capture and commit four artifact outcomes
-> require valid manifest/run-results
-> build/validate dbt packet 0.2.0
-> serialize packet persistence by logical invocation
-> insert, replay, or conflict
-> finalize success/partial/failed/conflict
```

The existing `execution_packet` and `node_execution` remain dbt-specific
projections. `evidence_source`, `collection_run`, and `evidence_artifact` are
generic extension points.

## 4. Database Migration

`sql/002_evidence_ingestion_foundation.sql` creates:

- `evidence_source` with unique `(source_type, source_key)`;
- `collection_run` with terminal-time, status, packet, replay, error, and hash
  metadata;
- `evidence_artifact` with logical identity, schema/media metadata, sanitized
  JSON, hash, byte size, event/collection time, and capture outcome;
- lookup/status/JSON indexes and comments.

No uniqueness constraint prevents repeated attempts for one external execution.
Historical v1 packets receive deterministic successful runs; historical
artifacts are marked missing with explicit non-retention errors.

The corrected migration is idempotent for historical v1 data. See the cleanup
limitation in sections 9 and 14.

## 5. Collection Lifecycle

`service.py` commits the run before artifact reads. Each artifact is committed
independently. A required missing/invalid artifact finalizes `failed`. Optional
missing/invalid evidence finalizes `partial` after packet persistence. Database
or validation exceptions finalize `failed` when the database remains reachable.

Error messages pass through bounded redaction and use a structured error code.
No process environment dump or DSN is stored.

## 6. Artifact Retention and Redaction

`artifacts.py` stores sanitized canonical JSONB for all four dbt artifacts when
valid and explicit missing/invalid rows otherwise. Hash and byte size describe
the sanitized retained form, not unredacted local bytes. Local paths are not
durable artifact identities.

`redaction.py` implements `dbt-safe-args-v1`:

- exact normalized sensitive-key matching avoids substring false positives;
- recursion covers objects and arrays;
- `vars` is always redacted;
- only allowlisted dbt argument values survive;
- unknown args preserve their field name with `[REDACTED]`;
- SQL-bearing manifest fields become hash-only redaction markers;
- commands and errors receive bounded sanitization.

## 7. Replay and Conflict Semantics

Packet schema 0.2.0 uses `sorted-json-v2`, excluding random packet ID and packet
creation time from the material content hash. `storage.py` uses a PostgreSQL
transaction advisory lock on `(project_name, invocation_id)`:

- absent identity: atomically insert packet and nodes;
- matching hash: retain a new collection run linked to the original packet and
  replay run;
- differing hash: retain a conflict run with both hashes and original packet;
- original packets/nodes are never overwritten.

Concurrent exact-replay behavior is covered by the integration test.

## 8. Target and Git Provenance

Target precedence is implemented in `builder.py`:

- name: args target, then artifact metadata;
- database/schema: metadata, then unanimous executed-model relation values;
- disagreement/no value: null plus observed values and unresolved reason.

Compatibility fields remain under `environment`; a new
`target_identity_provenance` object records source and confidence.

`git_context.py` supports `EVIDENCE_REPOSITORY_ID`, otherwise a safe Git remote,
and strips URL userinfo. It captures commit, branch, dirty flag, and dirty-diff
hash. Dirty state sets `source_reconstructable=false` with an explicit
limitation; diff content is intentionally not retained.

## 9. Backward Compatibility and Backfill

Original v1 JSON and normalized nodes were not updated. Acceptance results:

- original packets: 12;
- original nodes: 150;
- original packets without historical run: 0.

Historical raw bytes were not fabricated. Descriptor rows state that content
was not retained.

Material plan departure: the initial migration idempotency check applied the
backfill to five controlled v2 packets because the query lacked a v1 filter.
The source now filters on `packet_schema_version='0.1.0'`. Explicitly authorized
cleanup removed only the five runs and 20 dependent artifacts, with count guards
that would have aborted on any mismatch.

## 10. Tests Added

The tests cover:

- recursive redaction, safe-key false positives, args, vars, and commands;
- captured/missing/invalid artifacts;
- success/pass/warn/error/skipped/unknown status aggregation;
- schema v2 validation and stable replay hashes;
- direct and consensus target identity;
- ambiguous database/schema;
- collector/package version consistency;
- no Git repository, clean tree, dirty tree, missing remote, configured remote
  with embedded credentials;
- missing required files in file-only mode;
- database insert, replay, concurrent replay, conflict, failure, partial,
  artifact retention, uniqueness, and secret absence.

Sanitized fixture payloads are generated by a shared fixture helper to keep
each status and identity variant explicit without duplicating large dbt JSON
files.

## 11. Test Results

Baseline with the source layout configured: `3 passed`.

Final:

```text
18 passed in 3.33s
```

Python 3.12 was used because `pyproject.toml` requires Python 3.11+. The project
and declared dependencies were installed editable into that existing
environment.

## 12. Acceptance Results

**Run at:** 2026-07-28T10:42:34-04:00  
**Database:** `operational_intelligence` (credentials omitted)  
**Query source:** `sql/next-increment-acceptance-queries.sql`  
**Test command:** Python 3.12 `-m pytest -q` with the test DSN supplied only
through the process environment

### Test result

```text
18 passed in 3.33s
```

The suite includes 17 unit/non-database tests and one integration test. The
integration test creates controlled, uniquely named executions covering insert,
exact replay, concurrent exact replay, conflict, required-artifact failure,
optional-artifact partial success, raw artifact retention, and database secret
scans.

### Acceptance aggregates

| Check | Result |
|---|---:|
| packets | 17 |
| node executions | 160 |
| sources | 5 |
| collection runs | 30 |
| artifacts | 120 |
| conflict runs | 3 |
| failed runs | 3 |
| partial runs | 2 |
| success runs | 22 |
| terminal runs missing completion time | 0 |
| successful/partial runs missing packet | 0 |
| exact replay attempts | 7 |
| failed runs missing structured error | 0 |
| original `0.1.0` packets still queryable | 12 |
| original nodes still queryable | 150 |
| historical packets lacking a backfilled run | 0 |
| duplicate logical packet invocations | 0 |
| incomplete conflict records | 0 |
| artifacts with known unredacted secret values | 0 |
| v2 packets with known unredacted sensitive args | 0 |
| v2 packets missing target provenance | 0 |
| v2 packets with populated target name | 5 |

Captured artifact results include required `manifest.json` and
`run_results.json`, captured optional artifacts, two invalid `catalog.json`
observations, and explicit missing outcomes. All successful new runs retain
sanitized required raw JSON.

### Historical compatibility

The original 12 packets and 150 node rows remain present and queryable.
Migration `002` initially backfilled 12 historical collection runs and 48
descriptor-only artifact rows without changing historical packet JSON.

### Authorized cleanup result

During the migration idempotency check, an initial backfill query without a
`packet_schema_version='0.1.0'` filter created five descriptor collection runs
and 20 missing descriptor artifacts for controlled v2 test packets. The
migration source was corrected. After explicit user approval, a guarded
transaction verified the exact expected counts and deleted only those records:

| Deleted implementation-created record | Count |
|---|---:|
| v2 descriptor collection runs | 5 |
| associated descriptor artifacts | 20 |

They were identified by all of:

- packet schema `0.2.0`;
- `collection_run.collection_run_id = execution_packet.packet_id`;
- `redaction_policy_version = 'historical-unredacted-v0'`;
- `collection_run.created_at = execution_packet.collected_at`.

The post-cleanup isolation query returned zero remaining mistaken runs. No
original packet, original node, or genuine collection-attempt record was
deleted.

### Verification status

| Required verification | Status |
|---|---|
| run exists when required artifact is missing | PASS |
| partial evidence survives collection failure | PASS |
| sanitized required artifacts retained on success | PASS |
| replay adds a run but not a packet | PASS |
| conflicting replay visible and original preserved | PASS |
| target name populated from dbt args | PASS |
| database/schema disagreement modeled as unresolved | PASS (unit fixture) |
| dirty Git does not imply reconstruction | PASS |
| fixture secret absent from retained JSON/packets | PASS |
| original 12 packets and 150 nodes remain queryable | PASS |
| all tests pass | PASS |
| live database contains no implementation-error descriptors | PASS |

## 13. Files Changed

The authoritative list was captured in `next_increment_files_changed.txt`,
which is intentionally stored outside the public repository root. The changes
are additive except for focused refactors of builder, service, storage, Git
context, wrapper/CLI plumbing, schema version, and reconciled README content.

## 14. Known Limitations

- Raw sanitized SQL text is not retained; SQL fields are hash-only to avoid
  persisting literals that may contain secrets.
- Dirty diff content and untracked file content are not retained, so dirty runs
  are explicitly non-reconstructable.
- Key/allowlist redaction cannot prove arbitrary free-text values contain no
  secret; adding approved content scanning is a future defense-in-depth step.
- A total database outage after run creation can prevent finalization, leaving
  `running` for reconciliation.
- File-only operation (no DSN) preserves old behavior and cannot make failed
  attempts durable.
- New schema validation targets 0.2.0; historical 0.1.0 rows remain valid by
  preservation rather than revalidation through the new schema file.
- No migration ledger/tool was introduced.
- Controlled integration records intentionally remain in the evidence database.

## 15. Recommended Following Increment

Add a migration ledger and a dedicated isolated test database workflow. Then
add bounded dbt source-file artifact capture with a reviewed SQL/content
security policy, plus normalized test and phase-timing projections. PostgreSQL
identity/catalog evidence can then use the generic source/run/artifact
lifecycle without altering the dbt packet.

## 16. Open Questions

1. Should missing optional artifacts always mean `partial`, or can configured
   non-requested artifacts coexist with `success`?
2. Should raw sanitized SQL be encrypted or restricted rather than hash-only?
3. What stable repository identity is mandatory in production?
4. Should historical source fingerprints be upgraded from the migration's
   built-in MD5 descriptor to the runtime SHA-256 form?
5. Should `running` runs receive a reconciliation timeout or status transition?
6. Should schema files support validating both v1 and v2, or remain one file per
   version?
