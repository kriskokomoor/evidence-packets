# Benchmark methodology

For each experiment, a scenario records the condition, independent ground truth,
expected observations, diagnostic question, and competing explanations. A packet records
only captured observations. Evaluation is a deterministic comparison between them.

Required completeness is `matched required expectations / required expectations`.
Optional evidence is reported separately. The score never overrides answerability:

- `ANSWERABLE`: every required expectation matches and all required provenance,
  integrity, and correlation constraints pass.
- `PARTIALLY_ANSWERABLE`: a non-critical required constraint is absent or invalid.
- `NOT_ANSWERABLE`: evidence marked critical to distinguishing alternatives is missing
  or fails its provenance, integrity, or correlation constraint.
- `INDETERMINATE`: the scenario declares no required expectations.

Level A uses a fixed timestamp and no randomness. Level B mutations never modify their
template. Level C requires explicit operator configuration, isolated resources, and a
packet emitted by the ordinary collection path. Results record versions, commit,
configuration hash, runtime, environment class, timestamps, and reproducibility limits.

