from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evidence_packets.rq2.finalization_compat import (
    STAGE_B_CONTRACT,
    adapter_config_identity,
    compatibility_payload_hash,
    contract_identity,
    stage_b_identity,
)
from evidence_packets.util import canonical_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[3]
AUTHORITATIVE_MANIFEST = ROOT / "research/rq2/freeze_candidate/DBT_EVENT_MANIFEST.json"
AUTHORITATIVE_INSTRUMENT_CONTRACT = (
    ROOT / "research/rq2/freeze_candidate/INSTRUMENT_CONTRACT.json"
)
ARMS = ("durable", "reconstruction")
MATERIAL_THRESHOLD = 0.10


def _fmt_summary(summary: dict[str, float], digits: int = 3) -> str:
    return ", ".join(f"{key} {value:.{digits}f}" for key, value in summary.items())


def _temporal_scope_lines(scope: dict[str, Any] | None) -> list[str]:
    scope = scope or {}
    minimum = float(scope.get("minimum_gap_seconds", 0.0))
    median = float(scope.get("median_gap_seconds", 0.0))
    maximum = float(scope.get("maximum_gap_seconds", 0.0))
    under_180 = int(scope.get("events_under_180_seconds", 0))
    events = int(scope.get("events_total", 0))
    batches = len(scope.get("capture_batches", {}))
    cross_batch = int(scope.get("cross_batch_events", 0))
    return [
        (
            f"- Verified dbt T0-to-Tn timing: minimum {minimum:.3f} seconds; median "
            f"{median:.3f} seconds; maximum {maximum:.3f} seconds "
            f"(~{maximum / 86400:.2f} days); {under_180}/{events} events under 180 "
            f"seconds; {batches} capture batches; {cross_batch} cross-batch event."
        ),
        "- The study primarily tests near-term source-native dbt target replacement.",
        "- It does not establish long-term durability or represent realistic postmortem diagnosis delays generally.",
        "- It does not test retention expiration, log loss, PostgreSQL drift, or external-reference decay.",
        "- Results are limited to one reference stack, simulated reconstruction from captured successors, and the qualified instrument's competence.",
        "- The single SQL event is a bounded case study and is not replicated primary evidence.",
    ]


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _manifest_hash(document: dict[str, Any]) -> str:
    value = dict(document)
    stored = value.pop("manifest_sha256", None)
    computed = sha256_bytes(canonical_json(value))
    if stored != computed:
        raise ValueError("event manifest self-hash mismatch")
    return computed


def _instrument_hash(document: dict[str, Any]) -> str:
    required = {
        "provider",
        "requested_model_identifier",
        "returned_model_version",
        "provider_api_surface",
        "renderer_identity",
        "grader_identity",
        "grader_version",
        "diagnostic_adapter_identity",
        "hashes",
        "provider_configuration",
    }
    missing = sorted(required - document.keys())
    if (
        missing
        or not isinstance(document.get("hashes"), dict)
        or not document.get("hashes")
    ):
        raise ValueError(
            f"instrument contract missing required identity fields: {missing}"
        )
    value = dict(document)
    stored = value.pop("contract_sha256", None)
    computed = sha256_bytes(canonical_json(value))
    if stored != computed:
        raise ValueError("instrument contract self-hash mismatch")
    return computed


def _observation_identity_errors(
    item: dict[str, Any], instrument: dict[str, Any]
) -> list[str]:
    label = f"{item.get('event_id')}/{item.get('arm')}"
    errors = []
    for field in (
        "provider",
        "requested_model_identifier",
        "returned_model_version",
        "provider_api_surface",
        "renderer_identity",
        "grader_identity",
        "grader_version",
        "diagnostic_adapter_identity",
    ):
        if field not in item or item[field] != instrument[field]:
            errors.append(f"instrument identity mismatch ({field}): {label}")
    if item.get("hashes") != instrument["hashes"]:
        errors.append(f"instrument hash mismatch: {label}")
    return errors


def _tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        digest.update(str(path.relative_to(root)).encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _exact_two_sided_binomial(left: int, right: int) -> dict[str, Any]:
    discordant = left + right
    if discordant == 0:
        return {
            "discordant_pairs": 0,
            "two_sided_p_value": 1.0,
            "method": "exact binomial/McNemar",
        }
    tail = sum(math.comb(discordant, k) for k in range(min(left, right) + 1)) / (
        2**discordant
    )
    return {
        "discordant_pairs": discordant,
        "two_sided_p_value": min(1.0, 2 * tail),
        "method": "exact binomial/McNemar",
    }


def _condition(records: list[dict[str, Any]]) -> dict[str, Any]:
    def summary(field: str) -> dict[str, float]:
        values = [float(item[field]) for item in records]
        return {
            "total": sum(values),
            "mean": statistics.mean(values),
            "median": statistics.median(values),
        }

    grades = [item["grader_result"] for item in records]
    pricing_statuses = {item.get("pricing_status") for item in records}
    if len(pricing_statuses) != 1 or pricing_statuses - {"UNAVAILABLE", "ESTIMATED"}:
        raise ValueError("invalid or mixed pricing status")
    pricing_status = next(iter(pricing_statuses))
    if pricing_status == "UNAVAILABLE":
        if any(item.get("provider_cost_usd") is not None for item in records):
            raise ValueError("unavailable pricing must have null provider cost")
        cost = None
    else:
        if any(item.get("provider_cost_usd") is None for item in records):
            raise ValueError("estimated pricing requires provider cost")
        cost = summary("provider_cost_usd")
    return {
        "observations": len(records),
        "correct": sum(bool(item["correct"]) for item in grades),
        "correctness_rate": statistics.mean(bool(item["correct"]) for item in grades),
        "justified_abstention_rate": statistics.mean(
            bool(item["justified_abstention"]) for item in grades
        ),
        "unsupported_assertions_mean": statistics.mean(
            float(item["unsupported_assertions"]) for item in grades
        ),
        "input_tokens": summary("input_tokens"),
        "output_tokens": summary("output_tokens"),
        "latency_seconds": summary("latency_seconds"),
        "pricing_status": pricing_status,
        "provider_cost_usd": cost,
        "retries": sum(int(item["retry_count"]) for item in records),
    }


def analyze(
    manifest: dict[str, Any],
    instrument: dict[str, Any],
    execution: dict[str, Any],
    observations: list[dict[str, Any]],
    manipulations: list[dict[str, Any]],
    sql_case_observations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    manifest_hash = _manifest_hash(manifest)
    instrument_hash = _instrument_hash(instrument)
    event_ids = [item["event_id"] for item in manifest["events"]]
    if manifest.get("selection_rule") != "DBT-NEXT-DISJOINT-v1" or len(
        event_ids
    ) != manifest.get("event_count"):
        errors.append("wrong selection rule or event count")
    captures = [
        item[side]["capture_id"] for item in manifest["events"] for side in ("t0", "tn")
    ]
    if len(captures) != len(set(captures)):
        errors.append("event manifest reuses a capture")
    if execution.get("event_manifest_sha256") != manifest_hash:
        errors.append("execution used a different event manifest")
    if execution.get("instrument_contract_sha256") != instrument_hash:
        errors.append("execution used a different instrument contract")
    if execution.get("provider") != instrument.get("provider"):
        errors.append("execution provider identity mismatch")
    if execution.get("requested_model_identifier") != instrument.get(
        "requested_model_identifier"
    ):
        errors.append("execution requested model identity mismatch")
    if execution.get("provider_api_surface") != instrument.get("provider_api_surface"):
        errors.append("execution provider API surface mismatch")
    if execution.get("provider_configuration") != instrument.get(
        "provider_configuration"
    ):
        errors.append("execution provider configuration mismatch")
    execution_incomplete = (
        not execution.get("execution_complete")
        or execution.get("requests_failed", 0) > 0
    )
    expected = {(event_id, arm) for event_id in event_ids for arm in ARMS}
    actual = [(item.get("event_id"), item.get("arm")) for item in observations]
    counts = Counter(actual)
    if any(value != 1 for value in counts.values()):
        errors.append("duplicate event/arm observation")
    response_ids = [item.get("provider_response_id") for item in observations]
    context_ids = [item.get("context_id") for item in observations]
    if None in response_ids or len(set(response_ids)) != len(response_ids):
        errors.append("missing or duplicate provider response ID")
    if None in context_ids or len(set(context_ids)) != len(context_ids):
        errors.append("missing or duplicate context ID")
    for item in observations:
        errors.extend(_observation_identity_errors(item, instrument))
    if execution_incomplete:
        if errors:
            raise ValueError(
                "BLOCKED_BY_RQ2_PRIMARY_DATA_INVALID: " + "; ".join(errors)
            )
        return {
            "schema_version": "rq2-primary-result-v0.1.0",
            "execution_validation": {
                "valid": False,
                "event_manifest_sha256": manifest_hash,
                "events": len(event_ids),
                "temporal_scope": manifest.get("temporal_scope"),
                "observations_accounted": len(observations),
                "requests_failed": execution.get("requests_failed", 0),
                "reason": "terminal provider/execution failure; no treatment estimate computed",
            },
            "frozen_primary_results": {
                "computed": False,
                "verdict": "RQ2_PRIMARY_INCONCLUSIVE_EXECUTION_FAILURE",
            },
            "secondary_results": {"computed": False},
            "operational_results": {"computed": False},
            "manipulation_results": {"computed": False, "records": []},
            "sql_case_study": {"status": "NOT_INCLUDED", "included_in_primary": False},
            "exploratory_results": {
                "label": "EXPLORATORY — NOT A FROZEN PRIMARY RESULT",
                "results": [],
            },
        }
    if set(actual) != expected or any(value != 1 for value in counts.values()):
        errors.append("missing or duplicate event/arm observation")
    for item in observations:
        if item.get("completion_status") != "COMPLETED":
            errors.append(
                f"incomplete observation: {item.get('event_id')}/{item.get('arm')}"
            )
        if (
            not item.get("structured_output_valid")
            or not item.get("grader_executed")
            or not item.get("resolver_executed")
        ):
            errors.append(
                f"invalid schema/grader/resolver: {item.get('event_id')}/{item.get('arm')}"
            )
        if not item.get("stateless_request") or item.get("tools") != []:
            errors.append(
                f"isolation failure: {item.get('event_id')}/{item.get('arm')}"
            )
    manipulation_by_id = Counter(item.get("event_id") for item in manipulations)
    if set(manipulation_by_id) != set(event_ids) or any(
        value != 1 for value in manipulation_by_id.values()
    ):
        errors.append("missing or duplicate manipulation record")
    required_checks = (
        "t0_equivalent",
        "durable_equals_t0",
        "reconstruction_only_expected_changes",
        "unrelated_artifacts_unchanged",
        "same_renderer_schema",
        "ground_truth_isolated",
        "fixture_metadata_isolated",
        "deterministic_replay",
        "provenance_preserved",
    )
    for item in manipulations:
        if item.get("event_manifest_sha256") != manifest_hash or not item.get("valid"):
            errors.append(f"invalid manipulation record: {item.get('event_id')}")
        if not all(item.get(key) is True for key in required_checks):
            errors.append(f"failed manipulation check: {item.get('event_id')}")
    if execution.get("requests_completed") != len(expected):
        errors.append("execution request counts do not match complete plan")
    if errors:
        raise ValueError("BLOCKED_BY_RQ2_PRIMARY_DATA_INVALID: " + "; ".join(errors))

    by_arm = {
        arm: [item for item in observations if item["arm"] == arm] for arm in ARMS
    }
    condition = {arm: _condition(items) for arm, items in by_arm.items()}
    by_pair = {
        event_id: {
            item["arm"]: item for item in observations if item["event_id"] == event_id
        }
        for event_id in event_ids
    }
    differences = [
        int(by_pair[event_id]["durable"]["grader_result"]["correct"])
        - int(by_pair[event_id]["reconstruction"]["grader_result"]["correct"])
        for event_id in event_ids
    ]
    pair_counts = Counter(differences)
    delta = statistics.mean(differences)
    unsupported_delta = (
        condition["durable"]["unsupported_assertions_mean"]
        - condition["reconstruction"]["unsupported_assertions_mean"]
    )
    abstention_delta = (
        condition["durable"]["justified_abstention_rate"]
        - condition["reconstruction"]["justified_abstention_rate"]
    )
    durable_guardrails = unsupported_delta <= 0.10 and abstention_delta <= 0.10
    reconstruction_guardrails = unsupported_delta >= -0.10 and abstention_delta >= -0.10
    if delta >= MATERIAL_THRESHOLD and durable_guardrails:
        verdict = "RQ2_PRIMARY_COMPLETE_SUPPORTS_DURABLE_CAPTURE_ADVANTAGE"
    elif delta <= -MATERIAL_THRESHOLD and reconstruction_guardrails:
        verdict = "RQ2_PRIMARY_COMPLETE_FAVORS_RECONSTRUCTION"
    else:
        verdict = "RQ2_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"
    exact = _exact_two_sided_binomial(pair_counts[1], pair_counts[-1])
    sql_case = {"status": "NOT_EXECUTED", "included_in_primary": False}
    if sql_case_observations:
        if len(sql_case_observations) != 2 or {
            item.get("arm") for item in sql_case_observations
        } != set(ARMS):
            raise ValueError(
                "BLOCKED_BY_RQ2_PRIMARY_DATA_INVALID: malformed SQL case study"
            )
        sql_case = {
            "status": "COMPLETE",
            "included_in_primary": False,
            "event_count": 1,
            "durable_correct": next(
                item for item in sql_case_observations if item["arm"] == "durable"
            )["grader_result"]["correct"],
            "reconstruction_correct": next(
                item
                for item in sql_case_observations
                if item["arm"] == "reconstruction"
            )["grader_result"]["correct"],
            "interpretation": "BOUNDED_DESCRIPTIVE_CASE_NOT_REPLICATED_PRIMARY_EVIDENCE",
        }
    return {
        "schema_version": "rq2-primary-result-v0.1.0",
        "execution_validation": {
            "valid": True,
            "event_manifest_sha256": manifest_hash,
            "instrument_contract_sha256": instrument_hash,
            "events": len(event_ids),
            "temporal_scope": manifest.get("temporal_scope"),
            "observations": len(observations),
            "complete_pairs": len(event_ids),
            "failed_requests": 0,
            "retries": sum(item["retry_count"] for item in observations),
            "unique_provider_response_ids": len(set(response_ids)),
            "unique_context_ids": len(set(context_ids)),
            "manipulation_checks_passed": len(manipulations),
            "capture_reuse": False,
        },
        "frozen_primary_results": {
            "definition": "mean paired event-level durable correctness minus reconstruction correctness",
            "condition_results": condition,
            "durable_minus_reconstruction_correctness": delta,
            "paired_differences": differences,
            "matched_pair_counts": {
                "durable_only_correct": pair_counts[1],
                "reconstruction_only_correct": pair_counts[-1],
                "tie": pair_counts[0],
            },
            "unsupported_assertions_durable_minus_reconstruction": unsupported_delta,
            "justified_abstention_durable_minus_reconstruction": abstention_delta,
            "material_threshold_absolute": MATERIAL_THRESHOLD,
            "durable_guardrails_pass": durable_guardrails,
            "reconstruction_guardrails_pass": reconstruction_guardrails,
            "exact_paired_test": exact,
            "exact_test_is_verdict_gate": False,
            "verdict": verdict,
        },
        "secondary_results": {
            "replacement_verification": {
                "events_verified": len(manipulations),
                "all_valid": all(item["valid"] for item in manipulations),
            },
            "justified_abstention": {
                arm: condition[arm]["justified_abstention_rate"] for arm in ARMS
            },
            "unsupported_assertions": {
                arm: condition[arm]["unsupported_assertions_mean"] for arm in ARMS
            },
        },
        "operational_results": {
            **{
                arm: {
                    key: condition[arm][key]
                    for key in (
                        "input_tokens",
                        "output_tokens",
                        "latency_seconds",
                        "provider_cost_usd",
                        "retries",
                    )
                }
                for arm in ARMS
            },
            "provider_failures": execution.get("requests_failed", 0),
            "pricing": execution.get("pricing"),
            "pricing_status": execution.get("pricing", {}).get("status"),
            "total_provider_cost_usd": (
                None
                if any(condition[arm]["provider_cost_usd"] is None for arm in ARMS)
                else sum(condition[arm]["provider_cost_usd"]["total"] for arm in ARMS)
            ),
        },
        "manipulation_results": {"computed": True, "records": manipulations},
        "sql_case_study": sql_case,
        "exploratory_results": {
            "label": "EXPLORATORY — NOT A FROZEN PRIMARY RESULT",
            "results": [],
        },
    }


def _markdown(result: dict[str, Any]) -> str:
    primary = result["frozen_primary_results"]
    validation = result["execution_validation"]
    temporal_lines = _temporal_scope_lines(validation.get("temporal_scope"))
    if primary.get("computed") is False:
        return "\n".join(
            [
                "# RQ2 dbt replacement primary result",
                "",
                "## Execution validity and completeness",
                "",
                "Validity: **INCONCLUSIVE — EXECUTION FAILURE**. No treatment estimate was computed.",
                f"Accounted observations: {validation['observations_accounted']}; failed requests: {validation['requests_failed']}.",
                "",
                "## Manipulation checks",
                "",
                "Not completed because execution was incomplete; no pair was dropped.",
                "",
                "## Frozen primary result",
                "",
                "Not computed because execution was incomplete.",
                "",
                "## Paired and matched outcome summary",
                "",
                "Not computed.",
                "",
                "## Secondary outcomes",
                "",
                "Not computed.",
                "",
                "## Operational results",
                "",
                "Not computed for an incomplete execution.",
                "",
                "## Statistical descriptive exact-test result",
                "",
                "Not computed; the exact test is descriptive and is never a verdict gate.",
                "",
                "## Bounded SQL case-study result",
                "",
                f"Status: {result['sql_case_study']['status']}; never pooled into the primary estimate.",
                "",
                "## Limitations and scope",
                "",
                *temporal_lines,
                "",
                "## Exploratory findings",
                "",
                f"{result['exploratory_results']['label']}: none reported.",
                "",
                "## Integrity, immutability, and provenance",
                "",
                "No treatment estimate was computed; provenance and observation-tree hashes remain available in JSON.",
                "",
                "## Final frozen verdict",
                "",
                f"Final verdict: `{primary['verdict']}`",
                "",
            ]
        )
    conditions = primary["condition_results"]
    operational = result["operational_results"]
    counts = primary["matched_pair_counts"]
    pricing = operational.get("pricing")
    pricing_text = (
        json.dumps(pricing, sort_keys=True) if pricing is not None else "not recorded"
    )
    total_cost = operational["total_provider_cost_usd"]
    total_cost_text = f"{total_cost:.4f}" if total_cost is not None else "UNAVAILABLE"
    provenance = result.get("provenance", {})
    observation_tree = result.get("observation_tree", {})
    return "\n".join(
        [
            "# RQ2 dbt replacement primary result",
            "",
            "## Execution validity and completeness",
            "",
            (
                f"Validity: **PASS** — {validation['complete_pairs']} matched pairs, {validation['observations']} observations, "
                f"{validation['failed_requests']} failures, {validation['retries']} retries; response/context IDs unique; "
                "requests stateless and isolated."
            ),
            "",
            "## Manipulation checks",
            "",
            (
                f"All {validation['manipulation_checks_passed']} per-pair manipulation records passed; their T0/durable/reconstruction "
                "hashes, changed/unchanged artifacts, deterministic-replay results, and common renderer/schema checks are preserved in JSON."
            ),
            "",
            "## Frozen primary result",
            "",
            "| Arm | Correct | Rate | Mean unsupported assertions | Justified abstention |",
            "|---|---:|---:|---:|---:|",
            f"| durable | {conditions['durable']['correct']}/{conditions['durable']['observations']} | {conditions['durable']['correctness_rate']:.3f} | {conditions['durable']['unsupported_assertions_mean']:.3f} | {conditions['durable']['justified_abstention_rate']:.3f} |",
            f"| reconstruction | {conditions['reconstruction']['correct']}/{conditions['reconstruction']['observations']} | {conditions['reconstruction']['correctness_rate']:.3f} | {conditions['reconstruction']['unsupported_assertions_mean']:.3f} | {conditions['reconstruction']['justified_abstention_rate']:.3f} |",
            "",
            f"Durable-minus-reconstruction correctness: **{primary['durable_minus_reconstruction_correctness']:.3f}**.",
            (
                f"Materiality threshold: {primary['material_threshold_absolute']:.3f}; decisions use unrounded values. "
                f"Durable guardrail: {primary['durable_guardrails_pass']}; reconstruction guardrail: {primary['reconstruction_guardrails_pass']}."
            ),
            "",
            "## Paired and matched outcome summary",
            "",
            (
                f"Durable-only correct: {counts['durable_only_correct']}; reconstruction-only correct: "
                f"{counts['reconstruction_only_correct']}; ties: {counts['tie']}."
            ),
            f"Paired correctness differences: `{json.dumps(primary['paired_differences'])}`.",
            "",
            "## Secondary outcomes",
            "",
            (
                f"Replacement verification — {result['secondary_results']['replacement_verification']['events_verified']} events; "
                f"all valid: {result['secondary_results']['replacement_verification']['all_valid']}."
            ),
            (
                f"Justified abstention — durable {result['secondary_results']['justified_abstention']['durable']:.3f}; "
                f"reconstruction {result['secondary_results']['justified_abstention']['reconstruction']:.3f}; paired difference "
                f"{primary['justified_abstention_durable_minus_reconstruction']:.3f}."
            ),
            (
                f"Unsupported assertions — durable {result['secondary_results']['unsupported_assertions']['durable']:.3f}; "
                f"reconstruction {result['secondary_results']['unsupported_assertions']['reconstruction']:.3f}; paired difference "
                f"{primary['unsupported_assertions_durable_minus_reconstruction']:.3f}."
            ),
            "",
            "## Operational results",
            "",
            (
                f"Durable input tokens: {_fmt_summary(operational['durable']['input_tokens'])}; output tokens: "
                f"{_fmt_summary(operational['durable']['output_tokens'])}; latency seconds: {_fmt_summary(operational['durable']['latency_seconds'])}; "
                f"retries {operational['durable']['retries']}; cost USD "
                f"{_fmt_summary(operational['durable']['provider_cost_usd'], 4) if operational['durable']['provider_cost_usd'] else 'UNAVAILABLE'}."
            ),
            (
                f"Reconstruction input tokens: {_fmt_summary(operational['reconstruction']['input_tokens'])}; output tokens: "
                f"{_fmt_summary(operational['reconstruction']['output_tokens'])}; latency seconds: {_fmt_summary(operational['reconstruction']['latency_seconds'])}; "
                f"retries {operational['reconstruction']['retries']}; cost USD "
                f"{_fmt_summary(operational['reconstruction']['provider_cost_usd'], 4) if operational['reconstruction']['provider_cost_usd'] else 'UNAVAILABLE'}."
            ),
            (
                f"Provider failures: {operational['provider_failures']}; total provider cost USD: "
                f"{total_cost_text}; "
                f"pricing metadata: `{pricing_text}`. Pricing is operational metadata and is not a scientific verdict gate."
            ),
            "",
            "## Statistical descriptive exact-test result",
            "",
            (
                f"{primary['exact_paired_test']['method']}: {primary['exact_paired_test']['discordant_pairs']} discordant pairs; "
                f"two-sided p-value {primary['exact_paired_test']['two_sided_p_value']:.6f}. Descriptive only; not a verdict gate."
            ),
            "",
            "## Bounded SQL case-study result",
            "",
            f"Status: {result['sql_case_study']['status']}; never pooled into the primary estimate.",
            "",
            "## Limitations and scope",
            "",
            *temporal_lines,
            "",
            "## Exploratory findings",
            "",
            f"{result['exploratory_results']['label']}: none reported.",
            "",
            "## Integrity, immutability, and provenance",
            "",
            (
                f"Finalizer: `{provenance.get('finalizer', 'not recorded')}`; event manifest: "
                f"`{validation['event_manifest_sha256']}`; instrument contract: `{validation['instrument_contract_sha256']}`."
            ),
            (
                f"Observation tree before: `{observation_tree.get('before_sha256', 'pending')}`; after: "
                f"`{observation_tree.get('after_sha256', 'pending')}`; unchanged: {observation_tree.get('unchanged', 'pending')}."
            ),
            "",
            "## Final frozen verdict",
            "",
            f"Final verdict: `{primary['verdict']}`",
            "",
        ]
    )


def finalize(
    run: Path,
    authoritative_manifest: Path = AUTHORITATIVE_MANIFEST,
    authoritative_instrument: Path | None = None,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    observations_root = run / "observations"
    before = _tree_hash(observations_root)
    manifest = _load(run / "EVENT_MANIFEST.json")
    authoritative = _load(authoritative_manifest)
    if manifest != authoritative:
        raise ValueError(
            "BLOCKED_BY_RQ2_STUDY_DRIFT: event manifest differs from authoritative manifest"
        )
    provenance = _load(run / "VIEW_PROVENANCE.json")
    expected_contract = contract_identity()
    if provenance.get("contract_payload_sha256") != expected_contract:
        raise ValueError("BLOCKED_BY_RQ2_STUDY_DRIFT: contract identity mismatch")
    stage_b = _load(STAGE_B_CONTRACT)
    expected_stage_b = stage_b_identity(stage_b)
    if provenance.get("source_stage_b_instrument_sha256") != expected_stage_b:
        raise ValueError("BLOCKED_BY_RQ2_STUDY_DRIFT: Stage-B identity mismatch")
    if compatibility_payload_hash(run) != provenance.get("compatibility_payload_hash"):
        raise ValueError(
            "BLOCKED_BY_RQ2_STUDY_DRIFT: compatibility payload hash mismatch"
        )
    instrument = _load(run / "INSTRUMENT_CONTRACT.json")
    projection, projection_hash = adapter_config_identity(stage_b)
    if (
        instrument.get("source_stage_b_instrument_contract_sha256") != expected_stage_b
        or instrument.get("diagnostic_adapter_config") != projection
        or instrument.get("hashes", {}).get("diagnostic_adapter_config")
        != projection_hash
    ):
        raise ValueError(
            "BLOCKED_BY_RQ2_STUDY_DRIFT: diagnostic adapter configuration mismatch"
        )
    if authoritative_instrument is not None:
        authoritative_instrument_document = _load(authoritative_instrument)
        if instrument != authoritative_instrument_document:
            raise ValueError(
                "BLOCKED_BY_RQ2_STUDY_DRIFT: instrument contract differs from authoritative contract"
            )
    observations = [
        _load(path) for path in sorted(observations_root.glob("*/completion.json"))
    ]
    manipulations = [
        _load(path) for path in sorted((run / "manipulations").glob("*.json"))
    ]
    sql_root = run / "sql-case-study"
    sql_records = (
        [_load(path) for path in sorted(sql_root.glob("*/completion.json"))]
        if sql_root.exists()
        else []
    )
    result = analyze(
        manifest,
        instrument,
        _load(run / "EXECUTION_RECORD.json"),
        observations,
        manipulations,
        sql_records,
    )
    result["provenance"] = {
        "finalized_at": (clock or (lambda: datetime.now(UTC)))().isoformat(),
        "primary_execution_path": str(run.resolve()),
        "finalizer": "evidence_packets.rq2.finalize_primary:v0.1.0",
        "event_manifest_path": str(authoritative_manifest.resolve()),
        "instrument_contract_path": str((run / "INSTRUMENT_CONTRACT.json").resolve()),
        "compatibility_payload_sha256": provenance["compatibility_payload_hash"],
    }
    result["observation_tree"] = {
        "before_sha256": before,
        "after_sha256": None,
        "unchanged": None,
    }
    after = _tree_hash(observations_root)
    result["observation_tree"].update(
        {"after_sha256": after, "unchanged": before == after}
    )
    if before != after:
        raise RuntimeError("primary observations changed during finalization")
    output = run / "results"
    output.mkdir(exist_ok=False)
    (output / "RQ2_PRIMARY_RESULT.md").write_text(_markdown(result))
    (output / "RQ2_PRIMARY_RESULT.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    print(json.dumps(finalize(args.run), indent=2, sort_keys=True))
