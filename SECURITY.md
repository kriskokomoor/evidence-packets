# Security Policy

Report suspected credential leakage, redaction failures, or unsafe retained
artifact content privately to the repository maintainers through a non-public
channel.

Do not open a public issue containing:

- real secrets or credentials;
- proprietary dbt artifacts;
- patient data;
- production SQL;
- DSNs or environment dumps.

When reporting a problem:

- describe where the unsafe value appeared;
- provide sanitized reproduction steps or synthetic fixtures;
- note whether the issue affects command sanitization, artifact retention, Git
  provenance, or packet storage.

Fixtures, patches, screenshots, and issue reports must not contain real
sensitive data.
