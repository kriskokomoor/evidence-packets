from pathlib import Path

from evidence_packets.builder import _selection_expression


def test_selection_expression_normalizes_dbt_selector_list() -> None:
    assert _selection_expression(["adsb"]) == "adsb"
    assert _selection_expression(["tag:daily", "path:models/marts"]) == (
        "tag:daily path:models/marts"
    )


def test_selection_expression_preserves_older_artifact_values() -> None:
    assert _selection_expression("adsb") == "adsb"
    assert _selection_expression(None) is None


def test_placeholder() -> None:
    assert Path(".").exists()
