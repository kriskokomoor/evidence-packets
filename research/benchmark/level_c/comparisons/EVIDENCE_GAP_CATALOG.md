# Level C evidence-gap catalog

| Category | Count | Baseline observation | Resolution |
|---|---:|---|---|
| COLLECTOR_GAP | 9 | Missing Airflow/PostgreSQL observations and normalized dbt statuses | Bounded collectors and status summaries |
| CORRELATION_GAP | 1 | dbt evidence lacked benchmark-run correlation | Exact cross-source scenario key |
| INTEGRITY_GAP | 1 | Derived dbt invocation had no item integrity | Integrity-bearing bounded summary |
| EXPECTATION_ERROR | 0 | None observed | No scenario version change |
| ENVIRONMENTAL_LIMITATION | 2 attempts | Worker entry point/PATH integration | Module entry point and inherited PATH |

Unexpected useful evidence retained for future scenario review includes
`postgres.connection` and `postgres.schema`. Raw dbt artifacts, git state, collection
lifecycle, and the wrapped legacy packet were also preserved; their diagnostic necessity
has not been established.
