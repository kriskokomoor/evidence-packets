\pset pager off

-- A1. Baseline and additive-object inventory.
SELECT
  (SELECT count(*) FROM operational_intelligence.evidence_packet) AS packets,
  (SELECT count(*) FROM operational_intelligence.node_execution) AS node_executions,
  (SELECT count(*) FROM operational_intelligence.evidence_source) AS sources,
  (SELECT count(*) FROM operational_intelligence.collection_run) AS collection_runs,
  (SELECT count(*) FROM operational_intelligence.evidence_artifact) AS artifacts;

-- A2. Every collection attempt is durable and grouped by terminal status.
SELECT status, count(*) AS attempts
FROM operational_intelligence.collection_run
GROUP BY status
ORDER BY status;

-- A3. No terminal run is missing a completion timestamp.
SELECT count(*) AS invalid_terminal_timestamps
FROM operational_intelligence.collection_run
WHERE status <> 'running' AND collection_completed_at IS NULL;

-- A4. Every successful/partial run has a packet; replays cite an earlier run.
SELECT
  count(*) FILTER (
    WHERE status IN ('success','partial') AND evidence_packet_id IS NULL
  ) AS successful_without_packet,
  count(*) FILTER (
    WHERE replay_of_collection_run_id IS NOT NULL
  ) AS exact_replays
FROM operational_intelligence.collection_run;

-- A5. Failed collections retain structured errors.
SELECT
  count(*) AS failed_runs,
  count(*) FILTER (WHERE error_code IS NULL OR error_message_redacted IS NULL)
    AS failed_without_structured_error
FROM operational_intelligence.collection_run
WHERE status = 'failed';

-- A6. Artifact inventory by logical name and capture outcome.
SELECT logical_name, capture_status, count(*) AS artifacts
FROM operational_intelligence.evidence_artifact
GROUP BY logical_name, capture_status
ORDER BY logical_name, capture_status;

-- A7. Historical packets have one backfilled collection run each.
SELECT count(*) AS historical_packets_without_run
FROM operational_intelligence.evidence_packet ep
WHERE ep.packet_schema_version = '0.1.0'
  AND NOT EXISTS (
    SELECT 1 FROM operational_intelligence.collection_run cr
    WHERE cr.evidence_packet_id = ep.packet_id
  );

-- A8. No logical invocation is duplicated in the packet table.
SELECT count(*) AS duplicate_logical_invocations
FROM (
  SELECT project_name, invocation_id
  FROM operational_intelligence.evidence_packet
  GROUP BY project_name, invocation_id
  HAVING count(*) > 1
) duplicates;

-- A9. Conflicts are visible with both hashes and the original packet link.
SELECT
  count(*) AS conflicts,
  count(*) FILTER (
    WHERE evidence_packet_id IS NULL
       OR existing_content_hash IS NULL
       OR incoming_content_hash IS NULL
       OR existing_content_hash = incoming_content_hash
  ) AS incomplete_conflicts
FROM operational_intelligence.collection_run
WHERE status = 'conflict';

-- A10. Known exact secret-bearing keys have no non-redacted values in retained
-- raw JSON. dbt vars are checked separately because their keys are arbitrary.
SELECT count(*) AS artifacts_with_known_unredacted_secret_values
FROM operational_intelligence.evidence_artifact
WHERE content_json IS NOT NULL
  AND (
    jsonb_path_exists(content_json, '$.**.password ? (@ != "[REDACTED]")')
    OR jsonb_path_exists(content_json, '$.**.secret ? (@ != "[REDACTED]")')
    OR jsonb_path_exists(content_json, '$.**.token ? (@ != "[REDACTED]")')
    OR jsonb_path_exists(content_json, '$.**.credential ? (@ != "[REDACTED]")')
    OR jsonb_path_exists(content_json, '$.**.dsn ? (@ != "[REDACTED]")')
    OR jsonb_path_exists(content_json, '$.args.vars ? (@ != "[REDACTED]")')
  );

-- A11. Packet arguments do not contain non-redacted dbt vars/passwords.
SELECT count(*) AS packets_with_known_unredacted_sensitive_args
FROM operational_intelligence.evidence_packet
WHERE packet_schema_version = '0.2.0'
  AND (
    jsonb_path_exists(packet, '$.invocation.args.password ? (@ != "[REDACTED]")')
    OR jsonb_path_exists(packet, '$.invocation.args.vars ? (@ != "[REDACTED]")')
  );

-- A12. New target identity is either resolved or explicitly unresolved.
SELECT
  count(*) AS v2_packets,
  count(*) FILTER (
    WHERE packet->'environment'->'target_identity_provenance' IS NULL
  ) AS missing_target_provenance,
  count(*) FILTER (
    WHERE packet->'environment'->>'target_name' IS NOT NULL
  ) AS target_name_populated,
  count(*) FILTER (
    WHERE packet->'environment'->'target_identity_provenance'
      ->'target_database'->>'confidence' = 'unresolved'
  ) AS target_database_explicitly_unresolved
FROM operational_intelligence.evidence_packet
WHERE packet_schema_version = '0.2.0';

-- A13. Original evidence remains queryable.
SELECT
  count(*) FILTER (WHERE packet_schema_version = '0.1.0') AS original_packets,
  (SELECT count(*) FROM operational_intelligence.node_execution ne
   JOIN operational_intelligence.evidence_packet ep2 USING (packet_id)
   WHERE ep2.packet_schema_version = '0.1.0') AS original_nodes
FROM operational_intelligence.evidence_packet;
