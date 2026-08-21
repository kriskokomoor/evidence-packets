# RQ1 v0.3 design correction

V0.1 correctly separated acquisition, ground truth, and presentation, but accidentally
made its bookkeeping record packet-like. V0.2 establishes: source-native captures →
private factual inventory → independently derived conventional and packet views.

Review of v0.2 examples found a second P0 defect: independently authored facts omitted
`/task_id`, `/observed_at`, and `/results/0/unique_id`. V0.3 removes facts from the adapter
contract. The collector deterministically decomposes every structured source leaf and the
verifier independently repeats decomposition. RQ1 tests representation, not selection of
“important” evidence.

## Taxonomy

- **Captured observations:** bytes/objects returned by ordinary source interfaces.
- **Experimental bookkeeping:** artifact/fact IDs, lineage pointers, answer keys, and
  private hashes. Never diagnostic input.
- **Derived representation semantics:** normalized facts, single-execution organization,
  and cross-source relationships derived from equal source-native IDs. Packet-only and
  intentionally the treatment.
- **Ground truth:** private controller/grader data, never a presentation input.

Integrity is out of scope: the inventory hash is private and neither view exposes hashes.
Capture notices use identical neutral vocabulary in both views. Instrumentation/capture
degradation is fixture 13 and excluded from the 12-class primary comparison because it
tests apparatus quality as well as operational diagnosis.

JSON/YAML scalars, nulls, and empty collections receive distinct JSON Pointer paths;
array indices and paths prevent equal values from collapsing. Tabular sources must retain
every visible column identity and cell. Text/log sources retain complete text or a
demonstrably lossless form. Binary data must be excluded from both conditions, exposed
equivalently, or use a frozen deterministic representation. Lossy extraction is forbidden.

`source`, `native_name`, `media_type`, and `captured_at` are source/provenance metadata
visible in conventional and available with each packet fact. Artifact/fact IDs and hashes
are private bookkeeping. Completeness measures presence, not relevance. Ranking,
filtering, ablation, and minimality remain deferred future research.
