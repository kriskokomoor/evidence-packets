# 2026-08 Corpus Assessment Implementation Note

The corpus-assessment increment was implemented as a read-only layer beside the
existing collector flow.

Selected approach:

- keep collection and persistence behavior unchanged;
- add an application-layer assessment package with typed snapshot and result
  models;
- load corpus data through the existing `psycopg` style rather than adding an
  ORM or migration dependency;
- keep assessment logic separate from query code so sanitized fixture corpora
  can exercise the same logic without a live database;
- validate machine-readable assessment output against a versioned schema;
- keep fixture export explicit and deterministic rather than automatic;
- avoid retaining raw artifact `content_json` in committed fixtures.
