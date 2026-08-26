from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .canonical import SourceArtifact
from .collector import CollectionRequest, ScenarioBlindCollector
from .equivalence import verify_equivalence
from .leakage import scan_artifacts
from .presentations import build_conventional, build_packet
from .qualification import (
    DRIVER_VERSION,
    DRIVERS,
    PRIVATE_TOKENS,
    REFERENCE_ROOT,
    QualificationEnvironment,
    _CapturedSource,
    _airflow_run_id,
)

PLAN = Path("research/rq1/study/STUDY_PLAN.json")
RUNS = Path("research/rq1/study/runs")
STUDY_CONTENT_COMMIT = "023afae15e9f52f41d500e393579a7d135c87945"
FREEZE_ATTESTATION_COMMIT = "cd634700866db82d7bd82efd4b3a6a233ed8f4a6"


def _json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, default=lambda item: asdict(item), indent=2, sort_keys=True)
        + "\n"
    )


def _bind_capture(target: Path, plan: dict, started_at: str) -> None:
    artifacts = tuple(
        SourceArtifact(**item)
        for item in json.loads((target / "source-artifacts.json").read_text())
    )
    old_inventory = json.loads((target / "factual-inventory.json").read_text())
    airflow_log = next(item for item in artifacts if item.artifact_id == "airflow-log")
    airflow_state = next(item for item in artifacts if item.artifact_id == "airflow-state")
    airflow_run_id = _airflow_run_id(airflow_log.content)
    invocation_id = next(
        (
            item.content.get("metadata", {}).get("invocation_id")
            for item in artifacts
            if item.artifact_id == "dbt-run_results"
        ),
        None,
    )
    collected_at = old_inventory["collected_at"]
    collector = ScenarioBlindCollector(
        (_CapturedSource(artifacts),),
        lambda: datetime.fromisoformat(collected_at),
    )
    inventory = collector.collect(
        CollectionRequest(
            plan["experiment_run_id"],
            airflow_run_id,
            "transform:1",
            invocation_id,
            "rq1-primary-study",
            airflow_state.content["logical_date"],
            max(item.captured_at for item in artifacts),
        )
    )
    conventional = build_conventional(inventory)
    packet = build_packet(inventory)
    equivalence = verify_equivalence(inventory, conventional, packet)
    leakage = scan_artifacts(
        {"inventory": inventory, "conventional": conventional, "packet": packet},
        PRIVATE_TOKENS[plan["implementation_id"]],
    )
    if not equivalence.valid or not leakage.valid:
        raise ValueError(f"capture validity failure for ordinal {plan['ordinal']}")
    _json(target / "factual-inventory.json", inventory)
    _json(target / "conventional-presentation.json", conventional)
    _json(target / "packet-presentation.json", packet)
    _json(target / "equivalence-report.json", equivalence)
    _json(target / "leakage-scan.json", leakage)
    reproduction = json.loads((target / "reproducibility.json").read_text())
    reproduction.update({
        "watermark": "RQ1 FROZEN STUDY DATA — PRIMARY INFERENCE PENDING",
        "excluded_from_study": False,
        "driver_version": DRIVER_VERSION,
        "experiment_run_id": plan["experiment_run_id"],
        "frozen_plan_run_id": plan["experiment_run_id"],
        "presentation_order": plan["presentation_order"],
        "study_content_commit": STUDY_CONTENT_COMMIT,
        "freeze_attestation_commit": FREEZE_ATTESTATION_COMMIT,
        "dbt_invocation_id": invocation_id,
    })
    _json(target / "reproducibility.json", reproduction)
    _json(target / "trial-status.json", {
        "status": "CAPTURED_PRIMARY_INFERENCE_PENDING",
        "started_at": started_at,
        "captured_at": datetime.now(UTC).isoformat(),
        "plan": plan,
        "study_content_commit": STUDY_CONTENT_COMMIT,
        "freeze_attestation_commit": FREEZE_ATTESTATION_COMMIT,
    })


def complete() -> None:
    plans = json.loads(PLAN.read_text())["plans"]
    drivers = {item.implementation_id: item for item in DRIVERS}
    original_sql = (REFERENCE_ROOT / "models/unit_01.sql").read_bytes()
    original_schema = (REFERENCE_ROOT / "models/schema.yml").read_bytes()
    environment = QualificationEnvironment(Path.cwd(), RUNS)
    environment.setup()
    try:
        for plan in plans:
            target = (
                RUNS
                / plan["implementation_id"]
                / f"run-{plan['repetition'] + 1}"
            )
            required = (
                "factual-inventory.json",
                "equivalence-report.json",
                "conventional-presentation.json",
                "packet-presentation.json",
            )
            if all((target / name).exists() for name in required):
                continue
            if target.exists():
                raise FileExistsError(f"partial capture requires audit: {target}")
            started_at = datetime.now(UTC).isoformat()
            print(f"CAPTURE_START ordinal={plan['ordinal']} pair={plan['experiment_run_id']}", flush=True)
            environment.qualify(
                drivers[plan["implementation_id"]], plan["repetition"]
            )
            _bind_capture(target, plan, started_at)
            print(f"CAPTURE_COMPLETE ordinal={plan['ordinal']} pair={plan['experiment_run_id']}", flush=True)
    finally:
        (REFERENCE_ROOT / "models/unit_01.sql").write_bytes(original_sql)
        (REFERENCE_ROOT / "models/schema.yml").write_bytes(original_schema)


if __name__ == "__main__":
    complete()
