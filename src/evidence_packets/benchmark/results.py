from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from ..domain.packet import EVIDENCE_PACKET_SCHEMA_VERSION
from .models import BENCHMARK_VERSION, CompletenessEvaluation, ScenarioDefinition


def _git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() or None


def result_document(
    scenario: ScenarioDefinition, evaluation: CompletenessEvaluation, level: str
) -> dict:
    value = asdict(evaluation)
    value["diagnostic_answerability"] = evaluation.diagnostic_answerability.value
    value["evaluation_timestamp"] = evaluation.evaluation_timestamp.isoformat()
    value.update(
        {
            "benchmark_version": BENCHMARK_VERSION,
            "confidence_level": level,
            "evidence_packet_schema_version": EVIDENCE_PACKET_SCHEMA_VERSION,
            "reproducibility": {
                "application_git_commit": _git_commit(),
                "configuration_hash": hashlib.sha256(
                    json.dumps(scenario.to_dict(), sort_keys=True).encode()
                ).hexdigest(),
                "environment_identifier": platform.system().lower(),
                "python_version": platform.python_version(),
                "random_seed": None,
                "limitation": None
                if level in {"A", "B"}
                else "Requires explicitly configured local services",
            },
        }
    )
    return value


def aggregate(documents: Iterable[dict]) -> dict:
    docs = list(documents)
    answers = Counter(x["diagnostic_answerability"] for x in docs)
    missing = Counter(
        f["expectation_id"] for x in docs for f in x["missing_required_evidence"]
    )
    by_level: dict[str, list[float]] = {}
    for item in docs:
        by_level.setdefault(item["confidence_level"], []).append(
            item["completeness_score"]
        )
    by_source = Counter()
    source_totals = Counter()
    for item in docs:
        # expectation ids are scenario stable; source is recorded by failures when absent.
        for failure in item["missing_required_evidence"]:
            by_source[failure["expectation_id"].split(":")[-1]] += 1
        source_totals["all-required"] += item["required_expected_count"]
    return {
        "benchmark_version": BENCHMARK_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "scenarios_executed": len(docs),
        "scenarios_passed": answers["ANSWERABLE"],
        "average_required_evidence_completeness": round(
            sum(x["completeness_score"] for x in docs) / len(docs), 6
        )
        if docs
        else None,
        "completeness_by_scenario": {
            x["scenario_id"]: x["completeness_score"] for x in docs
        },
        "completeness_by_evidence_source": {
            "all-required": round(
                sum(x["required_observed_count"] for x in docs)
                / source_totals["all-required"],
                6,
            )
            if source_totals["all-required"]
            else None
        },
        "missing_evidence_frequency": dict(sorted(missing.items())),
        "provenance_failures": sum(len(x["provenance_failures"]) for x in docs),
        "integrity_failures": sum(len(x["integrity_failures"]) for x in docs),
        "correlation_failures": sum(len(x["correlation_failures"]) for x in docs),
        "answerability_distribution": dict(sorted(answers.items())),
        "level_comparison": {
            k: round(sum(v) / len(v), 6) for k, v in sorted(by_level.items())
        },
    }


def render_markdown(report: dict) -> str:
    rows = "\n".join(
        f"| {sid} | {score:.3f} |"
        for sid, score in sorted(report["completeness_by_scenario"].items())
    )
    return (
        f"# Evidence Packet Benchmark {report['benchmark_version']}\n\n"
        f"Scenarios executed: {report['scenarios_executed']}  \nScenarios answerable: {report['scenarios_passed']}  \n"
        f"Mean required-evidence completeness: {report['average_required_evidence_completeness']}\n\n"
        "| Scenario | Required completeness |\n|---|---:|\n" + rows + "\n\n"
        f"Answerability: `{json.dumps(report['answerability_distribution'], sort_keys=True)}`\n\n"
        f"Failure totals — provenance: {report['provenance_failures']}; integrity: {report['integrity_failures']}; correlation: {report['correlation_failures']}.\n"
    )


def write_results(documents: list[dict], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path, report_path = (
        output_dir / "benchmark-results.json",
        output_dir / "benchmark-report.md",
    )
    report = aggregate(documents)
    results_path.write_text(
        json.dumps({"runs": documents, "aggregate": report}, indent=2, sort_keys=True)
        + "\n"
    )
    report_path.write_text(render_markdown(report))
    return results_path, report_path
