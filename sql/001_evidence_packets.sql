BEGIN;

CREATE SCHEMA IF NOT EXISTS operational_intelligence;

CREATE TABLE IF NOT EXISTS operational_intelligence.evidence_packet (
    packet_id uuid PRIMARY KEY,
    packet_schema_version text NOT NULL,
    packet_type text NOT NULL CHECK (packet_type = 'dbt_execution'),
    invocation_id text NOT NULL,
    project_name text NOT NULL,
    invocation_status text NOT NULL,
    started_at timestamptz NOT NULL,
    completed_at timestamptz NOT NULL,
    elapsed_seconds numeric NOT NULL CHECK (elapsed_seconds >= 0),
    packet_content_hash text NOT NULL,
    packet jsonb NOT NULL,
    collected_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT uq_evidence_packet_invocation
        UNIQUE (project_name, invocation_id),
    CONSTRAINT uq_evidence_packet_hash
        UNIQUE (packet_content_hash)
);

CREATE INDEX IF NOT EXISTS ix_evidence_packet_started_at
    ON operational_intelligence.evidence_packet (started_at DESC);

CREATE INDEX IF NOT EXISTS ix_evidence_packet_project_status
    ON operational_intelligence.evidence_packet (project_name, invocation_status, started_at DESC);

CREATE INDEX IF NOT EXISTS ix_evidence_packet_json
    ON operational_intelligence.evidence_packet USING gin (packet jsonb_path_ops);

CREATE TABLE IF NOT EXISTS operational_intelligence.node_execution (
    packet_id uuid NOT NULL
        REFERENCES operational_intelligence.evidence_packet(packet_id)
        ON DELETE RESTRICT,
    unique_id text NOT NULL,
    resource_type text NOT NULL,
    node_name text NOT NULL,
    package_name text,
    relation_name text,
    status text NOT NULL,
    execution_seconds numeric NOT NULL CHECK (execution_seconds >= 0),
    adapter_response jsonb NOT NULL DEFAULT '{}'::jsonb,
    node_payload jsonb NOT NULL,
    PRIMARY KEY (packet_id, unique_id)
);

CREATE INDEX IF NOT EXISTS ix_node_execution_unique_id
    ON operational_intelligence.node_execution (unique_id);

CREATE INDEX IF NOT EXISTS ix_node_execution_failure
    ON operational_intelligence.node_execution (status, unique_id)
    WHERE status NOT IN ('success', 'pass');

CREATE INDEX IF NOT EXISTS ix_node_execution_payload
    ON operational_intelligence.node_execution USING gin (node_payload jsonb_path_ops);

COMMENT ON TABLE operational_intelligence.evidence_packet IS
    'Immutable dbt invocation evidence packets. The complete versioned packet is retained as jsonb.';
COMMENT ON TABLE operational_intelligence.node_execution IS
    'Relational projection of independently addressable dbt node execution facts.';

COMMIT;
