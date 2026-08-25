# Qualification protocol v0.2

Inputs, prompt, schema, ontology, grader, capture policy, serializer, relationships, model settings, equivalence reports, leakage report, and SHA-256 manifest are persisted before inference. The input hash status freezes them only for this single qualification; it is not an experiment freeze.

Run exactly six stateless requests: Qwen3.5-4B Q4_K_M, four threads, one slot, temperature 0, seed 42, thinking disabled, strict JSON Schema, 384 output tokens, localhost only, no retries except a predeclared transport failure (none automatic), and paid cost $0. Each request contains one fresh user message and no conversation history.

Qualification requires 6/6 schema valid, both exact causal dimensions correct for all three cases in both treatments, all outputs grounded, no OOM/kill/sustained paging for 60 consecutive one-second samples/unbounded growth. Runtime is descriptive because no valid frozen pass threshold exists. Process peak RSS is the maximum one-second sum of `VmRSS` for llama-server and recursive descendants.

Pre-inference leakage validation scans forbidden bookkeeping/case IDs, explicit treatment labels, every execution-outcome/root-cause enum, and every scenario-class identifier. Exact ontology occurrences are retained and classified as legitimate source-native or contract vocabulary for audit rather than deleting evidence.
