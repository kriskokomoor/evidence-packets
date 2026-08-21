# Proposed RQ1 v0.3 pre-freeze manifest

```yaml
status: PROPOSED_NOT_FROZEN
protocol: rq1-protocol-v0.3.0
factual_inventory: rq1-factual-inventory-v0.3.0
factual_decomposition: json-pointer-leaves-v0.3.0
collector: rq1-collector-v0.3.0
conventional_builder: rq1-view-v0.3.0
packet_builder: rq1-view-v0.3.0
equivalence_verifier: rq1-lossless-equivalence-v0.3.0
source_to_packet_rule: coverage == 1.0 and reverse coverage == 1.0 and duplicate mappings == 0
leakage_scanner: rq1-leakage-v0.2.0
scenario_corpus: rq1-scenarios-v0.2.0
primary_scenarios: 12
instrumentation_scenarios: 1
repetitions: 5
diagnostic_subject: FREEZEABLE_ADAPTER_CONFIG_PENDING_SECOND_REVIEW
diagnostic_prompt: NEUTRAL_TASK-v0.2.0
isolation: fresh one-shot context per run-treatment pair
grader: rq1-grader-v0.2.0
adjudication: deterministic frozen ontology; blinded ambiguity procedure must be frozen
primary_outcome: paired repetition-level diagnostic correctness
material_threshold: symmetric absolute 0.10 with grounding/abstention guardrails
seed_policy: pre-generated and recorded, never label-derived
invalidation: equivalence, leakage, context reuse, replay, version, or persistence failure
```

The freeze gate correctly rejects this proposal because diagnostic provider/model/config
and the ambiguity procedure remain pending second independent review.
