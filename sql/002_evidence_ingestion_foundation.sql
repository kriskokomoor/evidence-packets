BEGIN;

CREATE TABLE IF NOT EXISTS operational_intelligence.evidence_source (
    source_id uuid PRIMARY KEY,
    source_type text NOT NULL,
    source_key text NOT NULL,
    display_name text,
    configuration_fingerprint text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_type, source_key)
);

COMMENT ON TABLE operational_intelligence.evidence_source IS
    'Stable logical evidence sources. Configuration fingerprints contain only canonicalized redacted identity fields.';

CREATE TABLE IF NOT EXISTS operational_intelligence.collection_run (
    collection_run_id uuid PRIMARY KEY,
    source_id uuid NOT NULL
        REFERENCES operational_intelligence.evidence_source(source_id),
    external_execution_id text,
    collector_name text NOT NULL,
    collector_version text NOT NULL,
    redaction_policy_version text NOT NULL,
    status text NOT NULL
        CHECK (status IN ('running', 'success', 'partial', 'failed', 'conflict')),
    collection_started_at timestamptz NOT NULL,
    collection_completed_at timestamptz,
    error_code text,
    error_message_redacted text,
    evidence_packet_id uuid
        REFERENCES operational_intelligence.evidence_packet(packet_id)
        ON DELETE RESTRICT,
    replay_of_collection_run_id uuid
        REFERENCES operational_intelligence.collection_run(collection_run_id)
        ON DELETE RESTRICT,
    existing_content_hash text,
    incoming_content_hash text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (
        (status = 'running' AND collection_completed_at IS NULL)
        OR (status <> 'running' AND collection_completed_at IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS ix_collection_run_source_execution
    ON operational_intelligence.collection_run
        (source_id, external_execution_id, collection_started_at DESC);
CREATE INDEX IF NOT EXISTS ix_collection_run_status
    ON operational_intelligence.collection_run (status, collection_started_at DESC);
CREATE INDEX IF NOT EXISTS ix_collection_run_evidence_packet
    ON operational_intelligence.collection_run (evidence_packet_id)
    WHERE evidence_packet_id IS NOT NULL;

COMMENT ON TABLE operational_intelligence.collection_run IS
    'One durable collector attempt. Multiple attempts for one external execution are intentionally retained.';

CREATE TABLE IF NOT EXISTS operational_intelligence.evidence_artifact (
    artifact_id uuid PRIMARY KEY,
    collection_run_id uuid NOT NULL
        REFERENCES operational_intelligence.collection_run(collection_run_id)
        ON DELETE RESTRICT,
    logical_name text NOT NULL,
    source_artifact_type text NOT NULL,
    artifact_schema_version text,
    media_type text NOT NULL,
    content_hash text,
    byte_size bigint CHECK (byte_size IS NULL OR byte_size >= 0),
    content_json jsonb,
    capture_status text NOT NULL
        CHECK (capture_status IN ('captured', 'missing', 'invalid', 'redacted')),
    event_time timestamptz,
    collected_at timestamptz NOT NULL DEFAULT now(),
    error_code text,
    error_message_redacted text,
    UNIQUE (collection_run_id, logical_name),
    CHECK (
        (capture_status = 'captured' AND content_hash IS NOT NULL
            AND byte_size IS NOT NULL AND content_json IS NOT NULL)
        OR capture_status <> 'captured'
    )
);

CREATE INDEX IF NOT EXISTS ix_evidence_artifact_lookup
    ON operational_intelligence.evidence_artifact
        (logical_name, capture_status, collected_at DESC);
CREATE INDEX IF NOT EXISTS ix_evidence_artifact_content
    ON operational_intelligence.evidence_artifact USING gin
        (content_json jsonb_path_ops)
    WHERE content_json IS NOT NULL;

COMMENT ON TABLE operational_intelligence.evidence_artifact IS
    'Immutable sanitized source artifacts or explicit missing/invalid/redacted capture outcomes.';

-- Historical compatibility: create one logical dbt source per existing project.
INSERT INTO operational_intelligence.evidence_source (
    source_id, source_type, source_key, display_name, configuration_fingerprint
)
SELECT
    md5('dbt:' || project_name)::uuid,
    'dbt',
    project_name,
    project_name,
    'md5:' || md5('{"source_key":"' || project_name || '","source_type":"dbt"}')
FROM operational_intelligence.evidence_packet
GROUP BY project_name
ON CONFLICT (source_type, source_key) DO NOTHING;

-- Historical packets remain byte-for-byte unchanged. packet_id is reused as a
-- deterministic collection-run ID in this separate keyspace.
INSERT INTO operational_intelligence.collection_run (
    collection_run_id,
    source_id,
    external_execution_id,
    collector_name,
    collector_version,
    redaction_policy_version,
    status,
    collection_started_at,
    collection_completed_at,
    evidence_packet_id,
    created_at
)
SELECT
    ep.packet_id,
    es.source_id,
    ep.invocation_id,
    COALESCE(ep.packet->'provenance'->>'collector_name', 'evidence-packets'),
    COALESCE(ep.packet->'provenance'->>'collector_version', 'unknown'),
    'historical-unredacted-v0',
    'success',
    ep.collected_at,
    ep.collected_at,
    ep.packet_id,
    ep.collected_at
FROM operational_intelligence.evidence_packet ep
JOIN operational_intelligence.evidence_source es
  ON es.source_type = 'dbt' AND es.source_key = ep.project_name
WHERE ep.packet_schema_version = '0.1.0'
ON CONFLICT (collection_run_id) DO NOTHING;

-- Descriptor-only rows make historical raw-evidence absence explicit without
-- fabricating content or byte sizes.
INSERT INTO operational_intelligence.evidence_artifact (
    artifact_id,
    collection_run_id,
    logical_name,
    source_artifact_type,
    media_type,
    content_hash,
    capture_status,
    collected_at,
    error_code,
    error_message_redacted
)
SELECT
    md5(ep.packet_id::text || ':' || artifact.logical_name)::uuid,
    ep.packet_id,
    artifact.logical_name,
    artifact.logical_name,
    'application/json',
    artifact.content_hash,
    'missing',
    ep.collected_at,
    'HISTORICAL_CONTENT_NOT_RETAINED',
    'Historical artifact content was not retained by collector version 0.1.0.'
FROM operational_intelligence.evidence_packet ep
CROSS JOIN LATERAL (
    VALUES
      ('manifest.json', ep.packet->'artifacts'->'manifest'->>'hash'),
      ('run_results.json', ep.packet->'artifacts'->'run_results'->>'hash'),
      ('catalog.json', ep.packet->'artifacts'->'catalog'->>'hash'),
      ('sources.json', ep.packet->'artifacts'->'sources'->>'hash')
) AS artifact(logical_name, content_hash)
WHERE ep.packet_schema_version = '0.1.0'
ON CONFLICT (collection_run_id, logical_name) DO NOTHING;

COMMIT;
