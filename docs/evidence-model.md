# Evidence Model

This repository distinguishes evidence collection from diagnostic judgment.
Collection records what was observed and how it was retained. It does not, by
itself, decide whether an execution was operationally acceptable.

## Source

A source is the stable logical identity for a collector origin. In the current
implementation this is a dbt source keyed by a configured or derived source
key.

## Collection Attempt

A collection attempt is one `collection_run`. It records the lifecycle of a
single evidence capture attempt, including failures that occur before a packet
can be persisted.

## Artifact

An artifact is one expected dbt JSON input retained as either sanitized content
or an explicit outcome. The model distinguishes:

- `captured`: valid JSON was sanitized and retained;
- `missing`: the expected file was absent;
- `invalid`: the file existed but could not be parsed as the required JSON
  object shape.

## Evidence Packet

An Evidence Packet is the validated atomic evidence record. In the current dbt
collector it contains invocation identity, scope, environment, provenance,
artifact descriptors, execution summary, and node execution payloads.

## Node Projection

A node projection is the relational `node_execution` row derived from one
packet node. It exists so query patterns over node status and identifiers do
not depend on scanning the entire packet JSON.

## Artifact Outcomes

The current implementation explicitly models:

- captured artifacts;
- missing artifacts;
- invalid artifacts.

Required missing or invalid artifacts prevent packet construction and finalize
the collection attempt as failed. Optional missing or invalid artifacts can
still allow a valid packet and a `partial` outcome.

## Collection Statuses

Collection status belongs to the collection run, not to the packet alone:

- `running`: the attempt was created and not yet finalized;
- `success`: all required and optional evidence needed by the current flow was
  captured sufficiently for a complete run;
- `partial`: a valid packet exists, but optional evidence was missing or
  invalid;
- `failed`: required evidence or collector processing failed;
- `conflict`: the logical invocation already existed with materially different
  packet content.

## Evidence Collection Versus Diagnostic Judgment

Packet and collection statuses describe evidence state, not root-cause or
incident severity. For example:

- a collection can be `success` while a dbt node status is `error`;
- a collection can be `failed` because evidence is incomplete, even if the
  underlying dbt process may have succeeded;
- a packet can preserve warning and failure states without automatically
  promoting them into incidents.

That distinction is intentional. Evidence collection answers "what was
observed, retained, or missing?" Diagnostic systems answer "what should this
mean?"
