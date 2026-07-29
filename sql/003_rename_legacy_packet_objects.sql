BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'operational_intelligence'
          AND table_name = 'execution_packet'
    ) AND NOT EXISTS (
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'operational_intelligence'
          AND table_name = 'evidence_packet'
    ) THEN
        ALTER TABLE operational_intelligence.execution_packet
            RENAME TO evidence_packet;
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'operational_intelligence'
          AND table_name = 'collection_run'
          AND column_name = 'execution_packet_id'
    ) AND NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'operational_intelligence'
          AND table_name = 'collection_run'
          AND column_name = 'evidence_packet_id'
    ) THEN
        ALTER TABLE operational_intelligence.collection_run
            RENAME COLUMN execution_packet_id TO evidence_packet_id;
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'uq_execution_packet_invocation'
          AND conrelid = 'operational_intelligence.evidence_packet'::regclass
    ) THEN
        ALTER TABLE operational_intelligence.evidence_packet
            RENAME CONSTRAINT uq_execution_packet_invocation
            TO uq_evidence_packet_invocation;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'uq_execution_packet_hash'
          AND conrelid = 'operational_intelligence.evidence_packet'::regclass
    ) THEN
        ALTER TABLE operational_intelligence.evidence_packet
            RENAME CONSTRAINT uq_execution_packet_hash
            TO uq_evidence_packet_hash;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'collection_run_execution_packet_id_fkey'
          AND conrelid = 'operational_intelligence.collection_run'::regclass
    ) THEN
        ALTER TABLE operational_intelligence.collection_run
            RENAME CONSTRAINT collection_run_execution_packet_id_fkey
            TO collection_run_evidence_packet_id_fkey;
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_class
        WHERE relname = 'ix_execution_packet_started_at'
          AND relnamespace = 'operational_intelligence'::regnamespace
    ) THEN
        ALTER INDEX operational_intelligence.ix_execution_packet_started_at
            RENAME TO ix_evidence_packet_started_at;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_class
        WHERE relname = 'ix_execution_packet_project_status'
          AND relnamespace = 'operational_intelligence'::regnamespace
    ) THEN
        ALTER INDEX operational_intelligence.ix_execution_packet_project_status
            RENAME TO ix_evidence_packet_project_status;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_class
        WHERE relname = 'ix_execution_packet_json'
          AND relnamespace = 'operational_intelligence'::regnamespace
    ) THEN
        ALTER INDEX operational_intelligence.ix_execution_packet_json
            RENAME TO ix_evidence_packet_json;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_class
        WHERE relname = 'ix_collection_run_packet'
          AND relnamespace = 'operational_intelligence'::regnamespace
    ) THEN
        ALTER INDEX operational_intelligence.ix_collection_run_packet
            RENAME TO ix_collection_run_evidence_packet;
    END IF;
END $$;

COMMENT ON TABLE operational_intelligence.evidence_packet IS
    'Immutable dbt invocation evidence packets. The complete versioned packet is retained as jsonb.';

COMMIT;
