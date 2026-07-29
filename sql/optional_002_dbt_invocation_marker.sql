CREATE TABLE IF NOT EXISTS operational_intelligence.dbt_invocation_marker (
    invocation_id text PRIMARY KEY,
    run_started_at timestamptz NOT NULL,
    completed_at timestamptz NOT NULL,
    succeeded_count integer NOT NULL,
    non_success_count integer NOT NULL
);
