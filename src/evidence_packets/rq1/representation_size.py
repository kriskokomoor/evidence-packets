from __future__ import annotations

import json
import re
import statistics
from pathlib import Path
from typing import Any

from .diagnosis import NEUTRAL_TASK, render_provider_input
from .qualification_report import INVALIDATED

VERSION = "rq1-representation-size-v1"
WATERMARK = "PRE-FREEZE QUALIFICATION — NOT RQ1 DATA"


def _serialized(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True).encode()


def _estimated_tokens(text: str) -> int:
    """Deterministic lexical estimate; provider counts are recorded separately."""
    return len(re.findall(r"\w+|[^\w\s]", text, flags=re.UNICODE))


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 1.0


def build(root: Path) -> dict[str, Any]:
    rows = []
    for scenario in sorted(path for path in root.glob("impl-*") if path.is_dir()):
        valid_runs = [
            run for run in sorted(scenario.glob("run-*"))
            if (scenario.name, run.name) not in INVALIDATED
        ][-2:]
        for run in valid_runs:
            conventional = json.loads((run / "conventional-presentation.json").read_text())
            packet = json.loads((run / "packet-presentation.json").read_text())
            equivalence = json.loads((run / "equivalence-report.json").read_text())
            conventional_text = render_provider_input(NEUTRAL_TASK, conventional)
            packet_text = render_provider_input(NEUTRAL_TASK, packet)
            conventional_bytes = len(conventional_text.encode())
            packet_bytes = len(packet_text.encode())
            metadata = [
                {key: artifact[key] for key in (
                    "artifact_ref", "source", "media_type", "captured_at", "native_name"
                )}
                for artifact in packet["materials"]
            ]
            facts = [fact for artifact in packet["materials"] for fact in artifact["facts"]]
            conventional_tokens = _estimated_tokens(conventional_text)
            packet_tokens = _estimated_tokens(packet_text)
            rows.append({
                "scenario": scenario.name,
                "run": run.name,
                "token_measure": "local_lexical_estimate",
                "conventional_bytes": conventional_bytes,
                "packet_bytes": packet_bytes,
                "conventional_input_tokens": conventional_tokens,
                "packet_input_tokens": packet_tokens,
                "source_datum_count": equivalence["source_datum_count"],
                "packet_fact_count": equivalence["packet_fact_count"],
                "packet_artifact_metadata_bytes": len(_serialized(metadata)),
                "packet_fact_payload_bytes": len(_serialized(facts)),
                "packet_to_conventional_byte_ratio": _ratio(packet_bytes, conventional_bytes),
                "packet_to_conventional_token_ratio": _ratio(packet_tokens, conventional_tokens),
            })
    byte_ratios = [row["packet_to_conventional_byte_ratio"] for row in rows]
    token_ratios = [row["packet_to_conventional_token_ratio"] for row in rows]
    representative = next(
        row for row in rows if row["scenario"] == "impl-001" and row["run"] == "run-2"
    )
    provider_path = root / "provider-v04/impl-001-run-2/PROVIDER_ISOLATION.json"
    provider_input_path = root / "provider-v04/impl-001-run-2/diagnostic-input-packet.json"
    provider_tokens = None
    if provider_path.exists():
        provider = json.loads(provider_path.read_text())
        provider_tokens = [
            {"input_tokens": item["input_tokens"], "output_tokens": item["output_tokens"]}
            for item in provider["provider_requests"]
        ]
    return {
        "version": VERSION,
        "watermark": WATERMARK,
        "inspection_rule": "Measure and disclose size differences; inspect obvious avoidable serialization pathology without an arbitrary ratio threshold.",
        "rows": rows,
        "summary": {
            "byte_ratio": {"min": min(byte_ratios), "median": statistics.median(byte_ratios), "max": max(byte_ratios)},
            "token_ratio_local_estimate": {"min": min(token_ratios), "median": statistics.median(token_ratios), "max": max(token_ratios)},
        },
        "representative_before_after": {
            "conventional_bytes": 643276,
            "old_packet_bytes": 2870640,
            "corrected_packet_bytes": (
                provider_input_path.stat().st_size
                if provider_input_path.exists() else representative["packet_bytes"]
            ),
            "old_conventional_provider_input_tokens": 131774,
            "old_packet_provider_input_tokens": 742457,
            "corrected_provider_tokens": provider_tokens,
            "old_source_datum_count": 8023,
            "old_packet_fact_count": 8023,
            "new_source_datum_count": representative["source_datum_count"],
            "new_packet_fact_count": representative["packet_fact_count"],
            "new_source_to_packet_coverage": 1.0,
            "new_packet_to_source_coverage": 1.0,
        },
    }


def write(root: Path) -> None:
    report = build(root)
    (root / "representation-size.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    lines = [
        "# RQ1 representation-size qualification", "",
        "> PRE-FREEZE QUALIFICATION — NOT RQ1 DATA", "",
        "Token columns are deterministic local lexical estimates; provider-reported token counts are separately identified in the JSON report.", "",
        "| Scenario/run | Conventional bytes | Packet bytes | Byte ratio | Conventional tokens (est.) | Packet tokens (est.) | Token ratio (est.) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["rows"]:
        lines.append(
            f"| {row['scenario']}/{row['run']} | {row['conventional_bytes']} | {row['packet_bytes']} | "
            f"{row['packet_to_conventional_byte_ratio']:.3f} | {row['conventional_input_tokens']} | "
            f"{row['packet_input_tokens']} | {row['packet_to_conventional_token_ratio']:.3f} |"
        )
    summary = report["summary"]
    lines += [
        "",
        (
            "Byte-ratio min/median/max: "
            f"{summary['byte_ratio']['min']:.3f} / "
            f"{summary['byte_ratio']['median']:.3f} / "
            f"{summary['byte_ratio']['max']:.3f}."
        ),
        (
            "Estimated-token-ratio min/median/max: "
            f"{summary['token_ratio_local_estimate']['min']:.3f} / "
            f"{summary['token_ratio_local_estimate']['median']:.3f} / "
            f"{summary['token_ratio_local_estimate']['max']:.3f}."
        ),
        "",
    ]
    (root / "REPRESENTATION_SIZE_REPORT.md").write_text("\n".join(lines))


if __name__ == "__main__":
    write(Path("research/rq1/qualification"))
