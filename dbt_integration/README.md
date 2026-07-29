# dbt project integration

## Recommended integration

Do not add a package macro for the first implementation. Replace:

```bash
dbt build --select tag:daily
```

with:

```bash
ep-dbt build --select tag:daily
```

The wrapper invokes the installed `dbt` executable, preserves its return code,
and then parses the artifacts produced in the target directory.

## Optional on-run-end marker

The included macro can write a lightweight invocation marker into the same
warehouse used by dbt. It is not the Evidence Packet collector and is not
required for operation.

To enable it, copy the macro and add this to `dbt_project.yml`:

```yaml
on-run-end:
  - "{{ evidence_packet_invocation_marker(results) }}"
```

This is useful only when you want a warehouse-side indication that a dbt
invocation reached `on-run-end`. Failed processes that terminate before hooks
complete still depend on artifact collection.
