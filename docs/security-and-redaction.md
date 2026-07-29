# Security And Redaction

This document describes the implemented redaction behavior. It does not claim
that all arbitrary text is proven secret-free.

## Recursive Redaction

Artifact sanitization recursively traverses objects and arrays. Any key whose
normalized form matches the sensitive-key set is replaced with `[REDACTED]`.

Current sensitive-key matching covers names such as:

- `password`
- `token`
- `secret`
- `dsn`
- `connection_string`
- `private_key`

Matching is exact after normalization, which reduces substring false positives
such as `primary_key`.

## dbt Argument Allowlisting

`run_results.json` arguments are treated more strictly than general artifact
content. Only reviewed dbt argument values are retained. Unknown arguments keep
their field names but have their values redacted.

This is implemented by `dbt-safe-args-v1`.

## Treatment Of `vars`

`vars` is always redacted, even when its nested keys look harmless. The current
implementation treats `vars` as sensitive by default because dbt projects
commonly pass secrets or business-sensitive values through that channel.

## SQL-Bearing Field Hashing

Manifest fields such as `compiled_code`, `compiled_sql`, `raw_code`, and
`raw_sql` are not retained as plaintext. They are replaced with deterministic
markers containing a SHA-256 digest of the original content.

This preserves change-detection utility without storing the SQL text itself.

## Command And Error Sanitization

Commands and stored error messages are sanitized before retention:

- known sensitive command options are redacted;
- `--vars` values are redacted;
- DSN-like PostgreSQL URLs are redacted in free text;
- sanitization is bounded to a fixed message length.

The collector does not retain a process-environment dump or a raw DSN.

## Git Remote Credential Stripping

If Git repository identity is recorded from `EVIDENCE_REPOSITORY_ID` or
`remote.origin.url`, URL userinfo is stripped before retention. If redaction
would still leave a credential-bearing value, the repository field is dropped.

## Known Limitations

- Key-based redaction cannot prove that arbitrary free text contains no secret.
- Hash-only SQL retention does not allow SQL reconstruction.
- Dirty working tree content is not retained; only a diff hash is stored.
- Sanitization is implemented for the current artifact and command surfaces,
  not as a general-purpose secret-detection engine.
