# Contributing

## Supported Python

`pyproject.toml` requires Python `>=3.11`.

## Environment Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

The package requires Python `3.11` or newer. If multiple Python installations
are present, prefer interpreter-qualified commands such as `python -m pytest`
and `python -m ruff` to avoid picking up global tools from a different
environment.

For database-backed integration testing, create a PostgreSQL database and apply:

```bash
psql operational_intelligence -f sql/001_evidence_packets.sql
psql operational_intelligence -f sql/002_evidence_ingestion_foundation.sql
psql operational_intelligence -f sql/003_rename_legacy_packet_objects.sql
```

Set one of:

- `EVIDENCE_PACKETS_DSN` for normal collector use
- `EVIDENCE_PACKETS_TEST_DSN` for integration tests

## Running Tests

Run unit tests:

```bash
python -m pytest tests/unit -q
```

Run integration tests:

```bash
python -m pytest tests/integration -q -m integration
```

Run the full suite when the test database is safely available:

```bash
python -m pytest -q
```

## Migration Expectations

- Keep migrations additive unless a behavioral change requires otherwise.
- Preserve existing packet and node semantics unless a change is explicitly
  intended and documented.
- Document any backfill, replay, or cleanup implications in the dated
  development record under `docs/development/`.

## Evidence Schema Changes

- Treat packet schema changes as compatibility-sensitive.
- Do not rename packet types, table names, or stable evidence identities
  casually.
- Update schema validation, relational projections, and documentation together.

## Security And Redaction

- Never add fixtures, issue reports, or examples containing real secrets,
  proprietary dbt artifacts, patient data, or production credentials.
- Preserve the current redaction guarantees when changing retained artifact or
  command surfaces.
- Review any new retained field for secret exposure, especially dbt args,
  free-text errors, SQL-bearing content, and repository identity.
