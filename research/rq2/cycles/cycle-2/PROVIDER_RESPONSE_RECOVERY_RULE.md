# RQ2 provider-response recovery rule

Status: **REPLACEMENT STAGE-A CANDIDATE — NOT FROZEN**

This rule applies only to execution apparatus. It changes no scientific outcome,
threshold, event, treatment, prompt, schema, renderer, resolver, or grader semantic.

## Persist-before-process rule

Before a provider call, persist request intent. Immediately after a successful provider
response, durably persist the complete response body/text, exposed provider/HTTP response
identifiers, requested and returned model identities, response headers needed for audit,
usage metadata, latency, and a response-content hash. Preserve this response immutably.

The intent and every append-only state record carry event ID, attempt number, provider,
model, request-payload hash, UTC timestamp, and attempt UUID. Persist `PREPARED`, then
persist `SUBMISSION_ATTEMPTED` immediately before entering provider invocation. Subsequent
states are `DEFINITIVELY_REJECTED_PRE_INFERENCE`, `RESPONSE_RECEIVED`,
`RESPONSE_PERSISTED`, `OUTCOME_AMBIGUOUS`, `LOCAL_PROCESSING`, and `COMPLETE` as applicable.

## Mechanical provider-outcome classification

- `DEFINITELY_NOT_EXECUTED`: retry may be considered within the frozen attempt bound, but
  only for a local failure before the submission marker or affirmative provider evidence
  that the request was rejected before inference.
- `DEFINITELY_EXECUTED_OR_RESPONSE_RECEIVED`: consume the event and never retry.
- `AMBIGUOUS_EXECUTION_STATUS`: consume the event and never retry.

Generic timeout, connection loss, broken transport, unknown HTTP outcome, or process death
after `SUBMISSION_ATTEMPTED` is always ambiguous. An HTTP status is not independently proof
that inference did not occur. The provider adapter may emit `DEFINITELY_NOT_EXECUTED` only
when returned evidence affirmatively establishes a pre-inference rejection. On restart, an
in-flight submission marker without a response or affirmative rejection is durably
reconciled to `OUTCOME_AMBIGUOUS`; it must not cause a second provider invocation. The
canary and qualification use this same classification.

For each of the 25 T0 qualification events, a definitely-not-executed failure may use only
the already frozen transient retry allowance. An ambiguous execution consumes that event,
invalidates the qualification, and closes the Stage-A cycle; no replacement or substitution
is permitted. A persisted complete response permits local recovery only. These apparatus
rules do not change the 25-event gate, correctness or class thresholds, metrics, model, or
any scientific semantic. The same consumption rule applies to later one-shot primary
requests whose frozen contract prohibits duplicate inference.

Normalize the diagnostic output to the JSON data model and persist the normalized value,
its canonical hash, and processing state before schema validation, resolver execution, or
grader execution. Schema validation remains unchanged and is not loosened.

## Recoverable local processing failure

If the complete provider response was durably persisted and later deterministic schema,
resolver, grader, or completion processing fails:

1. do not issue another provider request;
2. preserve the original provider response and failed processing-attempt record;
3. permit replay only from that persisted response;
4. verify its content hash before replay;
5. record each replay as local recovery with `additional_provider_inference=false`;
6. require canonical-equivalent normalized diagnostic content on every replay.

Recovery may correct execution-apparatus behavior only. It may not edit the provider
response, diagnostic content, schema, resolver/grader semantics, or scientific contract.

## Unpersisted provider success

If the provider succeeds but the complete response is not durably persisted, the event is
consumed and unrecoverable. Do not request it again. Mark qualification incomplete/invalid
and permanently close that Stage-A cycle. Continuing other events cannot cure the missing
required observation or create a valid competence result.

Atomic rename protects ordinary process-crash recovery. Directory/file `fsync` hardening
for sudden power loss remains an explicitly deferred P2 apparatus improvement and is not
claimed by this candidate. Non-finite JSON-number rejection remains a P3 hardening item.
