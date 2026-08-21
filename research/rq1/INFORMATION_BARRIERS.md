# RQ1 v0.2 information barriers

```text
privileged controller -> neutral fault driver -> system under test
system -> scenario-blind source capture -> private factual inventory
inventory -> conventional builder / packet builder -> separate one-shot contexts
sealed outputs + private truth -> frozen adjudication and grading
```

The fault driver receives only implementation ID and opaque run ID. Collection receives
only operational IDs/windows. Builders receive the already-collected inventory and have
no source I/O. Diagnostic runners have no controller/ground-truth dependency; each runner
permits exactly one request, and paired context IDs must differ. Presentation identity is
kept in harness metadata and absent from `DiagnosticInput`.

The leakage scanner checks inventory, both views, diagnostic inputs, and exposed manifests
for exact private labels/IDs. It intentionally permits natural system error text. Remaining
channels—third-party telemetry, human handling, provider retention, prompt injection in
logs, and undiscovered aliases—require independent inspection and operational controls.
