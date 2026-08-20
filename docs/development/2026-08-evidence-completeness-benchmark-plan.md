# Evidence completeness benchmark implementation note

The existing v0.3.0 source-neutral `EvidencePacketV030`, evidence provenance/integrity,
explicit packet-side `ExpectedEvidence`, adapter protocol, assembler, and deterministic
serialization remain stable. Benchmark expectations are intentionally a separate model:
packet-side expectations describe collector availability, while scenario expectations
describe independent experimental requirements.

The increment adds scenario fixtures, matching/evaluation, synthetic packet generation,
mutation testing, guarded real-path experiments, result schemas, aggregate reporting, and
CLI commands. The Airflow/PostgreSQL adapters translate only bounded artifacts already
captured in the source-neutral substrate. No diagnosis, LLM, mitigation, or agent behavior
is introduced.
