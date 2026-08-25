# RQ1 Local v0.2 final pre-freeze remediation report

> LOCAL RQ1 V0.2 QUALIFICATION — NOT RQ1 STUDY DATA

The one remediated, prospectively hashed six-request run passed. No diagnostic contract, ontology, grader, fault, packet semantic, relationship rule, or scenario-selection rule changed. No request was retried. Pre-remediation outputs are retained under `qualification-results-pre-remediation/`.

| Item | Result |
|---|---|
| P1-A missing-artifact handling | closed: missing values omitted; typed gaps emitted |
| P1-B compact diagnostic serialization | closed: identical sorted compact JSON for both views |
| Missing-artifact tests | passed: individual classes, simultaneous absence, present-empty distinction, preflight stop |
| Traversal truncation test | passed: configured depth 8 exhausted with explicit boundary notice |
| Scenario blindness | passed |
| Same-evidence equivalence | 87/87 facts, 1.0 bidirectionally in all cases |
| Relationship traceability | 3/3 per packet; fully canonical-derived |
| Leakage validation | passed; ontology/scenario/treatment vocabulary included; 0 prohibited findings |
| Conventional mean tokens | 1,298 |
| Packet mean tokens | 2,523 |
| Packet/conventional token ratio | 1.944× |
| Mean runtime/request | 301.5 s |
| Projected 120-request runtime | 10.05 h serial |
| Peak process RSS | 6.24 GiB process tree |
| Peak swap | 3.28 GiB |
| Sustained paging | no; longest run 11 s |
| Qwen3.5-4B qualification | **QUALIFIED** |
| RQ1 study executed | **NO** |
| Paid/external inference | **NO** |

## Exact request results

| Opaque case | Treatment | Outcome | Root cause | Tokens | Wall time |
|---|---|---|---|---:|---:|
| q-a7f3 | conventional | nominal-execution | none-identified | 1,298 | 214.0 s |
| q-a7f3 | packet | nominal-execution | none-identified | 2,526 | 362.6 s |
| q-b91c | conventional | dbt-sql-execution-failure | invalid-sql | 1,299 | 252.9 s |
| q-b91c | packet | dbt-sql-execution-failure | invalid-sql | 2,521 | 395.9 s |
| q-c28d | conventional | dbt-sql-execution-failure | missing-postgresql-relation | 1,297 | 230.1 s |
| q-c28d | packet | dbt-sql-execution-failure | missing-postgresql-relation | 2,522 | 353.6 s |

Compared with the retained pretty-input run, compact serialization eliminated a mean 647 conventional tokens (33.3%) and 1,569 packet tokens (38.3%). No factual content, Evidence Packet organization/provenance/state, or relationship changed. Remaining packet expansion is grouped fact addressing, provenance/organization, explicit capture state, three traceable relationships, and JSON structure.

Missing top-level artifacts now produce a gap such as `{source:"dbt", artifact:"run_results.json", status:"unavailable", reason:"not-produced"}` and no canonical artifact value. Present empty `{}`, `[]`, or `""` values remain present facts and do not receive absence gaps. A preflight-stop-shaped capture with no dbt artifacts completes normally and both views expose identical gaps.

The actual model-visible files are UTF-8 JSON serialized with sorted keys and separators `,`/`:`, plus one terminal newline. Human-review canonical captures and reports may remain indented, but the runner never reads them as diagnostic input.

Configured traversal depth 8 was genuinely exceeded by a synthetic 11-node chain. Capture completed deterministically, excluded an unrelated branch, emitted `manifest-traversal-truncated` with reason, limit, and `at_unique_id`, and preserved 1.0 equivalence in both views. This structural fixture is not qualification or study data.

Leakage scanning now covers outcome/root-cause enums, scenario class IDs, ground-truth metadata, qualification IDs, and explicit treatment labels. Legitimate exact ontology vocabulary in source-native evidence is reported separately rather than removed; the regenerated cases contained no exact legitimate occurrences and no prohibited findings.

All previously closed findings remain closed. The experiment is not frozen and no RQ1 study trial has executed.

RQ1 LOCAL V0.2 REMEDIATION COMPLETE — READY FOR FINAL FREEZE REVIEW
