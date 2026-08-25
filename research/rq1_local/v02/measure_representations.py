#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).parent


def json_components(value):
    """Partition actual compact JSON bytes into payload, key addressing, and structure."""
    if isinstance(value, dict):
        if not value:
            return 2, 0, 0
        payload = addressing = 0
        structure = 2 + len(value) - 1
        for key, item in value.items():
            addressing += len(json.dumps(key, separators=(",", ":")).encode()) + 1
            item_payload, item_addressing, item_structure = json_components(item)
            payload += item_payload
            addressing += item_addressing
            structure += item_structure
        return payload, addressing, structure
    if isinstance(value, list):
        if not value:
            return 2, 0, 0
        payload = addressing = 0
        structure = 2 + len(value) - 1
        for item in value:
            item_payload, item_addressing, item_structure = json_components(item)
            payload += item_payload
            addressing += item_addressing
            structure += item_structure
        return payload, addressing, structure
    return len(json.dumps(value, separators=(",", ":")).encode()), 0, 0


def main():
    rows = []
    for directory in sorted((ROOT / "qualification-inputs").glob("q-*")):
        conventional = (directory / "conventional.json").read_bytes()
        packet = (directory / "packet.json").read_bytes()
        value = json.loads(packet)
        facts = [fact for group in value["materials"] for fact in group["facts"]]
        conventional_value = json.loads(conventional)
        (
            conventional_payload_bytes,
            conventional_pointer_bytes,
            conventional_structure,
        ) = json_components(conventional_value)
        conventional_state_bytes = len(
            json.dumps(
                {
                    "execution": conventional_value["source_oriented_material"][
                        "evidence"
                    ].get("execution"),
                    "capture_gaps": conventional_value["source_oriented_material"][
                        "capture_gaps"
                    ],
                },
                separators=(",", ":"),
            ).encode()
        )
        pointer_bytes = sum(len(fact["pointer"].encode()) for fact in facts)
        payload_bytes = sum(
            len(json.dumps(fact["value"], separators=(",", ":")).encode())
            for fact in facts
        )
        relationship_bytes = len(
            json.dumps(value["relationships"], separators=(",", ":")).encode()
        )
        provenance_bytes = sum(
            len(
                json.dumps(
                    {
                        key: group[key]
                        for key in ("artifact_ref", "source", "provenance")
                    },
                    separators=(",", ":"),
                ).encode()
            )
            for group in value["materials"]
        )
        packet_state_bytes = len(
            json.dumps(
                {
                    "execution_organization": value["execution_organization"],
                    "capture_state": value["capture_state"],
                },
                separators=(",", ":"),
            ).encode()
        )
        other = (
            len(packet)
            - pointer_bytes
            - payload_bytes
            - relationship_bytes
            - provenance_bytes
            - packet_state_bytes
        )
        rows.append(
            {
                "qualification_id": directory.name,
                "conventional": {
                    "input_bytes": len(conventional),
                    "estimated_tokens_bytes_div_4": round(len(conventional) / 4),
                    "fact_count": len(facts),
                    "artifact_group_count": 6,
                    "relationship_count": 0,
                    "composition_bytes": {
                        "factual_value_and_empty_payload": conventional_payload_bytes,
                        "key_addressing": conventional_pointer_bytes,
                        "provenance": 0,
                        "relationships": 0,
                        "execution_capture_state_subtree_included_bytes": conventional_state_bytes,
                        "structural_json_overhead": conventional_structure + 1,
                    },
                },
                "packet": {
                    "input_bytes": len(packet),
                    "estimated_tokens_bytes_div_4": round(len(packet) / 4),
                    "fact_count": len(facts),
                    "artifact_group_count": len(value["materials"]),
                    "relationship_count": len(value["relationships"]),
                    "composition_bytes": {
                        "fact_payload": payload_bytes,
                        "relative_pointers": pointer_bytes,
                        "provenance_organization": provenance_bytes,
                        "relationships": relationship_bytes,
                        "execution_capture_state": packet_state_bytes,
                        "structural_json_overhead": other,
                    },
                },
                "packet_conventional_byte_ratio": len(packet) / len(conventional),
                "packet_conventional_estimated_token_ratio": len(packet)
                / len(conventional),
            }
        )
    (ROOT / "representation-size-metrics.json").write_text(
        json.dumps(
            {
                "token_estimate": "UTF-8 bytes/4 before provider tokenization; exact llama.cpp counts added after inference",
                "cases": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
