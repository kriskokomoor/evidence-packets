# RQ2 cycle-2 finalization interface implementation

This implementation is limited to the corrected finalization interface. It did not
materialize the real primary run, execute the finalizer against real observations,
calculate the primary result, invoke a provider, or modify the immutable requests tree.

`src/evidence_packets/rq2/finalization_compat.py` provides the network-incapable
materializer, closed adapter-config projection, strict tree hashing, complete
source-to-target provenance, and all nine deterministic manipulation checks.

`src/evidence_packets/rq2/finalize_primary.py` authenticates the corrected contract,
Stage-B identity, adapter projection, and compatibility payload before loading grader
records. Its changes remove the synthetic-only `evidence_completeness` input and support
contract-defined operational pricing states. The estimand, pairing, correctness,
threshold, guardrails, exact descriptive test, and verdict branches are unchanged.

The targeted RQ2 suite has one expected incompatibility in the historical primary
preflight test. That frozen preflight is designed to reject changes to inventoried
Stage-B files and any existing primary attempt; both conditions necessarily hold after
the completed run and this implementation. Its diagnostic explicitly recorded zero
external requests.
