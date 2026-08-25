# Bounded capture policy v0.1

## Normative boundary

Capture decisions are made before treatment construction from execution identity and source-native references only. Hidden scenario labels, truth files, fault names, diagnostic outcomes, and treatment identity are forbidden inputs. The bounded captured evidence set—not every artifact that happened to exist—is the equivalence universe.

Preferred diagnostic input is 8K–16K tokens and the maximum is 24K. These are reporting limits, not truncation instructions. v0.1 naturally produced 2,020–2,094 tokens conventional and 5,232–5,536 packet. Falling below 8K is accepted because adding padding would not preserve operational information.

## Deterministic algorithm

1. Freeze policy ID, parameters, capture timestamp, execution/run ID, start/end timestamps, and command.
2. Attempt all registered source classes. Emit a neutral collection-gap record for every unavailable required artifact or referenced-object observation.
3. Retain dbt `run_results.json`. Seed manifest traversal with every `results[].unique_id`; include those entries and exactly one `depends_on.nodes` parent hop. Include zero child hops. Retain compiled SQL/path fields already present on selected entries. Never materialize macros or unrelated project nodes merely because they exist.
4. Retain the Airflow DAG-run record and task instances for the exact DAG run. Select log lines matching its run ID within the run interval plus 60 seconds on each side. Keep at most 400 lines and 32,768 bytes using deterministic head/tail ordering; expose byte/line counts and `log_truncated`.
5. Derive PostgreSQL observation targets only from database/schema/identifier fields of captured dbt entries. Observe relation existence and columns for those names; never scan the whole catalog.
6. Retain compact runtime/provenance metadata. Record original byte count and SHA-256 for subsetted artifacts plus captured/excluded counts. Excluded content is policy-audit metadata and is unavailable to both diagnostic views.
7. Hash canonical `evidence + collection_gaps`, then construct both treatments from that object with no further queries.

## Same-evidence equivalence

Every scalar/null bounded datum is assigned a canonical source path. Conventional preserves source grouping. Packet facts each carry exactly one canonical path and value. Validation requires source→packet coverage 1.0, packet→source coverage 1.0, matching capture hashes, zero presentation-time source queries, and capture decisions timestamped before presentations.

Audit metadata describing excluded artifacts is kept outside diagnostic evidence. Neither treatment sees excluded content or receives facts unavailable to the other.

## Guardrails

Repeated local inference must refuse to start without planned requests, mean/max tokens, wall-clock estimate, expected peak RAM/swap behavior, and external paid cost exactly $0. There is no paid/external fallback. Qualification generators and truth sidecars are permanently non-study; study launch is outside this harness.

