import pytest

from evidence_packets.builder import _overall_status


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        (["success"], "success"),
        (["pass"], "success"),
        (["warn"], "warning"),
        (["error"], "error"),
        (["skipped"], "success"),
        (["mystery"], "unknown"),
    ],
)
def test_status_vocabulary(statuses: list[str], expected: str) -> None:
    assert _overall_status(statuses) == expected
