#!/usr/bin/env python3
"""Reproducible historical-size and bounded-presentation measurements."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).parent


def size(value):
    n = len((json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode())
    return {"bytes": n, "approx_tokens_bytes_div_4": round(n / 4)}


def main():
    historical = (
        ROOT / "research/rq1/qualification/impl-001/run-2/source-artifacts.json"
    )
    artifacts = json.loads(historical.read_text())
    rows = []
    total = sum(size(a["content"])["bytes"] for a in artifacts)
    for a in artifacts:
        s = size(a["content"])
        rows.append(
            {
                "source": a["source"],
                "artifact": a["native_name"],
                **s,
                "percent": round(100 * s["bytes"] / total, 2),
                "run_specific": a["native_name"] != "manifest.json",
            }
        )
    measurements = []
    old_root = ROOT / "research/rq1_local/model_qualification/qualification-cases"
    for case in ("case-01", "case-02", "case-03"):
        old = json.loads((old_root / f"{case}.json").read_text())
        for treatment in ("conventional", "packet"):
            new = json.loads(
                (HERE / "qualification" / case / f"{treatment}.json").read_text()
            )
            old_s = size(old)
            new_s = size(new)
            measurements.append(
                {
                    "case_id": case,
                    "treatment": treatment,
                    "prior_qualification": old_s,
                    "new_bounded": new_s,
                    "absolute_byte_reduction": old_s["bytes"] - new_s["bytes"],
                    "percent_byte_reduction": round(
                        100 * (old_s["bytes"] - new_s["bytes"]) / old_s["bytes"], 2
                    ),
                }
            )
    out = {
        "token_estimation": "UTF-8 bytes / 4; qualification runner records exact llama.cpp tokens",
        "historical_example": str(historical.relative_to(ROOT)),
        "historical_source_breakdown": rows,
        "historical_materialized_total_bytes": total,
        "qualification_presentations": measurements,
    }
    (HERE / "metrics" / "size-analysis.json").parent.mkdir(exist_ok=True)
    (HERE / "metrics" / "size-analysis.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
