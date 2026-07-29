# Evidence Packet MVP: Current State and Gap Analysis

> Editorial note added on July 28, 2026: this dated inspection preserves the
> terminology used by the implementation and repository at the time of
> inspection. The project later standardized the atomic evidence object on
> "Evidence Packet" and retired "Execution Packet" as a current architectural
> term.

**Inspection date:** 2026-07-28  
**Scope:** `/home/kokomk/Projects/execution-packets` and the configured `operational_intelligence` PostgreSQL database  
**Method:** Static repository inspection and read-only PostgreSQL transactions  
**Secret handling:** Credentials and the full connection string are intentionally omitted. The evidence store was reached on local TCP PostgreSQL using a supplied application role.

## 1. Executive Summary

The MVP is a compact, functioning dbt execution collector. It parses `manifest.json` and `run_results.json`, constructs a versioned JSON packet, validates that packet, writes an optional generated `execution_packet.json`, and persists both the complete packet and a relational node projection. The populated database contains 12 packets and 150 node executions from six ADS-B and six MedTracker builds between 2026-07-23 and 2026-07-28. All observed invocations succeeded; all 60 model executions succeeded; all 90 tests passed.

The implementation has good fundamentals:

- one packet is tied to one dbt invocation;
- packet/node inserts are transactional;
- retries use a stable `(project_name, invocation_id)` uniqueness key;
- every packet and required input artifact has a SHA-256 descriptor;
- packet creation, execution event, and database persistence timestamps are distinguishable;
- every node is independently addressable by `(packet_id, unique_id)`;
- compile and execute phase timestamps, adapter responses, test configuration, dependencies, and code hashes are retained in JSON;
- all live packets are structurally complete and their summary/node counts reconcile.

The present system is nevertheless an **Execution Packet collector specialized to dbt**, not yet a generic Evidence Packet system. Its JSON Schema, SQL `CHECK`, builder, table comments, and scope constants all require `dbt_execution`. There is no evidence-source registry, collection-run record, raw artifact store, generic observation model, PostgreSQL-native collector, Incident Packet schema, or recommendation implementation.

The most consequential current gaps are:

1. A collector failure or missing artifact produces no durable evidence record.
2. Raw `manifest.json` and `run_results.json` content is not retained; hashes and local paths cannot reconstruct it.
3. target name/database/schema are null in every packet, despite target names appearing in commands and arguments.
4. every run used a dirty Git tree, the repository locator is absent, and no dirty diff/source snapshot is retained.
5. command arguments and dbt variables are persisted without an explicit redaction policy.
6. an invocation conflict is silently treated as a replay even if the later packet content differs.
7. failure, warning, skipped-node, partial-collection, and retry behavior is not represented by tests or live evidence.

The recommended next increment is not a broad PostgreSQL telemetry collector or an incident engine. It is a **lossless, retry-safe evidence-ingestion foundation**: add source/collection-run/artifact records, retain sanitized raw dbt artifacts, persist partial and failed collection attempts, compare hashes on replay, repair target/Git provenance, and introduce argument redaction. This is the smallest coherent increment that materially improves deterministic reconstruction and also creates the extension point needed by future PostgreSQL and non-dbt sources.

Companion machine-readable artifacts:

- `current_evidence_inventory.json`
- `target_evidence_inventory.json`
- `evidence_gap_matrix.csv`

## 2. Repository Components Examined

| Path | Role | Finding |
|---|---|---|
| `README.md` | Architectural vision and roadmap | Describes Execution Packet → Incident Packet → policy → optional LLM advisory → action. Claims platform independence and future schemas/components, many of which are not present. |
| `docs/architectural_overview.md` | Architecture reference | Contains only an external Google Slides URL; no local design content was available for this inspection. |
| `execution-packets-mvp/README.md` | MVP behavior and boundary | Authoritative prose for the implemented dbt-first collector. Explicitly defers before/after counts, schema differences, freshness, and warehouse cost. |
| `execution-packets-mvp/README2.md` | Duplicate MVP documentation | Byte-for-visible-content duplicate of `README.md`; no competing semantics were found. |
| `execution-packets-mvp/pyproject.toml` | Package metadata and entry points | Package/collector version `0.1.0`; exposes `execution-packet` and `ep-dbt`. |
| `execution-packets-mvp/.env.example` | Connection configuration example | Contains a placeholder credential-bearing DSN shape. No live secret is reproduced here. |
| `execution-packets-mvp/src/execution_packets/wrapper.py` | dbt wrapper | Runs dbt, then collects artifacts even after a failed dbt exit; preserves the dbt exit code. Collection exceptions print to stderr but are not persisted. |
| `execution-packets-mvp/src/execution_packets/cli.py` | Post-run collector CLI | Supports manual collection from an existing target directory. |
| `execution-packets-mvp/src/execution_packets/service.py` | Collection orchestration | Builds, validates, optionally writes JSON, then persists. It has no durable collection-attempt lifecycle. |
| `execution-packets-mvp/src/execution_packets/builder.py` | Evidence extraction and packet construction | Parses required dbt artifacts, joins results to manifest nodes, derives summaries/timing, hashes artifacts/code, and captures runtime/Git context. |
| `execution-packets-mvp/src/execution_packets/storage.py` | PostgreSQL persistence | Transactionally inserts packet then nodes; handles invocation conflict with `DO NOTHING`, but does not verify content equality. |
| `execution-packets-mvp/src/execution_packets/git_context.py` | Git provenance | Captures remote, commit, branch, and dirty flag via Git CLI. |
| `execution-packets-mvp/src/execution_packets/util.py` | JSON and hashing | Implements `sha256:` hashes and `sorted-json-v1` canonicalization. |
| `execution-packets-mvp/src/execution_packets/validation.py` | Packet validation | Uses JSON Schema Draft 2020-12 with format checking. |
| `execution-packets-mvp/src/execution_packets/schemas/execution-packet.schema.json` | Implemented packet contract | Strict top-level dbt packet schema `0.1.0`; nested environment/node/provenance sections are permissive. |
| `execution-packets-mvp/sql/001_execution_packets.sql` | Installed evidence schema | Defines `execution_packet`, `node_execution`, constraints, indexes, and comments. |
| `execution-packets-mvp/sql/optional_002_dbt_invocation_marker.sql` | Optional marker proposal | Defines a warehouse-side invocation marker; it is not installed in the inspected database. |
| `execution-packets-mvp/dbt_integration/macros/execution_packet_invocation_marker.sql` | Optional dbt hook | Writes completion counts to the optional marker. Documentation correctly says it is not the collector. |
| `execution-packets-mvp/dbt_integration/README.md` | Integration guidance | Recommends the wrapper and explains the limited role of the optional marker. |
| `execution-packets-mvp/tests/test_builder.py` | Tests | Only selector normalization has meaningful assertions; packet construction is a placeholder. No fixtures directory or integration tests exist. |

No generated `execution_packet.json`, `manifest.json`, `run_results.json`, `catalog.json`, `sources.json`, fixtures, sample packets, source configuration, category/subcategory mapping, policy configuration, Incident Packet schema, or PostgreSQL evidence collector was found in the checkout.

### Specification authority

There is no distinct proposed PostgreSQL/dbt evidence-source specification to compare with the implementation. The following authority order was therefore used:

1. **Implemented contract:** JSON Schema, builder, and installed SQL migration.
2. **Implemented behavior documentation:** MVP README and dbt integration README.
3. **Future capability statements:** root README roadmap and the MVP “Current boundary.”
4. **Analysis benchmark only:** evidence dimensions named in the inspection request. These are not silently treated as repository requirements.

The target inventory marks interpretations as ambiguous wherever the repository provides no concrete design.

## 3. Database Objects Examined

The database reported PostgreSQL 16.2. User-visible schemas are `public` and `operational_intelligence`; `public` contains no tables/views/materialized views. The evidence schema contains two tables and no views or materialized views. The optional `dbt_invocation_marker` relation is absent.

### `operational_intelligence.execution_packet`

**One row represents:** one complete, validated dbt invocation packet.

| Column | Type | Null? | Meaning |
|---|---|---:|---|
| `packet_id` | `uuid` | no | Collector-generated packet identifier; primary key. |
| `packet_schema_version` | `text` | no | Packet contract version; observed `0.1.0`. |
| `packet_type` | `text` | no | Constrained to `dbt_execution`. |
| `invocation_id` | `text` | no | dbt artifact invocation ID. |
| `project_name` | `text` | no | dbt project identity. |
| `invocation_status` | `text` | no | Collector-derived aggregate status. |
| `started_at` | `timestamptz` | no | Earliest node timing start. |
| `completed_at` | `timestamptz` | no | Latest node timing completion. |
| `elapsed_seconds` | `numeric` | no | dbt elapsed time or timing-derived fallback; nonnegative check. |
| `packet_content_hash` | `text` | no | Unique SHA-256 of canonical packet with hash value initially blank. |
| `packet` | `jsonb` | no | Complete packet. |
| `collected_at` | `timestamptz` | no | PostgreSQL insertion time, default `now()`. |

Constraints:

- primary key: `packet_id`;
- unique natural execution key: `(project_name, invocation_id)`;
- unique content hash: `packet_content_hash`;
- `packet_type = 'dbt_execution'`;
- `elapsed_seconds >= 0`.

Indexes:

- descending `started_at`;
- `(project_name, invocation_status, started_at DESC)`;
- GIN `jsonb_path_ops` on `packet`;
- indexes backing the primary and unique constraints.

Population and mutability:

- populated by `persist_packet()` after construction and validation;
- intended to be immutable; no update code exists;
- duplicate invocation insert uses `ON CONFLICT DO NOTHING`;
- natural identifier is `(project_name, invocation_id)`, while `packet_id` is the surrogate identifier;
- provenance is embedded in `packet.provenance`, `packet.artifacts`, `packet.code_context`, and `packet.environment`;
- event, packet-creation, and persistence times are distinct;
- direct parent for all normalized node records.

Snapshot:

- exact rows: 12;
- event range: `2026-07-23 20:23:31.285537+00` through `2026-07-28 03:32:22.415662+00`;
- collection range: `2026-07-23 20:25:42.460015+00` through `2026-07-28 03:32:22.841636+00`;
- collection after execution completion: 0.421–0.537 seconds;
- persistence after packet creation: 0.029–0.092 seconds;
- project/status/type/version: 12 × `platform_dbt` / `success` / `dbt_execution` / `0.1.0`;
- required relational columns: no nulls or empty identifiers/hashes.

### `operational_intelligence.node_execution`

**One row represents:** one dbt result node executed within one packet.

| Column | Type | Null? | Meaning |
|---|---|---:|---|
| `packet_id` | `uuid` | no | Parent packet; `ON DELETE RESTRICT`. |
| `unique_id` | `text` | no | dbt node/test unique ID. |
| `resource_type` | `text` | no | Observed `model` or `test`. |
| `node_name` | `text` | no | Manifest node name. |
| `package_name` | `text` | yes | dbt package; populated in all live rows. |
| `relation_name` | `text` | yes | Manifest relation name; null for all 90 test rows. |
| `status` | `text` | no | Observed `success` for models and `pass` for tests. |
| `execution_seconds` | `numeric` | no | dbt result execution time; nonnegative check. |
| `adapter_response` | `jsonb` | no | Raw adapter response; live keys `_message`, `code`, `rows_affected`. |
| `node_payload` | `jsonb` | no | Complete derived node evidence. |

Constraints and indexes:

- primary key: `(packet_id, unique_id)`;
- foreign key to `execution_packet(packet_id)`, delete restricted;
- nonnegative execution time;
- index on `unique_id`;
- partial failure index on `(status, unique_id)` excluding success/pass;
- GIN `jsonb_path_ops` on `node_payload`.

Population and mutability:

- inserted in the same transaction as the parent packet;
- one result is joined to one manifest node by `unique_id`;
- intended as an immutable projection;
- natural identifier is `(packet_id, unique_id)`;
- all evidence ties directly to a packet;
- collection time is available through the parent, not duplicated;
- raw dbt result/manifest objects are not retained—`node_payload` is a collector-defined subset.

Snapshot:

- exact rows: 150; 25 distinct unique IDs;
- 60 model/success rows and 90 test/pass rows;
- `package_name`: 0/150 null;
- `relation_name`: 90/150 null, corresponding to tests;
- `adapter_response`: non-empty in 150/150;
- `node_payload`: present in 150/150;
- compile and execute timing bounds: present for 150/150;
- file path and compiled code hash: present for 150/150;
- test severity: present in 90/90, observed as `ERROR`;
- no live error/warning/skipped outcomes.

### Absent relationships

There are no database records for evidence sources, raw artifacts, collection attempts, observations, freshness checks, incidents, policies, recommendations, approvals, or actions. Consequently:

```text
dbt invocation
  └── execution_packet (1)
        └── node_execution (many)
```

is the complete installed relationship model.

## 4. Current Evidence Model

### Collection flow

```text
ep-dbt wrapper or manual collect
  → read manifest.json + run_results.json
  → join each result to manifest node
  → derive invocation timing/status and node payloads
  → hash source files, compiled code, and canonical packet
  → validate packet against JSON Schema 0.1.0
  → optionally overwrite target/execution_packet.json
  → transactionally insert packet and node projections
```

`catalog.json` and `sources.json` are checked only for existence and hash. They are not parsed. In all 12 live packets they were unavailable.

### Complete packet shape

The JSON packet has ten required top-level objects:

```json
{
  "identity": {},
  "scope": {},
  "invocation": {},
  "environment": {},
  "code_context": {},
  "node_executions": [],
  "execution_summary": {},
  "artifacts": {},
  "provenance": {},
  "integrity": {}
}
```

All ten keys appear in all 12 live packets. The JSON Schema is strict at the top level but permissive for `environment`, `code_context`, individual node extensions, `artifacts`, and `provenance`. That helps additive evolution but leaves important nested semantics weakly validated.

### Sanitized live example

```json
{
  "identity": {
    "packet_id": "<uuid>",
    "packet_schema_version": "0.1.0",
    "packet_type": "dbt_execution",
    "packet_created_at": "<UTC timestamp>"
  },
  "scope": {
    "platform": "dbt",
    "scope_type": "invocation",
    "project_name": "platform_dbt",
    "selection_expression": "adsb",
    "resolved_node_ids": ["model.<package>.<node>", "test.<package>.<test>"]
  },
  "invocation": {
    "invocation_id": "<uuid-like dbt ID>",
    "command": "dbt build --target <target> --select <selector>",
    "args": {"target": "<target>", "select": ["<selector>"], "...": "..."},
    "started_at": "<UTC timestamp>",
    "completed_at": "<UTC timestamp>",
    "elapsed_seconds": 119.273,
    "status": "success",
    "dbt_exit_code": 0
  },
  "environment": {
    "dbt_version": "1.11.5",
    "adapter_type": "postgres",
    "target_name": null,
    "target_database": null,
    "target_schema": null
  }
}
```

### Evidence semantics

- The complete packet is a **derived immutable observation**, not raw evidence. It contains selected/normalized fields from two raw artifacts.
- `node_execution` is a **normalized projection** of the packet, not an independent source.
- The invocation interval is partly semantic reconstruction: start/end use node phase bounds.
- `rows_affected` is retained as adapter evidence but is not universally a business row count. Live values include `-1` for `CREATE VIEW`; test `SELECT` responses report `1`, which must not be interpreted as one test failure.
- The code hash proves compiled text equality if the text is later available; it does not permit reconstruction.
- Artifact paths point to collector-local files that were not found in this repository checkout.

## 5. Current Evidence Inventory

The complete normalized inventory is in `current_evidence_inventory.json`. The following is the reviewer-oriented summary.

| Category | Element | Scope | Storage | Status | Live completeness |
|---|---|---|---|---|---|
| packet | identity/type/schema/creation | packet | relational + `packet.identity` | fully collected | 12/12 |
| execution | invocation/project identity | invocation | relational + JSON | fully collected | 12/12 |
| execution | command/args/selection/resolved nodes/exit | invocation | `packet.invocation`, `packet.scope` | fully collected | 12/12 |
| execution | status and summary | invocation | relational + JSON | fully collected | 12/12 |
| execution | event timing | invocation | relational + JSON | fully collected, derived semantics | 12/12 |
| collection | persistence timestamp | packet | `collected_at` | fully collected | 12/12 |
| environment | versions/runtime/host | invocation | `packet.environment` | fully collected | 12/12 |
| environment | target name/database/schema | invocation | `packet.environment` | partially collected | keys 12/12, values 0/12 |
| code | Git context | invocation | `packet.code_context` | partially collected | commit/branch/dirty 12/12; repository 0/12 |
| artifact | manifest/run-results descriptor | invocation | `packet.artifacts` | fully collected descriptor only | 12/12 |
| artifact | catalog/sources descriptor | invocation | `packet.artifacts` | configured, content unavailable | 0/12 available |
| node | identity/type/package | node | relational + `node_payload` | fully collected | 150/150 |
| node | status/message/failures/time | node | relational + JSON | fully collected | 150/150 structural |
| node | compile/execute timing/thread | node phase | `node_payload` | fully collected in JSON | 150/150 |
| node | relation identity | node | `relation_name`, JSON | partially normalized | test projection null 90/90 |
| node | adapter response/rows affected | node | JSONB | fully collected raw | 150/150 |
| test | severity/failures/config/dependencies | test | `node_payload` | fully collected in JSON | 90/90 |
| lineage | dependencies | node edge | JSON array | collected, not normalized | 150/150 key |
| code | file path/compiled code hash | node | `node_payload` | partial | 150/150 hashes; no code |
| integrity | packet/source/code hashes | packet/artifact/node | JSON + relational | collected | complete descriptors |
| PostgreSQL | native operational evidence | database/server | absent | not found | none |
| evaluation | incident/recommendation/action | future | absent | not found | none |

## 6. Proposed Target Evidence Model

No proposed evidence-source configuration or detailed PostgreSQL/dbt target specification exists in the repository. A concrete target cannot therefore be reported as if it were approved. The target inventory separates:

- **explicit implemented target:** the dbt packet/node model;
- **explicit capability roadmap:** freshness, model metadata, Incident Packets, policy, recommendations, and platform independence;
- **recommended enabling model:** generic source, collection run, and raw artifact records;
- **ambiguous optional enrichment:** PostgreSQL catalog/runtime observations, compiled SQL, logs, and warehouse state.

The minimum coherent future model inferred from the architecture is:

```text
execution
  ├── evidence_source (dbt, PostgreSQL, future)
  │     └── collection_run (success | partial | failed)
  │           ├── evidence_artifact (immutable raw input)
  │           └── evidence_observation (normalized source fact)
  └── evidence_packet (versioned assembled evidence)
        └── incident_packet (future deterministic output)
              └── policy/recommendation/action (later)
```

This model distinguishes source collection from final packet assembly. That distinction is required for multiple evidence sources, partial collection, retry history, and a final Evidence Packet that is not intrinsically a dbt invocation.

### Essential versus optional

Essential for execution evidence:

- execution/source identity;
- event, collection, and persistence time;
- collector/version/config provenance;
- immutable raw inputs or durable content-addressed references;
- explicit collection success/partial/failure;
- redaction metadata;
- normalized dbt invocation/node/test outcomes;
- integrity verification and conflict handling.

Optional operational enrichment:

- PostgreSQL locks, sessions, replication, and availability;
- warehouse cost;
- full logs;
- before/after data profiles and schema diffs;
- Incident/LLM/recommendation layers.

The optional items should not delay a lossless ingestion foundation.

## 7. Proposed Target Inventory

The normalized target is in `target_evidence_inventory.json`. Its key target elements are:

| Target element | Repository authority | Certainty |
|---|---|---|
| Immutable dbt invocation packet and node evidence | JSON Schema, builder, SQL, MVP README | high |
| Source freshness | MVP boundary and root Phase 2 roadmap | medium; fields undefined |
| Catalog/schema differences and before/after counts | MVP boundary | medium; fields undefined |
| Generic platform-independent packet | root design principle | medium; schema undefined |
| Multiple source/collection-run/artifact records | necessary architectural inference | recommended, not specified |
| PostgreSQL identity/catalog evidence | no local design | ambiguous |
| PostgreSQL sessions/locks/replication/errors | no local design | ambiguous and optional |
| Compiled SQL/log capture | no local retention/redaction decision | ambiguous |
| Incident Packet and policy layers | root roadmap | architectural only |
| Recommendation/action records | root roadmap | future only |

## 8. Current-to-Target Gap Matrix

The full 31-row, field-oriented matrix is in `evidence_gap_matrix.csv`. Classification totals should be read from that file rather than inferred from this summary.

### P0 gaps

| ID | Classification | Gap | Consequence | Recommended change |
|---|---|---|---|---|
| G04 | QUALITY_RISK | Conflicting retry payload is silently ignored | Corrected or more complete evidence may disappear | Compare incoming/existing hashes; distinguish exact replay from conflict |
| G06 | PROVENANCE_GAP | No argument/variable redaction policy | Secrets or sensitive values can enter immutable JSON | Allowlist safe args and version the redaction policy |
| G09 | PARTIAL | Target identity null in 12/12 | Execution cannot be reliably tied to warehouse environment | Derive from args and manifest relations with recorded source |
| G11 | PROVENANCE_GAP | Dirty Git state, missing repository, no dirty content | Commit cannot reconstruct executed code | Configure repository ID and retain source/manifest evidence or relevant file hashes |
| G12 | PARTIAL | Raw artifacts absent | Hashes/local paths cannot reconstruct source evidence | Add immutable raw artifact storage |
| G23 | MISSING | Logs/structured errors and collector exceptions absent | Failures may be undiagnosable | Persist collection errors and optionally bounded/redacted logs |
| G24 | MISSING | Partial/failed collection leaves no durable record | Important failed executions can vanish | Create collection run before parsing and finalize status/error |

### Important semantic and storage mismatches

- The packet type is simultaneously used as a generic architectural packet and as a dbt-specific payload type.
- `execution_seconds`, phase timing, and adapter response overlap but have different meanings; only the first is typed.
- `rows_affected` is adapter-specific and resource-specific. It is not equivalent to before/after row counts or test failures.
- test evidence exists as generic node JSON but lacks a stable typed projection for severity/failure/tested node.
- dependency arrays carry lineage but are not normalized as edges.
- the optional invocation marker duplicates invocation-level completion concepts and would live in the dbt target warehouse rather than necessarily the evidence database.
- collector version `0.1.0` is duplicated in package metadata, builder constants, and schema constants.

## 9. Data Quality Findings

### Positive findings

- All 12 packets include every required top-level section.
- All relational required identifiers/hashes are nonempty.
- All 12 packet hashes are distinct, and the relational copy matches the embedded JSON value.
- Scope resolved-node counts and execution-summary totals equal packet node-array counts in 12/12.
- `node_execution` count equals the sum of packet node arrays: 150.
- Compile/execute phase timestamps have both bounds in every live node.
- Artifact, node, and packet hash values use explicit `sha256:` prefixes.
- Parent/child insertion is atomic.
- Collection/persistence latency is low and measurable.

### Risks

1. **Success-only sample bias.** No live error, warning, skip, partial artifact, or collection failure is available. The evidence model is least tested where it matters most.
2. **Target nulls.** All 36 target identity values are null. The collector reads artifact metadata locations that did not supply them in dbt 1.11.5.
3. **Dirty-source ambiguity.** All packets report `git_dirty=true`; a commit SHA is not sufficient provenance.
4. **Missing repository locator.** `repository` is JSON null in all packets.
5. **Nonportable paths.** Artifact and source paths reveal/assume local filesystem layout and do not guarantee durable retrieval.
6. **Adapter semantics.** `rows_affected=-1` for views and test-query responses demonstrate that the field needs contextual interpretation.
7. **Permissive nested schema.** Important environment, artifact, provenance, relation, timing, adapter, test, and Git structures accept arbitrary properties/types.
8. **Hash validation boundary.** This inspection established matching relational/JSON stored hash values and uniqueness; it did not establish that every live hash was independently recomputed from retained source bytes, because those bytes are absent.
9. **Status vocabulary drift.** Builder accepts several spellings, node `status` is unconstrained text, and the failure index assumes only `success`/`pass` are nonfailures.
10. **Overwrite risk outside PostgreSQL.** The wrapper writes every generated packet to the same `target/execution_packet.json`; historical local files are overwritten even though database rows remain immutable.
11. **Duplicate documentation.** `README.md` and `README2.md` can drift.
12. **No database migration ledger.** Applied schema version/history cannot be queried.

## 10. Architectural Findings

| Capability | Assessment |
|---|---|
| Deterministic reconstruction | **Partial.** Derived packet is deterministic from its inputs, but raw input artifacts and dirty source state are absent. |
| Associate all evidence with one execution | **Good for dbt nodes.** Packet and nodes link directly; no general execution/source identity exists. |
| Multiple evidence sources per execution | **Unsupported.** Source types are a string array, not source instances or collection runs. |
| Immutable raw evidence | **Unsupported.** Only derived JSON and hashes/paths are retained. |
| Normalized derived evidence | **Partial.** Invocation and core node fields are normalized; phases, tests, relations, lineage, and adapter semantics remain JSON. |
| Schema evolution | **Partial.** Packet version exists; no migrations ledger/compatibility tests; database restricts one packet type. |
| Collector versioning | **Present but fragile.** Hard-coded duplicate version values. |
| Idempotent collection | **Partial.** Exact execution replay is suppressed, but conflicting payloads are not detected. |
| Retries without duplication | **Partial.** Same invocation is not duplicated; no collection-attempt history exists. |
| Artifact hashing | **Present.** Raw bytes are not retained. |
| Secret redaction | **Not found.** |
| Partial collection/failures | **Unsupported.** Exceptions are ephemeral stderr output. |
| Event ordering | **Partial.** Node phase timestamps permit ordering; no collection event sequence or explicit invocation-start source is stored. |
| Future non-dbt sources | **Blocked by schema/table semantics.** |
| Final packet independent of dbt | **Unsupported.** Current packet is definitionally dbt. |

### Accidental dbt specificity

- `packet_type` JSON constant and SQL check equal `dbt_execution`;
- `scope.platform` and `scope.scope_type` constants equal `dbt` and `invocation`;
- `execution_packet` columns are named `invocation_id`, `project_name`, and `invocation_status`;
- normalized children are called `node_execution` and assume dbt `unique_id`;
- collector provenance is a single dbt artifact parse rather than a list of source collection runs;
- artifact slots are hard-coded to dbt filenames;
- command and exit code names include dbt;
- idempotency assumes project + dbt invocation rather than source namespace + external execution ID.

The implementation is internally consistent as a **dbt source packet**, but those choices should not become the generic Evidence Packet envelope.

## 11. Recommended Next Increment

### Name

**Lossless dbt evidence ingestion with durable collection outcomes**

### Exact scope

1. Add generic evidence-source and collection-run identities without replacing existing packet/node tables.
2. Persist a collection-run row before reading artifacts.
3. Store sanitized immutable copies of `manifest.json` and `run_results.json` (JSONB is sufficient for this MVP), including hash, size, artifact schema version, logical name, and capture status.
4. Finalize each collection run as `success`, `partial`, or `failed`, with a structured, redacted error.
5. Associate the resulting existing dbt packet with the collection run.
6. Detect exact replay versus invocation-content conflict.
7. derive target name from `args.target` when metadata is absent and derive database/schema cautiously from manifest relations; record derivation source.
8. Add an explicit dbt-argument redaction allowlist and redaction policy version.
9. Capture a configured repository identity and record that dirty source is not reconstructable; optionally hash relevant project files as a bounded follow-up.
10. Add failure/partial/retry/redaction integration fixtures.

### Why this increment

It closes the largest evidence-integrity gaps without prematurely designing all PostgreSQL telemetry, incident, or recommendation layers. It also provides the generic seam needed for a later `postgresql_catalog` source: that collector can create its own collection run and artifacts/observations without changing the dbt packet schema.

### Explicitly out of scope

- locks, replication, and continuous query telemetry;
- before/after data profiling;
- warehouse cost;
- Incident Packets and policy engine;
- LLM recommendations;
- full log retention before a sensitive-data policy is approved.

## 12. Proposed Database and Code Changes

The following is a patch sketch, not an applied migration.

### Proposed database objects

```sql
CREATE TABLE operational_intelligence.evidence_source (
    source_id uuid PRIMARY KEY,
    source_type text NOT NULL,
    source_key text NOT NULL,
    display_name text,
    configuration_fingerprint text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_type, source_key)
);

CREATE TABLE operational_intelligence.collection_run (
    collection_run_id uuid PRIMARY KEY,
    source_id uuid NOT NULL
        REFERENCES operational_intelligence.evidence_source(source_id),
    external_execution_id text,
    collector_name text NOT NULL,
    collector_version text NOT NULL,
    redaction_policy_version text NOT NULL,
    status text NOT NULL
        CHECK (status IN ('running', 'success', 'partial', 'failed', 'conflict')),
    collection_started_at timestamptz NOT NULL,
    collection_completed_at timestamptz,
    error_code text,
    error_message_redacted text,
    execution_packet_id uuid
        REFERENCES operational_intelligence.execution_packet(packet_id),
    UNIQUE (source_id, external_execution_id, collector_name, collector_version)
);

CREATE TABLE operational_intelligence.evidence_artifact (
    artifact_id uuid PRIMARY KEY,
    collection_run_id uuid NOT NULL
        REFERENCES operational_intelligence.collection_run(collection_run_id),
    logical_name text NOT NULL,
    source_artifact_type text NOT NULL,
    artifact_schema_version text,
    media_type text NOT NULL,
    content_hash text NOT NULL,
    byte_size bigint NOT NULL CHECK (byte_size >= 0),
    content_json jsonb,
    capture_status text NOT NULL
        CHECK (capture_status IN ('captured', 'missing', 'invalid', 'redacted')),
    event_time timestamptz,
    collected_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (collection_run_id, logical_name)
);
```

Migration decisions:

- keep `execution_packet` and `node_execution` unchanged for backward compatibility;
- backfill one `evidence_source` and one successful `collection_run` per existing packet;
- do **not** fabricate raw artifact rows for historical packets; add descriptors with `capture_status='missing'` and existing hashes if useful;
- add a nullable `collection_run_id` to `execution_packet`, then backfill and make it unique/not-null only after migration validation;
- never put credentials or full DSNs in `configuration_fingerprint`; hash a canonical, redacted source identity;
- use ordered migration filenames and create a migration ledger/tool before production evolution.

### Configuration sketch

```yaml
evidence_sources:
  - source_key: platform_dbt
    source_type: dbt
    collector:
      name: execution-packets
      redaction_policy: dbt-safe-args-v1
    artifacts:
      manifest:
        required: true
        retain: jsonb
      run_results:
        required: true
        retain: jsonb
      catalog:
        required: false
        retain: jsonb
      sources:
        required: false
        retain: jsonb
```

No such configuration currently exists. The exact format and configuration location remain an open decision.

### Collector changes

Affected existing files:

- `src/execution_packets/service.py`: create/finalize collection runs around all collection work.
- `src/execution_packets/builder.py`: accept parsed/sanitized artifacts, improve target derivation, record field derivation sources.
- `src/execution_packets/storage.py`: persist runs/artifacts and compare hashes on conflicts.
- `src/execution_packets/wrapper.py`: pass a safe structured command context and report durable collection-run ID.
- `src/execution_packets/cli.py`: expose source key and configuration path.
- `src/execution_packets/git_context.py`: accept configured repository identity; optionally add bounded source hashing.
- `src/execution_packets/schemas/execution-packet.schema.json`: tighten important nested fields without breaking `0.1.0`, or issue `0.2.0`.
- `pyproject.toml`: make installed package version the collector-version authority.

Suggested new files:

- `src/execution_packets/redaction.py`
- `src/execution_packets/artifacts.py`
- `src/execution_packets/collection_runs.py`
- `src/execution_packets/config.py`
- `sql/002_evidence_ingestion_foundation.sql`
- `tests/fixtures/` with sanitized success, failure, warning, missing-artifact, and secret-bearing inputs.

### Conflict behavior pseudocode

```python
existing = find_packet(project_name, invocation_id)
if existing is None:
    insert_packet_and_nodes()
elif existing.packet_content_hash == incoming.packet_content_hash:
    mark_collection_run_success(replay_of=existing.packet_id)
else:
    mark_collection_run_conflict(
        error_code="INVOCATION_CONTENT_CONFLICT",
        existing_packet_id=existing.packet_id,
        incoming_hash=incoming.packet_content_hash,
    )
    raise CollectionConflict(...)
```

## 13. Tests and Acceptance Criteria

### Tests to add

Unit tests:

- complete packet construction from sanitized fixtures;
- missing/invalid artifact behavior;
- target fallback from dbt args;
- database/schema derivation and ambiguity handling;
- warning/error/skip/unknown status aggregation;
- timing bound/fallback semantics;
- adapter response normalization for `-1`, null, and numeric rows;
- test severity/failure extraction;
- recursive secret redaction and false-positive cases;
- canonical hash stability and changed-input sensitivity;
- collector version/schema compatibility;
- Git absent/clean/dirty/no-remote cases.

Database integration tests:

- packet/node atomicity;
- collection run survives artifact/build failure;
- success, partial, failed, and conflict states;
- exact replay does not duplicate packet/nodes;
- conflicting replay is not silently ignored;
- concurrent collectors for one invocation;
- raw artifacts reproduce stored source hashes;
- foreign keys, uniqueness, delete restrictions, and status checks;
- migration/backfill from the current 12-packet shape.

End-to-end tests:

- successful `ep-dbt build`;
- dbt nonzero exit with valid `run_results.json`;
- dbt termination with missing `run_results.json`;
- optional catalog/sources absent versus captured;
- command/vars containing synthetic secrets;
- generated JSON and PostgreSQL packet equivalence.

### Acceptance criteria

1. Every attempted collection has a durable `collection_run`, including failures before packet construction.
2. Required raw artifacts are retained immutably or have an explicit non-success capture status.
3. Recomputing each captured artifact hash yields the stored hash.
4. Exact replay produces no duplicate packet or nodes and is recorded as a replay.
5. Same invocation with different evidence becomes a visible conflict.
6. Target name is populated for the two observed command patterns; database/schema have either values with derivation provenance or explicit ambiguity—not silent nulls.
7. Synthetic passwords/tokens/secrets in args/vars/paths do not appear in artifacts, packets, errors, or logs.
8. A dbt failure and a missing-artifact scenario remain discoverable in PostgreSQL.
9. Existing 12 packets and 150 nodes remain queryable and unchanged.
10. Tests cover success, pass, warning, error, skipped, unknown, partial, retry, conflict, and redaction paths.
11. No credential-bearing DSN is written to source, generated evidence, test snapshots, or reports.
12. The new source/collection/artifact model can represent a future PostgreSQL catalog snapshot without adding dbt-specific columns.

## 14. Open Questions

1. Where is the proposed PostgreSQL/dbt evidence-source configuration? It is not in this checkout. Is the linked slide deck intended to be authoritative?
2. Is “Evidence Packet” a rename of the current dbt invocation object, or should it be a generic assembled envelope containing multiple source collections?
3. Must raw artifacts be stored in PostgreSQL JSONB, object storage, or both?
4. What is the retention, encryption, and access policy for compiled SQL, dbt vars, file paths, logs, and adapter messages?
5. What source identity is stable when a Git remote is absent?
6. Should dirty executions be accepted, rejected, or accepted only with a source snapshot/diff hash?
7. What is the authoritative event start for a dbt invocation: wrapper process start, dbt metadata, or earliest node phase?
8. Should invocation identity uniqueness include target/environment in addition to project and dbt invocation ID?
9. Should a recollection with more optional artifacts create a new packet version, enrich an existing immutable execution through additional source records, or be rejected?
10. Is the optional warehouse marker required for reconciliation? If so, which store is authoritative and how are missing hooks represented?
11. Which PostgreSQL evidence is essential to the MVP: identity/catalog snapshot only, or runtime sessions/locks/errors as well?
12. Are source freshness invocations separate Evidence Packets or evidence sources attached to a build execution?
13. Is `rows_affected` intended as diagnostic adapter metadata or as a normalized data-change measure?
14. What nested compatibility guarantees apply across packet schema versions?
15. Should Incident Packets cite JSON Pointers, normalized observation IDs, artifact hashes, or all three?

## 15. Appendix: Sanitized Schema and Sample Structures

### Installed DDL summary

```sql
execution_packet (
  packet_id uuid primary key,
  packet_schema_version text not null,
  packet_type text not null check (packet_type = 'dbt_execution'),
  invocation_id text not null,
  project_name text not null,
  invocation_status text not null,
  started_at timestamptz not null,
  completed_at timestamptz not null,
  elapsed_seconds numeric not null check (elapsed_seconds >= 0),
  packet_content_hash text not null unique,
  packet jsonb not null,
  collected_at timestamptz not null default now(),
  unique (project_name, invocation_id)
);

node_execution (
  packet_id uuid not null references execution_packet on delete restrict,
  unique_id text not null,
  resource_type text not null,
  node_name text not null,
  package_name text,
  relation_name text,
  status text not null,
  execution_seconds numeric not null check (execution_seconds >= 0),
  adapter_response jsonb not null default '{}',
  node_payload jsonb not null,
  primary key (packet_id, unique_id)
);
```

### Sanitized node structure

```json
{
  "unique_id": "model.<package>.<node>",
  "resource_type": "model",
  "name": "<node>",
  "package_name": "<package>",
  "status": "success",
  "message": "<adapter message or null>",
  "execution_seconds": 18.898,
  "thread_id": "Thread-<n>",
  "timing": [
    {
      "name": "compile",
      "started_at": "<UTC timestamp>",
      "completed_at": "<UTC timestamp>"
    },
    {
      "name": "execute",
      "started_at": "<UTC timestamp>",
      "completed_at": "<UTC timestamp>"
    }
  ],
  "adapter_response": {
    "_message": "<sanitized>",
    "code": "SELECT",
    "rows_affected": 123
  },
  "failures": null,
  "relation": {
    "database": "<database>",
    "schema": "<schema>",
    "identifier": "<relation>",
    "relation_name": "<qualified relation>"
  },
  "config": {},
  "tags": [],
  "depends_on_nodes": ["source.<package>.<source>"],
  "original_file_path": "models/<relative-path>.sql",
  "compiled_code_hash": "sha256:<64 hex characters>"
}
```

### Live workload summary

| Selection | Packets | Nodes per packet | Mean invocation seconds | Range |
|---|---:|---:|---:|---:|
| `adsb` | 6 | 11 | 120.543 | 110.367–131.059 |
| `medtracker` | 6 | 14 | 0.870 | 0.835–0.908 |

The slowest recurring node was the aircraft-registration latest model, averaging 80.674 seconds over six runs (74.175–86.930). This is descriptive evidence only; the current repository contains no threshold, incident rule, or performance policy that would classify it as a problem.

### Database inspection boundaries

- All database queries ran inside `BEGIN READ ONLY` transactions and ended with `ROLLBACK`.
- No database object, row, configuration, source file, or generated evidence was changed.
- Only small aggregates and sanitized structural examples are included.
- The full supplied credential and connection string are not present in this artifact.
