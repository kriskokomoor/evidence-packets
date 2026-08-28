"""Network-incapable RQ2 cycle-2 finalization compatibility materializer."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evidence_packets.rq1.canonical import SourceArtifact, decompose_artifacts
from evidence_packets.rq1.diagnosis import (
    NEUTRAL_TASK,
    OPENAI_SYSTEM_PROMPT,
    _diagnostic_schema,
    render_provider_input,
)
from evidence_packets.rq1.nano_provider_qualification import (
    _inventory as load_inventory,
)
from evidence_packets.rq1.presentations import build_packet
from evidence_packets.util import canonical_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[3]
CONTRACT_ROOT = ROOT / "research/rq2/cycles/cycle-2/finalization_contract"
EVENT_MANIFEST = ROOT / "research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json"
STAGE_B = ROOT / "research/rq2/cycles/cycle-2/stage_b"
STAGE_B_CONTRACT = STAGE_B / "STAGE_B_INSTRUMENT_CONTRACT.json"
EXECUTION_MANIFEST = STAGE_B / "PRIMARY_EXECUTION_MANIFEST.json"
ORDER = STAGE_B / "PRIMARY_RANDOMIZED_ORDER.json"
PRIMARY_IMPLEMENTATION = ROOT / "src/evidence_packets/rq2/primary_execution.py"
OPERATIONAL_PREP_COMMIT = "f9b133faf04e075d9d95f87ecac88deb70687d82"
PRIMARY_IMPLEMENTATION_SHA256 = (
    "7781408d00a6449a7348202acaf2aed5e0ab22c0b69a113b86ff9ea4f04c9186"
)
ADAPTER_IDENTITY = "gemini-generate-content-gemini-3.1-flash-lite-rq2-primary-v1"
GRADER_IDENTITY = "evidence_packets.rq1.grading.GroundTruthGrader"
GRADER_VERSION = "rq1-grader-v0.2.0"
RENDERER_IDENTITY = "evidence_packets.rq1.presentations.build_packet:rq1-view-v0.4.0"
PAYLOAD_FILES = {
    "EVENT_MANIFEST.json",
    "INSTRUMENT_CONTRACT.json",
    "EXECUTION_RECORD.json",
}
CONTRACT_FILES = (
    "FINALIZATION_CONTRACT_DECISIONS.md",
    "FINALIZATION_FIELD_PROVENANCE.json",
    "FINALIZATION_INPUT_CONTRACT.json",
    "FINALIZATION_INPUT_CONTRACT.md",
)
GROUND_KEYS = {
    "ground_truth",
    "ground_truth_class",
    "expected_diagnosis",
    "expected_class",
    "adjudicated_class",
}
GROUND_TOKENS = {
    "data-quality-null",
    "data-quality-unique",
    "database-unavailable",
    "execution-time-limit",
    "invalid-sql",
    "nominal-execution",
    "numeric-computation-error",
    "orchestration-preflight-stop",
    "relation-absence",
    "transient-retry-recovery",
    "upstream-schema-change",
}
FIXTURE_KEYS = {
    "fixture_id",
    "mechanism",
    "category",
    "grounding_level",
    "scenario_class",
    "treatment",
    "arm",
    "provider_visible_arm_label",
    "manipulation_check",
    "implementation_class",
    "event_id",
    "t0_capture_id",
    "tn_capture_id",
    "request_id",
    "execution_ordinal",
    "presentation_sha256",
}
FIXTURE_TOKENS = {
    "durable",
    "reconstruction",
    "durable_t0",
    "reconstruction_tn",
    "atomic-dbt-target-bundle-replacement",
    "replacement",
    "impl-001",
    "impl-002",
    "impl-004",
    "impl-005",
    "impl-006",
    "impl-007",
    "impl-009",
    "impl-010",
    "impl-011",
    "impl-012",
}
TOKEN = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", re.ASCII)


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def _forbidden_name(path: Path) -> bool:
    name = path.name
    return (
        name.startswith((".", ".#"))
        or name.endswith((".tmp", ".temp", "~"))
        or name in {".DS_Store", "Thumbs.db"}
    )


def strict_tree_hash(root: Path, relative_files: list[Path] | None = None) -> str:
    """Hash a closed regular-file domain, rejecting links and special artifacts."""
    if not root.is_dir() or root.is_symlink():
        raise ValueError(f"invalid hash root: {root}")
    candidates = relative_files
    if candidates is None:
        candidates = [item.relative_to(root) for item in root.rglob("*")]
    files: list[Path] = []
    for relative in candidates:
        path = root / relative
        if any(_forbidden_name(part) for part in path.relative_to(root).parents):
            raise ValueError(f"forbidden directory in hash domain: {relative}")
        if path.is_symlink():
            raise ValueError(f"symlink in hash domain: {relative}")
        if path.is_dir():
            continue
        if _forbidden_name(path):
            raise ValueError(f"forbidden file in hash domain: {relative}")
        if not path.is_file():
            raise ValueError(f"non-regular file in hash domain: {relative}")
        files.append(relative)
    if not files:
        raise ValueError("empty hash domain")
    digest = hashlib.sha256()
    for relative in sorted(files, key=lambda item: item.as_posix().encode()):
        digest.update(relative.as_posix().encode())
        digest.update(b"\0")
        digest.update((root / relative).read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def compatibility_payload_files(view: Path) -> list[Path]:
    allowed = []
    for path in view.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlink in compatibility view: {path.relative_to(view)}")
        if path.is_dir() and not path.is_symlink():
            continue
        relative = path.relative_to(view)
        text = relative.as_posix()
        if text in PAYLOAD_FILES or re.fullmatch(
            r"(?:observations/[^/]+/completion|manipulations/[^/]+|sql-case-study/[^/]+/completion)\.json",
            text,
        ):
            allowed.append(relative)
            continue
        if text == "VIEW_PROVENANCE.json" or text.startswith("results/"):
            continue
        raise ValueError(f"unexpected compatibility-view artifact: {relative}")
    return allowed


def compatibility_payload_hash(view: Path) -> str:
    return strict_tree_hash(view, compatibility_payload_files(view))


def contract_identity() -> str:
    """Authenticate the exact four-file corrected-contract payload."""
    attestation = _load(CONTRACT_ROOT / "FINALIZATION_CONTRACT_ATTESTATION.json")
    for name in CONTRACT_FILES:
        if _file_sha256(CONTRACT_ROOT / name) != attestation["artifact_sha256"][name]:
            raise ValueError(f"contract artifact identity mismatch: {name}")
    actual = strict_tree_hash(CONTRACT_ROOT, [Path(name) for name in CONTRACT_FILES])
    if actual != attestation["contract_payload_sha256"]:
        raise ValueError("contract payload identity mismatch")
    return actual


def stage_b_identity(stage_b: dict[str, Any]) -> str:
    value = dict(stage_b)
    stored = value.pop("instrument_contract_sha256", None)
    actual = sha256_bytes(canonical_json(value))
    if stored != actual:
        raise ValueError("Stage-B instrument identity mismatch")
    return actual


def _adapter_projection(stage_b: dict[str, Any]) -> dict[str, Any]:
    identities = stage_b["identities"]
    projection = {
        "provider_binding": stage_b["provider_binding"],
        "generation_runtime": stage_b["generation_runtime"],
        "failure_policy": stage_b["failure_policy"],
        "persist_complete_response_before_local_processing": stage_b["audit"][
            "persist_complete_response_before_local_processing"
        ],
        "scientific_hashes": {
            "system_prompt": identities["system_prompt_sha256"],
            "task_prompt": identities["task_prompt_sha256"],
            "structured_output_schema": identities["structured_output_schema_sha256"],
            "renderer": identities["renderer_sha256"],
            "grader": identities["grader_sha256"],
        },
        "operational_prep_commit": OPERATIONAL_PREP_COMMIT,
        "primary_execution_blob_sha256": PRIMARY_IMPLEMENTATION_SHA256,
        "adapter_identity": ADAPTER_IDENTITY,
    }
    return projection


def adapter_config_identity(stage_b: dict[str, Any]) -> tuple[dict[str, Any], str]:
    if _file_sha256(PRIMARY_IMPLEMENTATION) != PRIMARY_IMPLEMENTATION_SHA256:
        raise ValueError("primary execution implementation identity mismatch")
    projection = _adapter_projection(stage_b)
    return projection, sha256_bytes(canonical_json(projection))


def _instrument(stage_b: dict[str, Any], returned_model: str) -> dict[str, Any]:
    projection, adapter_hash = adapter_config_identity(stage_b)
    binding, identities = stage_b["provider_binding"], stage_b["identities"]
    result = {
        "schema_version": "rq2-cycle-2-finalizer-instrument-v1",
        "source_stage_b_instrument_contract_sha256": stage_b[
            "instrument_contract_sha256"
        ],
        "provider": binding["provider_id"],
        "requested_model_identifier": binding["requested_model"],
        "returned_model_version": returned_model,
        "provider_api_surface": binding["api_surface"],
        "renderer_identity": RENDERER_IDENTITY,
        "grader_identity": GRADER_IDENTITY,
        "grader_version": GRADER_VERSION,
        "diagnostic_adapter_identity": ADAPTER_IDENTITY,
        "diagnostic_adapter_config": projection,
        "hashes": {
            "system_prompt": identities["system_prompt_sha256"],
            "task_prompt": identities["task_prompt_sha256"],
            "structured_output_schema": identities["structured_output_schema_sha256"],
            "renderer": identities["renderer_sha256"],
            "grader": identities["grader_sha256"],
            "diagnostic_adapter_config": adapter_hash,
        },
        "provider_configuration": {
            "generation_runtime": stage_b["generation_runtime"],
            "failure_policy": stage_b["failure_policy"],
            "audit": stage_b["audit"],
        },
    }
    result["contract_sha256"] = sha256_bytes(canonical_json(result))
    return result


def _load_artifacts(path: Path) -> tuple[SourceArtifact, ...]:
    return tuple(SourceArtifact(**item) for item in _load(path))


def _artifact_hash(item: SourceArtifact) -> str:
    return sha256_bytes(canonical_json(asdict(item)))


def _inventory(items: tuple[SourceArtifact, ...]) -> dict[str, str]:
    return {item.artifact_id: _artifact_hash(item) for item in items}


def _render(items: tuple[SourceArtifact, ...], inventory_path: Path) -> dict[str, Any]:
    inventory = load_inventory(inventory_path)
    inventory = replace(
        inventory,
        source_artifacts=items,
        factual_inventory=decompose_artifacts(items),
    )
    return asdict(build_packet(inventory))


def _replace_bundle(
    t0: tuple[SourceArtifact, ...], tn: tuple[SourceArtifact, ...]
) -> tuple[SourceArtifact, ...]:
    ids = {"dbt-manifest", "dbt-run_results"}
    later = {item.artifact_id: item for item in tn if item.artifact_id in ids}
    if set(later) != ids:
        raise ValueError("Tn lacks coherent dbt bundle")
    invocation_ids = {
        item.content.get("metadata", {}).get("invocation_id") for item in later.values()
    }
    if None in invocation_ids or len(invocation_ids) != 1:
        raise ValueError("Tn dbt bundle invocation is incoherent")
    return tuple(copy.deepcopy(later.get(item.artifact_id, item)) for item in t0)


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


def _scan(
    value: Any, keys: set[str], tokens: set[str], path: str = "$"
) -> list[dict[str, str]]:
    matches: list[dict[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = unicodedata.normalize("NFC", key).casefold()
            if normalized in keys:
                matches.append({"path": path, "class": "key", "match": normalized})
            matches.extend(_scan(child, keys, tokens, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            matches.extend(_scan(child, keys, tokens, f"{path}[{index}]"))
    elif isinstance(value, str):
        normalized = unicodedata.normalize("NFC", value).casefold()
        for token in TOKEN.findall(normalized):
            if token in tokens:
                matches.append({"path": path, "class": "token", "match": token})
    return matches


def verify_manipulation(
    event: dict[str, Any],
    execution_event: dict[str, Any],
    intents: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    t0_path = ROOT / event["t0"]["capture_path"] / "source-artifacts.json"
    tn_path = ROOT / event["tn"]["capture_path"] / "source-artifacts.json"
    t0, tn = _load_artifacts(t0_path), _load_artifacts(tn_path)
    durable_left, durable_right = copy.deepcopy(t0), copy.deepcopy(t0)
    reconstruction_a = _replace_bundle(durable_right, tn)
    reconstruction_b = _replace_bundle(copy.deepcopy(t0), copy.deepcopy(tn))
    inventory_path = ROOT / event["t0"]["capture_path"] / "factual-inventory.json"
    durable = _render(durable_left, inventory_path)
    reconstruction = _render(reconstruction_a, inventory_path)
    replay = _render(reconstruction_b, inventory_path)
    arms = {item["arm"]: item for item in execution_event["arms"]}
    frozen_durable = _load(ROOT / arms["durable_t0"]["presentation_path"])
    frozen_reconstruction = _load(ROOT / arms["reconstruction_tn"]["presentation_path"])
    before, after = _inventory(t0), _inventory(reconstruction_a)
    changed = sorted(key for key in before if before[key] != after[key])
    unchanged = sorted(key for key in before if before[key] == after[key])
    payload_proofs = {}
    ground_matches: list[dict[str, str]] = []
    fixture_matches: list[dict[str, str]] = []
    for arm_name, presentation in (
        ("durable_t0", frozen_durable),
        ("reconstruction_tn", frozen_reconstruction),
    ):
        request_id = arms[arm_name]["request_id"]
        body = _payload(presentation)
        expected = intents[request_id]["request_payload_sha256"]
        actual = "sha256:" + hashlib.sha256(body).hexdigest()
        if actual != expected:
            raise ValueError(f"provider payload hash mismatch: {request_id}")
        document = json.loads(body)
        ground_matches.extend(_scan(document, GROUND_KEYS, GROUND_TOKENS))
        fixture_matches.extend(_scan(document, FIXTURE_KEYS, FIXTURE_TOKENS))
        payload_proofs[arm_name] = actual
    expected_unchanged = sorted(
        item.artifact_id
        for item in t0
        if item.artifact_id not in {"dbt-manifest", "dbt-run_results"}
    )
    checks = {
        "t0_equivalent": _inventory(durable_left) == _inventory(durable_right),
        "durable_equals_t0": canonical_json(durable) == canonical_json(frozen_durable),
        "reconstruction_only_expected_changes": changed
        == ["dbt-manifest", "dbt-run_results"]
        and canonical_json(reconstruction) == canonical_json(frozen_reconstruction),
        "unrelated_artifacts_unchanged": unchanged == expected_unchanged
        and set(before) == set(after),
        "same_renderer_schema": durable.get("schema_version") == "rq1-view-v0.4.0"
        and reconstruction.get("schema_version") == "rq1-view-v0.4.0",
        "ground_truth_isolated": not ground_matches,
        "fixture_metadata_isolated": not fixture_matches,
        "deterministic_replay": canonical_json(reconstruction)
        == canonical_json(replay),
        "provenance_preserved": all(
            asdict(left) == asdict(right)
            for left, right in zip(t0, reconstruction_a, strict=True)
            if left.artifact_id not in {"dbt-manifest", "dbt-run_results"}
        ),
    }
    if not all(checks.values()):
        failed = sorted(key for key, passed in checks.items() if not passed)
        raise ValueError(
            f"manipulation verification failed: {event['event_id']}: {failed}"
        )
    return {
        "schema_version": "rq2-cycle-2-manipulation-proof-v1",
        "event_id": event["event_id"],
        "event_manifest_sha256": _load(EVENT_MANIFEST)["manifest_sha256"],
        "valid": True,
        **checks,
        "proof": {
            "t0_source_sha256": _file_sha256(t0_path),
            "tn_source_sha256": _file_sha256(tn_path),
            "durable_presentation_sha256": sha256_bytes(canonical_json(durable)),
            "reconstruction_presentation_sha256": sha256_bytes(
                canonical_json(reconstruction)
            ),
            "changed_artifacts": changed,
            "unchanged_artifacts": unchanged,
            "payload_sha256": payload_proofs,
            "ground_truth_matches": ground_matches,
            "fixture_metadata_matches": fixture_matches,
        },
    }


def default_view_path(run_root: Path) -> Path:
    return run_root.parent / f"{run_root.name}-finalization-input-v1"


def _creation_time(run_root: Path, clock: Callable[[], datetime] | None) -> datetime:
    if clock is not None:
        return clock()
    match = re.fullmatch(r"rq2-primary-(\d{8}T\d{6}Z)", run_root.name)
    if match is None:
        raise ValueError(
            "noncanonical run identity requires an explicit deterministic clock"
        )
    return datetime.strptime(match.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)


def materialize(
    run_root: Path,
    view_root: Path | None = None,
    clock: Callable[[], datetime] | None = None,
) -> Path:
    """Materialize the compatibility view without any inference or result calculation."""
    view_root = view_root or default_view_path(run_root)
    if view_root.exists():
        raise FileExistsError(view_root)
    requests_root = run_root / "requests"
    contract_hash = contract_identity()
    source_hash = strict_tree_hash(requests_root)
    completion = _load(run_root / "PRIMARY_EXECUTION_COMPLETE.json")
    if completion.get("status") != "PASS" or completion.get("requests_completed") != 50:
        raise ValueError("primary execution is not complete")
    manifest_bytes = EVENT_MANIFEST.read_bytes()
    manifest = json.loads(manifest_bytes)
    stage_b = _load(STAGE_B_CONTRACT)
    stage_b_hash = stage_b_identity(stage_b)
    execution_manifest = _load(EXECUTION_MANIFEST)
    order = _load(ORDER)["order"]
    request_index = {
        arm["request_id"]: (event, arm)
        for event in execution_manifest["events"]
        for arm in event["arms"]
    }
    observations = []
    intents: dict[str, dict[str, Any]] = {}
    mappings = []
    returned_models = set()
    for order_item in order:
        ordinal = int(order_item["execution_ordinal"])
        source_root = run_root / "requests" / f"{ordinal:03d}"
        required = (
            source_root / "observation.json",
            source_root / "provider-attempts",
        )
        if any(not path.exists() for path in required):
            raise ValueError(f"missing verdict-gating request artifact: {source_root}")
        observation = _load(source_root / "observation.json")
        attempts = sorted((source_root / "provider-attempts").glob("attempt-*"))
        if len(attempts) != 1:
            raise ValueError(f"ambiguous attempt count: {source_root}")
        attempt = attempts[0]
        intent = _load(attempt / "intent.json")
        response = _load(attempt / "provider-response.json")
        local_completion = _load(attempt / "completion.json")
        request_id = order_item["request_id"]
        if (
            intent["request_id"] != request_id
            or observation["request_id"] != request_id
        ):
            raise ValueError(f"request identity mismatch: {ordinal}")
        if observation["provider_response_id"] != response["provider_response_id"]:
            raise ValueError(f"provider response identity mismatch: {ordinal}")
        if observation["grader_result"] != local_completion["grader_result"]["grade"]:
            raise ValueError(f"persisted grader mismatch: {ordinal}")
        returned_models.add(response["returned_model"])
        intents[request_id] = intent
        observations.append((observation, request_index[request_id], source_root))
    if len(observations) != 50 or len(returned_models) != 1:
        raise ValueError("wrong observation count or ambiguous returned-model identity")
    instrument = _instrument(stage_b, next(iter(returned_models)))
    view_root.mkdir(parents=True)
    (view_root / "EVENT_MANIFEST.json").write_bytes(manifest_bytes)
    _write(view_root / "INSTRUMENT_CONTRACT.json", instrument)
    execution = {
        "schema_version": "rq2-cycle-2-finalizer-execution-v1",
        "event_manifest_sha256": manifest["manifest_sha256"],
        "instrument_contract_sha256": instrument["contract_sha256"],
        "provider": instrument["provider"],
        "requested_model_identifier": instrument["requested_model_identifier"],
        "provider_api_surface": instrument["provider_api_surface"],
        "provider_configuration": instrument["provider_configuration"],
        "execution_complete": True,
        "requests_completed": 50,
        "requests_failed": 0,
        "pricing": {"status": "UNAVAILABLE", "source_id": None},
    }
    _write(view_root / "EXECUTION_RECORD.json", execution)

    def record_sources(target: Path, sources: list[tuple[str, Path]]) -> None:
        for authority, source in sources:
            mappings.append(
                {
                    "source_authority": authority,
                    "source": (
                        str(source.relative_to(run_root))
                        if authority == "primary_run"
                        else str(source.relative_to(ROOT))
                    ),
                    "target": str(target.relative_to(view_root)),
                    "source_sha256": _file_sha256(source),
                    "target_sha256": _file_sha256(target),
                }
            )

    record_sources(view_root / "EVENT_MANIFEST.json", [("repository", EVENT_MANIFEST)])
    record_sources(
        view_root / "INSTRUMENT_CONTRACT.json",
        [("repository", STAGE_B_CONTRACT), ("repository", PRIMARY_IMPLEMENTATION)],
    )
    record_sources(
        view_root / "EXECUTION_RECORD.json",
        [
            ("primary_run", run_root / "PRIMARY_EXECUTION_COMPLETE.json"),
            ("repository", STAGE_B_CONTRACT),
            ("repository", EXECUTION_MANIFEST),
            ("repository", ORDER),
        ],
    )
    for observation, (_, arm), source_root in observations:
        event_id = observation["event_id"]
        arm_name = "durable" if arm["arm"] == "durable_t0" else "reconstruction"
        target = (
            view_root / "observations" / f"{event_id}--{arm_name}" / "completion.json"
        )
        value = {
            **observation,
            "arm": arm_name,
            "grader_version": GRADER_VERSION,
            "hashes": instrument["hashes"],
            "pricing_status": "UNAVAILABLE",
            "provider_cost_usd": None,
            "pricing_source_id": None,
        }
        value["grader_result"].pop("evidence_completeness", None)
        _write(target, value)
        attempt = next((source_root / "provider-attempts").glob("attempt-*"))
        record_sources(
            target,
            [
                ("primary_run", source_root / "observation.json"),
                ("primary_run", attempt / "intent.json"),
                ("primary_run", attempt / "provider-response.json"),
                ("primary_run", attempt / "completion.json"),
                ("repository", EXECUTION_MANIFEST),
                ("repository", STAGE_B_CONTRACT),
            ],
        )
    execution_events = {item["event_id"]: item for item in execution_manifest["events"]}
    for event in manifest["events"]:
        record = verify_manipulation(
            event, execution_events[event["event_id"]], intents
        )
        target = view_root / "manipulations" / f"{event['event_id']}.json"
        _write(target, record)
        execution_event = execution_events[event["event_id"]]
        manipulation_sources = [
            ("repository", EVENT_MANIFEST),
            ("repository", EXECUTION_MANIFEST),
            (
                "repository",
                ROOT / event["t0"]["capture_path"] / "source-artifacts.json",
            ),
            (
                "repository",
                ROOT / event["tn"]["capture_path"] / "source-artifacts.json",
            ),
            (
                "repository",
                ROOT / event["t0"]["capture_path"] / "factual-inventory.json",
            ),
        ]
        for arm in execution_event["arms"]:
            manipulation_sources.append(("repository", ROOT / arm["presentation_path"]))
            order_item = next(
                item for item in order if item["request_id"] == arm["request_id"]
            )
            attempt = next(
                (
                    run_root
                    / "requests"
                    / f"{int(order_item['execution_ordinal']):03d}"
                    / "provider-attempts"
                ).glob("attempt-*")
            )
            manipulation_sources.append(("primary_run", attempt / "intent.json"))
        record_sources(target, manipulation_sources)
    payload_hash = compatibility_payload_hash(view_root)
    projection, adapter_hash = adapter_config_identity(stage_b)
    provenance = {
        "schema_version": "rq2-cycle-2-finalization-view-provenance-v1",
        "primary_run_id": run_root.name,
        "primary_run_root": str(run_root),
        "source_requests_tree_sha256": source_hash,
        "compatibility_payload_hash": payload_hash,
        "adapter_identity": ADAPTER_IDENTITY,
        "adapter_config_sha256": adapter_hash,
        "adapter_config_projection": projection,
        "adapter_implementation_sha256": _file_sha256(Path(__file__)),
        "contract_payload_sha256": contract_hash,
        "source_stage_b_instrument_sha256": stage_b_hash,
        "created_at": _creation_time(run_root, clock).isoformat(),
        "source_to_target": sorted(mappings, key=lambda item: item["target"]),
    }
    _write(view_root / "VIEW_PROVENANCE.json", provenance)
    if strict_tree_hash(requests_root) != source_hash:
        raise RuntimeError("immutable requests tree changed during materialization")
    if compatibility_payload_hash(view_root) != payload_hash:
        raise RuntimeError("compatibility payload changed during materialization")
    return view_root
