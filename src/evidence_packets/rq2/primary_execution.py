"""Shell-owned RQ2 primary execution CLI bound to the frozen cycle-2 Stage-B contract."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evidence_packets.rq1.diagnosis import (
    NEUTRAL_TASK,
    OPENAI_SYSTEM_PROMPT,
    DiagnosticRecord,
    _diagnostic_schema,
    render_provider_input,
)
from evidence_packets.rq1.gemini_primary_study import _load_pair
from evidence_packets.rq2.qualification_apparatus import (
    AmbiguousProviderOutcome,
    DefinitelyNotExecuted,
    ExecutionClassification,
    LocalProcessingFailure,
    ProviderSuccess,
    UnpersistedProviderSuccess,
    execute_provider_once,
    make_attempt_intent,
    reconcile_after_restart,
    recover_persisted_response,
)
from evidence_packets.util import canonical_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[3]
STAGE_B = ROOT / "research/rq2/cycles/cycle-2/stage_b"
CONTRACT = STAGE_B / "STAGE_B_INSTRUMENT_CONTRACT.json"
EXECUTION_MANIFEST = STAGE_B / "PRIMARY_EXECUTION_MANIFEST.json"
ORDER = STAGE_B / "PRIMARY_RANDOMIZED_ORDER.json"
COMPONENTS = STAGE_B / "STAGE_B_COMPONENT_HASHES.json"
EVENT_MANIFEST = ROOT / "research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json"
PLAN = ROOT / "research/rq1/study/STUDY_PLAN.json"
TRUTH = ROOT / "research/rq1/study/_private/ground-truth.json"
PRIMARY_ROOT = ROOT / "research/rq2/primary/provider-gemini-3.1-flash-lite"
CONTENT_COMMIT = "18fbe216fd48b1bd66a41d92e2e89ccbebd8d812"
FREEZE_COMMIT = "357d544d897cb0cdab617811662a7d3ce53f29a4"
CONTRACT_HASH = (
    "sha256:e34543e61d2506ffeb7c91b0e56cf9c359b0bc8d68ae9263e969a39d4fac29a4"
)
ORDER_HASH = "sha256:4f643f2181893e36b30d585413e774973b8f96180d9c8f0be7db3ed900a2f12b"
MODEL = "gemini-3.1-flash-lite"
PROVIDER = "google-gemini-generate-content-v1beta"
API_SURFACE = "generativelanguage.googleapis.com/v1beta:generateContent"
SUBJECT_VERSION = "gemini-generate-content-gemini-3.1-flash-lite-rq2-primary-v1"


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _write_new(path: Path, value: Any) -> None:
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def _self_hash(document: dict[str, Any], field: str) -> str:
    value = dict(document)
    stored = value.pop(field)
    if stored != sha256_bytes(canonical_json(value)):
        raise ValueError(f"self-hash mismatch: {field}")
    return stored


def _started_runs() -> list[str]:
    if not PRIMARY_ROOT.exists():
        return []
    return sorted(
        str(path.parent.parent.relative_to(ROOT))
        for path in PRIMARY_ROOT.glob(
            "*/requests/*/provider-attempts/attempt-*/request-state-002-SUBMISSION_ATTEMPTED.json"
        )
    )


def preflight(
    *,
    require_credential: bool = True,
    allow_started_run: bool = False,
    allow_dirty_worktree: bool = False,
) -> dict[str, Any]:
    contract, execution, order, inventory = map(
        _load, (CONTRACT, EXECUTION_MANIFEST, ORDER, COMPONENTS)
    )
    failures: list[str] = []
    try:
        if _git("rev-parse", CONTENT_COMMIT) != CONTENT_COMMIT:
            failures.append("Stage-B content commit missing")
        if _git("rev-parse", FREEZE_COMMIT) != FREEZE_COMMIT:
            failures.append("Stage-B freeze commit missing")
        if _git("rev-parse", f"{FREEZE_COMMIT}^") != CONTENT_COMMIT:
            failures.append(
                "Stage-B freeze commit is not direct child of content commit"
            )
        if (
            not allow_started_run
            and not allow_dirty_worktree
            and _git("status", "--porcelain")
        ):
            failures.append("working tree is not clean")
    except subprocess.CalledProcessError as error:
        failures.append(f"git identity check failed: {error}")
    try:
        _self_hash(contract, "instrument_contract_sha256")
    except ValueError as error:
        failures.append(str(error))
    if contract.get("instrument_contract_sha256") != CONTRACT_HASH:
        failures.append("wrong frozen instrument-contract identity")
    if order.get("order_sha256") != ORDER_HASH:
        failures.append("wrong randomized-order identity")
    if execution.get("matched_events") != 25 or execution.get("primary_requests") != 50:
        failures.append("wrong primary request count")
    if (
        len(order.get("order", [])) != 50
        or len({item["request_id"] for item in order.get("order", [])}) != 50
    ):
        failures.append("randomized order is not 50 unique requests")
    if contract.get("provider_binding", {}).get("requested_model") != MODEL:
        failures.append("wrong model binding")
    bad_components = [
        item["path"]
        for item in inventory.get("components", [])
        if _sha256(ROOT / item["path"]) != item["sha256"]
    ]
    if inventory.get("component_count") != 104 or bad_components:
        failures.append(f"Stage-B component mismatch: {bad_components}")
    credential_present = bool(os.environ.get("GEMINI_API_KEY"))
    if require_credential and not credential_present:
        failures.append("GEMINI_API_KEY is not present")
    started = _started_runs()
    if started and not allow_started_run:
        failures.append(f"existing primary provider attempt(s): {started}")
    free_bytes = shutil.disk_usage(ROOT).free
    if free_bytes < 1_000_000_000:
        failures.append("less than 1 GB free disk space")
    result = {
        "schema_version": "rq2-primary-shell-preflight-v1",
        "status": "PASS" if not failures else "FAIL",
        "checked_at_utc": datetime.now(UTC).isoformat(),
        "failures": failures,
        "content_commit": CONTENT_COMMIT,
        "freeze_commit": FREEZE_COMMIT,
        "contract_sha256": CONTRACT_HASH,
        "order_sha256": ORDER_HASH,
        "matched_events": 25,
        "requests": 50,
        "provider": PROVIDER,
        "model": MODEL,
        "credential_present": credential_present,
        "credential_value_exposed": False,
        "started_primary_runs": started,
        "free_disk_bytes": free_bytes,
        "external_requests_executed": 0,
    }
    if failures:
        raise RuntimeError(json.dumps(result, sort_keys=True))
    return result


def _request_index() -> dict[str, dict[str, Any]]:
    execution = _load(EXECUTION_MANIFEST)
    return {
        arm["request_id"]: {"event": event, "arm": arm}
        for event in execution["events"]
        for arm in event["arms"]
    }


def _case_index() -> dict[str, dict[str, Any]]:
    plans = _load(PLAN)["plans"]
    truth = _load(TRUTH)["records"]
    by_capture = {item["experiment_run_id"]: item for item in plans}
    execution = _load(EXECUTION_MANIFEST)
    return {
        event["event_id"]: _load_pair(by_capture[event["t0_capture_id"]], truth)
        for event in execution["events"]
    }


def _payload(presentation: dict[str, Any]) -> bytes:
    value = {
        "systemInstruction": {"parts": [{"text": OPENAI_SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": render_provider_input(NEUTRAL_TASK, presentation)}],
            }
        ],
        "generationConfig": {
            "candidateCount": 1,
            "temperature": 1.0,
            "topP": 0.95,
            "topK": 64,
            "maxOutputTokens": 2000,
            "responseMimeType": "application/json",
            "responseJsonSchema": _diagnostic_schema(),
        },
    }
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode()


def _callbacks(
    case: dict[str, Any],
    capture_id: str,
    presentation: dict[str, Any],
    context_id: str,
    holder: dict[str, ProviderSuccess],
):
    def resolver(output):
        references = list(output.supporting_references)
        for claim in output.factual_claims:
            references.extend(claim.supporting_references)
        counts = {"RESOLVED": 0, "UNSUPPORTED": 0, "AMBIGUOUS": 0}
        for reference in references:
            resolution = case["resolver"].resolve(reference).resolution
            counts[resolution] = counts.get(resolution, 0) + 1
        return {"executed": True, "counts": counts}

    def grader(output, resolution):
        success = holder["success"]
        record = DiagnosticRecord(
            context_id,
            SUBJECT_VERSION,
            0.0,
            success.latency_seconds,
            len(json.dumps(presentation, sort_keys=True).encode()),
            success.input_tokens,
            success.output_tokens,
            output,
            {
                "provider": "google-gemini",
                "request_id": success.provider_response_id,
                "http_request_id": success.http_request_id,
                "model": success.returned_model,
                "requested_model": success.requested_model,
                "conversation": None,
                "previous_response_id": None,
                "cached_content": None,
                "tools": [],
            },
        )
        grade = case["grader"].grade(
            capture_id, record, case["equivalence"], case["resolver"], True
        )
        return {
            "executed": True,
            "grade": asdict(grade),
            "context_id": context_id,
            "provider_response_id": success.provider_response_id,
            "returned_model": success.returned_model,
            "input_tokens": success.input_tokens,
            "output_tokens": success.output_tokens,
            "latency_seconds": success.latency_seconds,
            "resolution": resolution,
        }

    return resolver, grader


def _execute_request(
    run_root: Path,
    order_item: dict[str, Any],
    request: dict[str, Any],
    case: dict[str, Any],
) -> dict[str, Any]:
    event, arm = request["event"], request["arm"]
    request_root = run_root / "requests" / f"{order_item['execution_ordinal']:03d}"
    presentation = _load(ROOT / arm["presentation_path"])
    payload = _payload(presentation)
    payload_hash = "sha256:" + hashlib.sha256(payload).hexdigest()
    context_id = secrets.token_hex(16)
    holder: dict[str, ProviderSuccess] = {}
    resolver, grader = _callbacks(
        case, event["t0_capture_id"], presentation, context_id, holder
    )
    credential = os.environ["GEMINI_API_KEY"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

    def invoke() -> ProviderSuccess:
        request_value = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers={"x-goog-api-key": credential, "Content-Type": "application/json"},
        )
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request_value, timeout=180) as response:
                body_bytes = response.read()
                headers = dict(response.headers.items())
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:2000]
            raise RuntimeError(
                f"Gemini generateContent returned HTTP {error.code}: {detail}"
            ) from error
        latency = time.monotonic() - started
        body_text = body_bytes.decode()
        body = json.loads(body_text)
        usage = body.get("usageMetadata") or {}
        success = ProviderSuccess(
            body_text,
            headers,
            MODEL,
            body.get("modelVersion"),
            body.get("responseId"),
            headers.get("x-request-id") or headers.get("X-Request-Id"),
            usage.get("promptTokenCount"),
            usage.get("candidatesTokenCount"),
            latency,
        )
        holder["success"] = success
        return success

    existing_attempts = sorted((request_root / "provider-attempts").glob("attempt-*"))
    first_attempt = len(existing_attempts) + 1
    if first_attempt > 2:
        raise RuntimeError("frozen provider-attempt bound is exhausted")
    last_error: Exception | None = None
    for attempt_number in range(first_attempt, 3):
        attempt_root = (
            request_root / "provider-attempts" / f"attempt-{attempt_number:03d}"
        )
        intent = make_attempt_intent(
            event_id=event["event_id"],
            attempt_number=attempt_number,
            requested_provider=PROVIDER,
            requested_model=MODEL,
            request_payload_sha256=payload_hash,
            request_id=arm["request_id"],
            execution_ordinal=order_item["execution_ordinal"],
            arm=arm["arm"],
            presentation_sha256=arm["presentation_sha256"],
            context_id=context_id,
            stage_b_contract_sha256=CONTRACT_HASH,
        )
        try:
            completion = execute_provider_once(
                attempt_root,
                intent,
                invoke,
                resolver=resolver,
                grader=grader,
                schema=_diagnostic_schema(),
            )
            result = completion["grader_result"]
            observation = {
                "schema_version": "rq2-cycle-2-primary-observation-v1",
                "completion_status": "COMPLETED",
                "event_id": event["event_id"],
                "arm": "durable" if arm["arm"] == "durable_t0" else "reconstruction",
                "request_id": arm["request_id"],
                "execution_ordinal": order_item["execution_ordinal"],
                "context_id": result["context_id"],
                "provider_response_id": result["provider_response_id"],
                "provider": PROVIDER,
                "requested_model_identifier": MODEL,
                "returned_model_version": result["returned_model"],
                "provider_api_surface": API_SURFACE,
                "renderer_identity": "evidence_packets.rq1.presentations.build_packet:rq1-view-v0.4.0",
                "grader_identity": "evidence_packets.rq1.grading.GroundTruthGrader",
                "diagnostic_adapter_identity": SUBJECT_VERSION,
                "instrument_contract_sha256": CONTRACT_HASH,
                "structured_output_valid": True,
                "resolver_executed": True,
                "grader_executed": True,
                "stateless_request": True,
                "tools": [],
                "input_tokens": result["input_tokens"],
                "output_tokens": result["output_tokens"],
                "latency_seconds": result["latency_seconds"],
                "retry_count": attempt_number - 1,
                "grader_result": result["grade"],
                "resolver_result": completion["resolver_result"],
            }
            _write_new(request_root / "observation.json", observation)
            return observation
        except DefinitelyNotExecuted as error:
            last_error = error
            if attempt_number == 2:
                raise
            time.sleep(1)
        except LocalProcessingFailure:
            completion = recover_persisted_response(
                attempt_root,
                resolver=resolver,
                grader=grader,
                schema=_diagnostic_schema(),
            )
            result = completion["grader_result"]
            observation = {
                "schema_version": "rq2-cycle-2-primary-observation-v1",
                "completion_status": "COMPLETED",
                "event_id": event["event_id"],
                "arm": "durable" if arm["arm"] == "durable_t0" else "reconstruction",
                "request_id": arm["request_id"],
                "execution_ordinal": order_item["execution_ordinal"],
                "context_id": result["context_id"],
                "provider_response_id": result["provider_response_id"],
                "provider": PROVIDER,
                "requested_model_identifier": MODEL,
                "returned_model_version": result["returned_model"],
                "provider_api_surface": API_SURFACE,
                "instrument_contract_sha256": CONTRACT_HASH,
                "structured_output_valid": True,
                "resolver_executed": True,
                "grader_executed": True,
                "stateless_request": True,
                "tools": [],
                "input_tokens": result["input_tokens"],
                "output_tokens": result["output_tokens"],
                "latency_seconds": result["latency_seconds"],
                "retry_count": attempt_number - 1,
                "grader_result": result["grade"],
                "resolver_result": completion["resolver_result"],
                "local_recovery": True,
            }
            _write_new(request_root / "observation.json", observation)
            return observation
    raise AssertionError("retry loop exhausted") from last_error


def run(run_id: str, *, resume: bool = False) -> dict[str, Any]:
    preflight(
        require_credential=True,
        allow_started_run=resume,
        allow_dirty_worktree=True,
    )
    if not run_id or "/" in run_id or run_id in {".", ".."}:
        raise ValueError("run-id must be one safe path segment")
    run_root = PRIMARY_ROOT / run_id
    if run_root.exists() and not resume:
        raise FileExistsError(f"primary run already exists: {run_root}")
    if resume:
        records = sorted(run_root.glob("RECONCILIATION*.json"))
        if not records:
            raise FileNotFoundError("resume requires a persisted reconciliation record")
        approval = _load(records[-1])
        if not approval.get("resume_permitted"):
            raise RuntimeError("reconciliation does not permit resume")
    else:
        run_root.mkdir(parents=True)
        _write_new(
            run_root / "PRE_RUN_INTEGRITY.json",
            preflight(require_credential=True, allow_dirty_worktree=True),
        )
        _write_new(
            run_root / "EXECUTION.json",
            {
                "schema_version": "rq2-cycle-2-primary-execution-v1",
                "status": "RUNNING",
                "run_id": run_id,
                "started_at_utc": datetime.now(UTC).isoformat(),
                "instrument_contract_sha256": CONTRACT_HASH,
                "order_sha256": ORDER_HASH,
                "requests_planned": 50,
                "finalizer_automatic": False,
            },
        )
    order = _load(ORDER)["order"]
    requests, cases = _request_index(), _case_index()
    for item in order:
        request_root = run_root / "requests" / f"{item['execution_ordinal']:03d}"
        if (request_root / "observation.json").exists():
            continue
        try:
            observation = _execute_request(
                run_root, item, requests[item["request_id"]], cases[item["event_id"]]
            )
            print(
                f"REQUEST {item['execution_ordinal']:02d}/50 COMPLETE "
                f"{observation['request_id']}",
                flush=True,
            )
        except (AmbiguousProviderOutcome, UnpersistedProviderSuccess) as error:
            _write_new(
                request_root / "terminal-primary-incomplete-invalid.json",
                {
                    "status": "INCOMPLETE_INVALID",
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "request_consumed": True,
                    "provider_retry_permitted": False,
                },
            )
            raise
        if item["execution_ordinal"] < 50:
            time.sleep(2)
    summary = verify(run_root)
    _write_new(run_root / "PRIMARY_EXECUTION_COMPLETE.json", summary)
    return summary


def status(run_root: Path) -> dict[str, Any]:
    requests = sorted((run_root / "requests").glob("*")) if run_root.exists() else []
    observations = [path / "observation.json" for path in requests]
    states = sorted(
        run_root.glob("requests/*/provider-attempts/attempt-*/request-state-*.json")
    )
    latest = _load(states[-1]) if states else None
    terminal = list(
        run_root.glob("requests/*/terminal-primary-incomplete-invalid.json")
    )
    return {
        "run_root": str(run_root),
        "exists": run_root.exists(),
        "requests_started": len(requests),
        "requests_completed": sum(path.exists() for path in observations),
        "latest_state": latest,
        "incomplete_invalid_records": [str(path) for path in terminal],
        "normal_completion": (run_root / "PRIMARY_EXECUTION_COMPLETE.json").exists(),
    }


def reconcile(run_root: Path) -> dict[str, Any]:
    if (run_root / "PRIMARY_EXECUTION_COMPLETE.json").exists():
        result = {"classification": "COMPLETE", "resume_permitted": False}
    else:
        request_roots = sorted(run_root.glob("requests/*"))
        if not request_roots:
            result = {"classification": "NO_REQUEST_STARTED", "resume_permitted": True}
        else:
            current = request_roots[-1]
            if (current / "observation.json").exists():
                result = {
                    "classification": "LAST_REQUEST_COMPLETE",
                    "resume_permitted": True,
                    "request_root": str(current),
                }
            else:
                attempts = sorted((current / "provider-attempts").glob("attempt-*"))
                if not attempts:
                    result = {
                        "classification": "NO_PROVIDER_ATTEMPT_STARTED",
                        "resume_permitted": True,
                        "request_root": str(current),
                    }
                else:
                    attempt = attempts[-1]
                    state_files = list(attempt.glob("request-state-*.json"))
                    classification = (
                        reconcile_after_restart(attempt)
                        if state_files
                        else ExecutionClassification.DEFINITELY_NOT_EXECUTED
                    )
                    response = attempt / "provider-response.json"
                    if response.exists():
                        decision = "PERSISTED_RESPONSE_LOCAL_RECOVERY_REQUIRED"
                        resume_permitted = False
                    elif (
                        classification
                        is ExecutionClassification.DEFINITELY_NOT_EXECUTED
                    ):
                        decision = "DEFINITELY_NOT_EXECUTED"
                        resume_permitted = len(attempts) < 2
                    elif (
                        classification
                        is ExecutionClassification.AMBIGUOUS_EXECUTION_STATUS
                    ):
                        decision = "AMBIGUOUS_CONSUMED_PRIMARY_INCOMPLETE_INVALID"
                        resume_permitted = False
                    else:
                        decision = "EXECUTED_RESPONSE_NOT_RECOVERABLE_PRIMARY_INCOMPLETE_INVALID"
                        resume_permitted = False
                    result = {
                        "classification": decision,
                        "execution_classification": classification,
                        "resume_permitted": resume_permitted,
                        "request_root": str(current),
                        "attempt_root": str(attempt),
                        "local_recovery_permitted": response.exists(),
                    }
    path = run_root / "RECONCILIATION.json"
    if path.exists():
        path = (
            run_root
            / f"RECONCILIATION-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
        )
    _write_new(path, {**result, "recorded_at_utc": datetime.now(UTC).isoformat()})
    return result


def recover_local(run_root: Path, request_ordinal: int) -> dict[str, Any]:
    """Recover one persisted response locally; this function has no provider-call path."""
    request_root = run_root / "requests" / f"{request_ordinal:03d}"
    if (request_root / "observation.json").exists():
        raise FileExistsError("request observation already exists")
    attempts = sorted((request_root / "provider-attempts").glob("attempt-*"))
    if not attempts:
        raise FileNotFoundError("request has no provider attempt")
    attempt = attempts[-1]
    evidence = _load(attempt / "provider-response.json")
    intent = _load(attempt / "intent.json")
    request_id = intent["request_id"]
    request = _request_index()[request_id]
    event, arm = request["event"], request["arm"]
    presentation = _load(ROOT / arm["presentation_path"])
    case = _case_index()[event["event_id"]]
    holder = {
        "success": ProviderSuccess(
            evidence["response_body_text"],
            evidence["response_headers"],
            evidence["requested_model"],
            evidence["returned_model"],
            evidence["provider_response_id"],
            evidence["http_request_id"],
            evidence["input_tokens"],
            evidence["output_tokens"],
            evidence["latency_seconds"],
        )
    }
    resolver, grader = _callbacks(
        case, event["t0_capture_id"], presentation, intent["context_id"], holder
    )
    completion = recover_persisted_response(
        attempt, resolver=resolver, grader=grader, schema=_diagnostic_schema()
    )
    result = completion["grader_result"]
    observation = {
        "schema_version": "rq2-cycle-2-primary-observation-v1",
        "completion_status": "COMPLETED",
        "event_id": event["event_id"],
        "arm": "durable" if arm["arm"] == "durable_t0" else "reconstruction",
        "request_id": request_id,
        "execution_ordinal": request_ordinal,
        "context_id": result["context_id"],
        "provider_response_id": result["provider_response_id"],
        "provider": PROVIDER,
        "requested_model_identifier": MODEL,
        "returned_model_version": result["returned_model"],
        "provider_api_surface": API_SURFACE,
        "instrument_contract_sha256": CONTRACT_HASH,
        "structured_output_valid": True,
        "resolver_executed": True,
        "grader_executed": True,
        "stateless_request": True,
        "tools": [],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "latency_seconds": result["latency_seconds"],
        "retry_count": int(intent["attempt_number"]) - 1,
        "grader_result": result["grade"],
        "resolver_result": completion["resolver_result"],
        "local_recovery": True,
    }
    _write_new(request_root / "observation.json", observation)
    return observation


def verify(run_root: Path) -> dict[str, Any]:
    observations = [
        _load(path) for path in sorted(run_root.glob("requests/*/observation.json"))
    ]
    response_files = sorted(
        run_root.glob("requests/*/provider-attempts/attempt-*/provider-response.json")
    )
    response_ids = [item.get("provider_response_id") for item in observations]
    ambiguous = list(
        run_root.glob(
            "requests/*/provider-attempts/attempt-*/request-state-*-OUTCOME_AMBIGUOUS.json"
        )
    )
    retries = sum(int(item.get("retry_count", 0)) for item in observations)
    result = {
        "schema_version": "rq2-cycle-2-primary-completion-verification-v1",
        "status": "PASS"
        if len(observations) == len(response_files) == 50 and not ambiguous
        else "INCOMPLETE_INVALID",
        "requests_planned": 50,
        "requests_completed": len(observations),
        "provider_responses_persisted": len(response_files),
        "unique_provider_response_ids": len(set(response_ids)),
        "retries": retries,
        "ambiguous_outcomes": len(ambiguous),
        "instrument_contract_sha256": CONTRACT_HASH,
        "order_sha256": ORDER_HASH,
        "finalization_executed": False,
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preflight")
    run_parser = commands.add_parser("run")
    run_parser.add_argument("--run-id", required=True)
    run_parser.add_argument("--resume", action="store_true")
    for name in ("status", "reconcile", "verify"):
        item = commands.add_parser(name)
        item.add_argument("--run-dir", type=Path, required=True)
    recovery = commands.add_parser("recover-local")
    recovery.add_argument("--run-dir", type=Path, required=True)
    recovery.add_argument("--request-ordinal", type=int, required=True)
    args = parser.parse_args()
    if args.command == "preflight":
        result = preflight()
    elif args.command == "run":
        result = run(args.run_id, resume=args.resume)
    elif args.command == "status":
        result = status(args.run_dir)
    elif args.command == "reconcile":
        result = reconcile(args.run_dir)
    elif args.command == "recover-local":
        result = recover_local(args.run_dir, args.request_ordinal)
    else:
        result = verify(args.run_dir)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
