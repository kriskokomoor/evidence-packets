# Replay And Conflict

The collector distinguishes exact replay from conflicting replay by comparing
material packet content, not incidental metadata.

## Material Packet Hashing

Packet hashing uses `sorted-json-v2`. The current implementation excludes
nonmaterial values by hashing the complete packet with the packet content hash
field blanked and by making packet construction stable across retries.

In practice this means random packet IDs and packet creation timestamps do not
turn an exact replay into a false conflict.

## First Observation

When no row exists for `(project_name, invocation_id)`, the packet and all node
projections are inserted atomically. That packet becomes the first retained
observation for the logical dbt invocation.

## Exact Replay

If the logical invocation already exists and the material packet hash matches,
the collector records another collection run and links it to the original
packet. It does not duplicate packet or node rows.

## Concurrent Replay Serialization

Persistence uses a PostgreSQL transaction advisory lock on the logical
invocation identity. That serialization prevents concurrent retries from racing
into duplicate packet inserts.

## Conflicting Replay

If the logical invocation already exists and the incoming material hash differs
from the stored packet hash, the collector finalizes the run as `conflict` and
retains both the existing and incoming hashes in the collection run metadata.

The original packet remains authoritative for first observation; the later
attempt is visible as a conflicting replay.

## Why Original Packets Are Not Overwritten

Overwriting the original packet would destroy evidence about what was first
observed and would erase the fact that a later attempt disagreed with it. The
current design preserves both:

- the original packet content;
- the existence of the later conflicting observation.

That immutability is necessary if packets are meant to serve as auditable
evidence rather than mutable execution summaries.

Legacy stored payload bytes remain accessible as historical evidence. This
terminology refactor does not rewrite previously stored packet JSON merely to
rename the object concept.
