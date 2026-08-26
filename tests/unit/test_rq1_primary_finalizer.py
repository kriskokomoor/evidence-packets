from evidence_packets.rq1.finalize_primary_study import _primary_metrics


def _record(pair: str, condition: str, correct: bool, unsupported: int = 0) -> dict:
    return {
        "pair_id": pair,
        "implementation_id": "impl-001",
        "presentation_condition": condition,
        "scenario_class": "nominal-execution",
        "input_tokens": 100 if condition == "conventional" else 200,
        "output_tokens": 10,
        "latency_seconds": 1.0,
        "retry_count": 0,
        "citation_reference_resolution": {"RESOLVED": 1},
        "grader_result": {
            "correct": correct,
            "alternative_discrimination": 1.0,
            "brier_score": 0.0,
            "justified_abstention": False,
            "evidence_support": 1.0,
            "unsupported_assertions": unsupported,
            "input_bytes": 1000,
        },
    }


def test_primary_metric_is_paired_packet_minus_conventional_with_guardrails():
    records = [
        _record("a", "conventional", False),
        _record("a", "packet", True),
        _record("b", "conventional", True),
        _record("b", "packet", True),
    ]
    result = _primary_metrics(records)
    assert result["primary_outcome"]["packet_minus_conventional_correctness"] == 0.5
    assert result["primary_outcome"]["matched_pair_counts"] == {
        "packet_only_correct": 1,
        "conventional_only_correct": 0,
        "tie": 1,
    }
    assert result["verdict"] == "RC1_PRIMARY_COMPLETE_SUPPORTS_PACKET_ADVANTAGE"


def test_guardrail_blocks_favorable_correctness_difference():
    records = [
        _record("a", "conventional", False),
        _record("a", "packet", True, unsupported=1),
        _record("b", "conventional", True),
        _record("b", "packet", True, unsupported=1),
    ]
    result = _primary_metrics(records)
    assert not result["primary_outcome"]["packet_guardrails_pass"]
    assert result["verdict"] == "RC1_PRIMARY_COMPLETE_NO_DEMONSTRATED_ADVANTAGE"
