from __future__ import annotations

import json
from pathlib import Path

from evidence_packets.rq2.primary_execution import (
    ORDER_HASH,
    preflight,
    reconcile,
    status,
    verify,
)
from evidence_packets.rq2.qualification_apparatus import (
    ExecutionClassification,
    ProviderCallState,
    _atomic_write_new,
    _record_state,
    make_attempt_intent,
)


def test_preflight_is_local_only_and_binds_frozen_50_request_contract():
    result = preflight(require_credential=False, allow_dirty_worktree=True)
    assert result["status"] == "PASS"
    assert result["requests"] == 50
    assert result["order_sha256"] == ORDER_HASH
    assert result["external_requests_executed"] == 0


def test_status_and_verify_empty_run_are_read_only(tmp_path: Path):
    run = tmp_path / "run"
    before = list(tmp_path.rglob("*"))
    assert status(run)["requests_completed"] == 0
    assert verify(run)["status"] == "INCOMPLETE_INVALID"
    assert list(tmp_path.rglob("*")) == before


def test_reconcile_in_flight_attempt_persists_ambiguity_and_blocks_resume(
    tmp_path: Path,
):
    run = tmp_path / "run"
    attempt = run / "requests/001/provider-attempts/attempt-001"
    intent = make_attempt_intent(
        event_id="dbt-replacement-event-001",
        attempt_number=1,
        requested_provider="google-gemini-generate-content-v1beta",
        requested_model="gemini-3.1-flash-lite",
        request_payload_sha256="sha256:test",
        request_id="dbt-replacement-event-001:durable_t0",
        context_id="test-context",
    )
    _atomic_write_new(attempt / "intent.json", intent)
    _record_state(
        attempt,
        intent,
        ProviderCallState.PREPARED,
        ExecutionClassification.DEFINITELY_NOT_EXECUTED,
    )
    _record_state(
        attempt,
        intent,
        ProviderCallState.SUBMISSION_ATTEMPTED,
        ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS,
    )
    result = reconcile(run)
    assert result["classification"] == "AMBIGUOUS_CONSUMED_PRIMARY_INCOMPLETE_INVALID"
    assert result["resume_permitted"] is False
    persisted = json.loads((run / "RECONCILIATION.json").read_text())
    assert persisted["resume_permitted"] is False
