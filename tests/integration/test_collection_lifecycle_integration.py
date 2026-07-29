from __future__ import annotations

import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest

from evidence_packets.errors import CollectorError
from evidence_packets.service import collect
from evidence_packets.storage import CollectionConflict

from tests.fixtures.dbt_artifacts import SCHEMA, artifact_pair, write_artifacts


@pytest.mark.integration
def test_database_lifecycle_replay_conflict_and_failure(tmp_path: Path) -> None:
    dsn = os.getenv("EVIDENCE_PACKETS_TEST_DSN")
    if not dsn:
        pytest.skip("EVIDENCE_PACKETS_TEST_DSN is not configured")
    test_run = uuid.uuid4().hex
    source_key = f"codex-controlled-fixture-{test_run}"
    invocation = f"codex-controlled-invocation-{test_run}"
    write_artifacts(tmp_path, invocation, optional="captured")
    _, inserted = collect(
        project_dir=tmp_path,
        target_dir=tmp_path,
        schema_path=SCHEMA,
        dsn=dsn,
        output_path=None,
        source_key=source_key,
    )
    assert inserted is True
    _, inserted = collect(
        project_dir=tmp_path,
        target_dir=tmp_path,
        schema_path=SCHEMA,
        dsn=dsn,
        output_path=None,
        source_key=source_key,
    )
    assert inserted is False

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(
                collect,
                project_dir=tmp_path,
                target_dir=tmp_path,
                schema_path=SCHEMA,
                dsn=dsn,
                output_path=None,
                source_key=source_key,
            )
            for _ in range(2)
        ]
        assert [future.result()[1] for future in futures] == [False, False]

    manifest, _ = artifact_pair(invocation)
    manifest["nodes"]["model.fixture.node_0"]["compiled_code"] = "select 2"
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(CollectionConflict):
        collect(
            project_dir=tmp_path,
            target_dir=tmp_path,
            schema_path=SCHEMA,
            dsn=dsn,
            output_path=None,
            source_key=source_key,
        )

    failed_target = tmp_path / "missing"
    failed_target.mkdir()
    with pytest.raises(CollectorError):
        collect(
            project_dir=failed_target,
            target_dir=failed_target,
            schema_path=SCHEMA,
            dsn=dsn,
            output_path=None,
            source_key=source_key,
        )

    partial_target = tmp_path / "partial"
    partial_invocation = f"{invocation}-partial"
    write_artifacts(partial_target, partial_invocation, optional="invalid")
    _, partial_inserted = collect(
        project_dir=partial_target,
        target_dir=partial_target,
        schema_path=SCHEMA,
        dsn=dsn,
        output_path=None,
        source_key=source_key,
    )
    assert partial_inserted is True

    secret = "fixture-secret-never-store"
    with psycopg.connect(dsn) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT status, count(*) FROM operational_intelligence.collection_run cr
            JOIN operational_intelligence.evidence_source es USING (source_id)
            WHERE es.source_key=%s GROUP BY status
            """,
            (source_key,),
        )
        statuses = dict(cursor.fetchall())
        assert statuses["success"] >= 2
        assert statuses["partial"] >= 1
        assert statuses["conflict"] >= 1
        assert statuses["failed"] >= 1
        cursor.execute(
            """
            SELECT count(*) FROM operational_intelligence.evidence_packet
            WHERE project_name='fixture_project' AND invocation_id=%s
            """,
            (invocation,),
        )
        assert cursor.fetchone()[0] == 1
        cursor.execute(
            """
            SELECT count(*) FROM operational_intelligence.evidence_artifact ea
            JOIN operational_intelligence.collection_run cr USING (collection_run_id)
            JOIN operational_intelligence.evidence_source es USING (source_id)
            WHERE es.source_key=%s AND ea.capture_status='captured'
              AND ea.logical_name IN ('manifest.json','run_results.json')
            """,
            (source_key,),
        )
        assert cursor.fetchone()[0] >= 4
        cursor.execute(
            """
            SELECT count(*) FROM operational_intelligence.evidence_artifact
            WHERE content_json::text LIKE %s
            """,
            (f"%{secret}%",),
        )
        assert cursor.fetchone()[0] == 0
        cursor.execute(
            """
            SELECT count(*) FROM operational_intelligence.evidence_packet
            WHERE packet::text LIKE %s
            """,
            (f"%{secret}%",),
        )
        assert cursor.fetchone()[0] == 0
