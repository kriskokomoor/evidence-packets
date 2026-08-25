#!/usr/bin/env python3
"""Adjudicate retained outputs and create concise reproducible summary metrics."""

import json
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).parent


def main():
    path = ROOT / "qualification-results/qualification-results.json"
    data = json.loads(path.read_text())
    for case in data["cases"]:
        truth = case["intended_condition"]
        for result in case["treatments"]:
            label = json.loads(result["raw_output"])["classification"].lower()
            if truth == "nominal/no-known-defect":
                result["diagnostic_correct"] = "success" in label or "nominal" in label
            elif truth == "dbt SQL/execution failure":
                result["diagnostic_correct"] = (
                    "sql" in label or "syntax" in label
                ) and ("failure" in label or "error" in label)
            else:
                result["diagnostic_correct"] = "relation" in label and any(
                    term in label for term in ("missing", "absent", "does not exist")
                )
    runs = [t for c in data["cases"] for t in c["treatments"]]
    correct_cases = sum(
        all(t["diagnostic_correct"] for t in c["treatments"]) for c in data["cases"]
    )
    valid_cases = sum(
        all(t["schema_valid"] for t in c["treatments"]) for c in data["cases"]
    )
    grounded_cases = sum(
        all(t["grounding_matches"] >= 1 for t in c["treatments"]) for c in data["cases"]
    )
    samples = data["resources"].pop("samples")
    activity = [
        b["pswpin"] > a["pswpin"] or b["pswpout"] > a["pswpout"]
        for a, b in pairwise(samples)
    ]
    longest = current = 0
    for active in activity:
        current = current + 1 if active else 0
        longest = max(longest, current)
    data["resources"].update(
        {
            "sample_count": len(samples),
            "sample_duration_seconds": samples[-1]["t"] - samples[0]["t"],
            "paging_active_interval_fraction": sum(activity) / len(activity),
            "longest_consecutive_paging_seconds": longest,
            "sustained_swap_io_observed": longest >= 60,
            "peak_process_rss_bytes": None,
            "peak_process_rss_measurement_status": "not_recorded; system RAM peak retained; telemetry defect blocks a complete RSS claim",
        }
    )
    data["qualification"] = {
        "correct_cases_both_treatments": correct_cases,
        "schema_valid_cases_both_treatments": valid_cases,
        "schema_valid_outputs": sum(t["schema_valid"] for t in runs),
        "grounded_cases_both_treatments": grounded_cases,
        "mean_wall_seconds": sum(t["wall_seconds"] for t in runs) / len(runs),
        "mean_conventional_input_tokens": sum(
            c["treatments"][0]["input_tokens"] for c in data["cases"]
        )
        / 3,
        "mean_packet_input_tokens": sum(
            c["treatments"][1]["input_tokens"] for c in data["cases"]
        )
        / 3,
        "max_input_tokens": max(t["input_tokens"] for t in runs),
        "projected_60_pair_seconds": 60 * sum(t["wall_seconds"] for t in runs) / 3,
        "qualified": False,
        "blocking_reasons": [
            "missing-relation case classified as generic dbt SQL/execution failure in both treatments (correctness 2/3)",
            "peak process RSS was not captured; system-wide RAM telemetry cannot substitute for RSS",
        ],
    }
    path.write_text(json.dumps(data, indent=2) + "\n")
    summary = {
        "designation": data["designation"],
        "qualification": data["qualification"],
        "resources": data["resources"],
        "external_paid_calls": 0,
        "local_rq1_study_trials": 0,
    }
    (ROOT / "metrics/qualification-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
