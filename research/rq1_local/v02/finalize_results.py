#!/usr/bin/env python3
"""Create post-inference summaries without changing frozen qualification components."""

import json
from pathlib import Path

ROOT = Path(__file__).parent


def main():
    results = json.loads(
        (ROOT / "qualification-results/qualification-results.json").read_text()
    )
    sizes = json.loads((ROOT / "representation-size-metrics.json").read_text())
    by_id = {c["qualification_id"]: c for c in results["cases"]}
    grader = []
    for row in sizes["cases"]:
        case = by_id[row["qualification_id"]]
        runs = {x["treatment"]: x for x in case["treatments"]}
        for treatment in ("conventional", "packet"):
            row[treatment]["exact_llama_cpp_input_tokens"] = runs[treatment][
                "input_tokens"
            ]
        row["packet_conventional_exact_token_ratio"] = (
            runs["packet"]["input_tokens"] / runs["conventional"]["input_tokens"]
        )
        grader.append(
            {
                "qualification_id": case["qualification_id"],
                "expected": {
                    "execution_outcome": case["truth"]["execution_outcome"],
                    "root_cause": case["truth"]["root_cause"],
                },
                "treatments": [
                    {
                        k: t[k]
                        for k in (
                            "treatment",
                            "schema_valid",
                            "execution_outcome_correct",
                            "root_cause_correct",
                            "contract_correct",
                            "grounded",
                            "repair_attempts",
                            "timeout",
                            "fresh_context",
                        )
                    }
                    for t in case["treatments"]
                ],
            }
        )
    sizes["token_estimate"] = (
        "UTF-8 bytes/4 retained as estimate; exact llama.cpp counts recorded after the one frozen run"
    )
    (ROOT / "representation-size-metrics.json").write_text(
        json.dumps(sizes, indent=2) + "\n"
    )
    (ROOT / "grader-results.json").write_text(
        json.dumps(
            {
                "grader_version": "rq1-local-grader-v0.2",
                "free_text_used_for_correctness": False,
                "cases": grader,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
