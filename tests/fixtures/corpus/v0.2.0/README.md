# Fixture Corpus

This directory stores a sanitized version `0.2.0` compatibility corpus for
assessment and packet-compatibility tests.

The committed fixture bundle is intentionally small and representative rather
than exhaustive. It preserves:

- complete success semantics;
- replay-linked collection semantics;
- invocation-content conflict semantics;
- partial collection with missing optional artifacts;
- partial collection with invalid optional artifacts;
- failed collection with missing required artifacts;
- historical backfill semantics where artifact content was not retained.

Raw artifact `content_json` is not retained in the committed fixtures.
