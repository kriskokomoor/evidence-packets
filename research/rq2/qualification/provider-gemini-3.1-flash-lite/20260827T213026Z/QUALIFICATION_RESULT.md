# RQ2 T0 competence qualification result

Status: **INCOMPLETE — INVALID QUALIFICATION**

This one-time run is excluded from primary analysis. It was treatment-blind, used only the
undegraded durable/T0 presentation for the first frozen event, authorized no event
filtering, and sent zero reconstruction-arm requests.

## Execution

- Provider: `google-gemini-generate-content-v1beta`
- Requested model: `gemini-3.1-flash-lite`
- Provider model metadata version: `3.1-flash-lite-05-2026`
- API surface: `generativelanguage.googleapis.com/v1beta:generateContent`
- Planned requests: 25
- Provider diagnostic requests attempted: 1
- Valid qualification completions: 0
- Retries: 0
- Reconstruction-arm requests: 0

## Failure

The provider returned diagnostic content for qualification ordinal 0. Before a valid
completion record was persisted, local schema validation rejected the in-memory Python
representation because reference collections were tuples rather than JSON arrays. This
was a qualification-harness persistence/validation failure, not a provider-unavailability
response and not a mechanically gradeable competence outcome.

The provider inference was successful and therefore cannot be repeated for this event
under the frozen at-most-one-successful-inference rule. The run stopped immediately. No
second event, alternate model, fallback, reconstruction arm, pilot, or primary request was
attempted.

## Frozen gate

The gate cannot be calculated: 0/25 valid completions means the requirements for 25/25
context acceptance, schema validity, isolation, resolver execution, and grader execution
are unmet. Correctness and correct-class coverage are not available and must not be
reported as observed zeros.

Provider token usage, latency, exact returned response model/version, response identifier,
and cost were not persisted before the local failure. They are unavailable rather than
zero. Provider metadata preflight reported model version `3.1-flash-lite-05-2026`.

## Integrity

Post-run Stage-A integrity is 26/26 PASS. The event manifest, finalizer, scientific-content
commit, and freeze-attestation relationship are unchanged. RC1 integrity also remains
PASS with its authoritative observation-tree hash unchanged.

No Stage-B freeze or primary execution is authorized from this incomplete qualification.
