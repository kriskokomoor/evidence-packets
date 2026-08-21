# Presentation-neutral reference resolution v1

The diagnostic schema uses the same `EvidenceReference` object in both conditions. A reference contains a human description and may contain source, native artifact name, JSON pointer, and quoted value. It never contains private fact IDs.

After diagnosis, the private `ReferenceResolver` matches those public coordinates against the canonical factual inventory. Exactly one matching fact is `RESOLVED`; none is `UNSUPPORTED`; multiple are `AMBIGUOUS`. Only `RESOLVED` references count as support. The packet condition may cite an explicit pointer; the conventional condition may cite source/native name/value. Tests require both forms to resolve to the same private fact, and deliberately duplicated values to remain ambiguous.

Resolution occurs after context teardown and behind the grading capability boundary. The subject never receives the canonical inventory, truth registry, treatment identity, or private identifiers.
