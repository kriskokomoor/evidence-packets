from __future__ import annotations

import json
from pathlib import Path

import psycopg

from .artifacts import CapturedArtifact, capture_json_artifact
from .builder import build_evidence_packet
from .errors import CollectorError
from .redaction import redact_message
from .storage import (
    CollectionConflict,
    create_collection_run,
    finalize_collection_run,
    persist_artifact,
    persist_packet_explicit,
    resolve_source,
    update_collection_execution_id,
)
from .validation import validate_evidence_packet


def _descriptor(artifact: CapturedArtifact) -> dict:
    return {
        "logical_name": artifact.logical_name,
        "available": artifact.capture_status == "captured",
        "capture_status": artifact.capture_status,
        "hash": artifact.content_hash,
        "byte_size": artifact.byte_size,
        "artifact_schema_version": artifact.artifact_schema_version,
        "redaction_applied": artifact.redaction_applied,
    }


def collect(
    *,
    project_dir: Path,
    target_dir: Path,
    schema_path: Path,
    dsn: str | None,
    output_path: Path | None,
    command: str | None = None,
    command_args: list[str] | None = None,
    dbt_exit_code: int | None = None,
    source_key: str | None = None,
) -> tuple[dict, bool | None]:
    # Preserve file-only MVP operation when no evidence database is configured.
    if not dsn:
        packet = build_evidence_packet(
            project_dir=project_dir,
            target_dir=target_dir,
            command=command,
            command_args=command_args,
            dbt_exit_code=dbt_exit_code,
        )
        validate_evidence_packet(packet, schema_path)
        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(packet, indent=2) + "\n", encoding="utf-8"
            )
        return packet, None

    stable_source_key = source_key or project_dir.resolve().name
    source_id = resolve_source(
        dsn, source_key=stable_source_key, display_name=stable_source_key
    )
    run_id = create_collection_run(dsn, source_id=source_id)
    artifacts: dict[str, CapturedArtifact] = {}
    packet: dict | None = None

    try:
        for filename, required in (
            ("manifest.json", True),
            ("run_results.json", True),
            ("catalog.json", False),
            ("sources.json", False),
        ):
            artifact = capture_json_artifact(target_dir / filename, required=required)
            artifacts[filename] = artifact
            persist_artifact(dsn, run_id, artifact)

        required_failures = [
            artifact
            for name, artifact in artifacts.items()
            if name in {"manifest.json", "run_results.json"}
            and artifact.capture_status != "captured"
        ]
        if required_failures:
            names = ", ".join(item.logical_name for item in required_failures)
            raise CollectorError(
                f"Required dbt artifacts could not be captured: {names}"
            )

        manifest = artifacts["manifest.json"].content_json
        run_results = artifacts["run_results.json"].content_json
        assert manifest is not None and run_results is not None
        packet = build_evidence_packet(
            project_dir=project_dir,
            target_dir=target_dir,
            command=command,
            command_args=command_args,
            dbt_exit_code=dbt_exit_code,
            manifest_data=manifest,
            run_results_data=run_results,
            artifact_descriptors={
                name.removesuffix(".json"): _descriptor(artifact)
                for name, artifact in artifacts.items()
            },
        )
        validate_evidence_packet(packet, schema_path)
        invocation_id = packet["invocation"]["invocation_id"]
        update_collection_execution_id(dsn, run_id, invocation_id)

        result = persist_packet_explicit(dsn, packet)
        if result.outcome == "conflict":
            finalize_collection_run(
                dsn,
                run_id,
                status="conflict",
                packet_id=result.packet_id,
                error_code="INVOCATION_CONTENT_CONFLICT",
                error_message="Existing invocation has materially different packet content.",
                existing_hash=result.existing_hash,
                incoming_hash=result.incoming_hash,
            )
            raise CollectionConflict(result)

        optional_problem = any(
            artifact.capture_status != "captured"
            for name, artifact in artifacts.items()
            if name in {"catalog.json", "sources.json"}
        )
        status = "partial" if optional_problem else "success"
        finalize_collection_run(
            dsn,
            run_id,
            status=status,
            packet_id=result.packet_id,
            replay_of=result.replay_collection_run_id
            if result.outcome == "replay"
            else None,
            error_code="OPTIONAL_ARTIFACT_UNAVAILABLE" if optional_problem else None,
            error_message="One or more optional artifacts were missing or invalid."
            if optional_problem
            else None,
        )

        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(packet, indent=2) + "\n", encoding="utf-8"
            )
        return packet, result.outcome == "inserted"
    except CollectionConflict:
        raise
    except Exception as exc:
        # The run and artifacts were committed independently and survive this
        # failure. Finalization is also committed independently.
        try:
            finalize_collection_run(
                dsn,
                run_id,
                status="failed",
                error_code=type(exc).__name__.upper(),
                error_message=redact_message(exc),
            )
        except (RuntimeError, psycopg.Error):
            # Preserve the original failure. A still-running row is itself a
            # visible incomplete collector attempt for operator reconciliation.
            pass
        raise
