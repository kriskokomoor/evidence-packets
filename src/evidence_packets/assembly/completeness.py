from __future__ import annotations

from collections.abc import Sequence

from ..domain import ExpectedEvidence, PacketCompleteness


def compute_completeness(expected: Sequence[ExpectedEvidence]) -> PacketCompleteness:
    """Aggregate expected-evidence declarations into packet-level completeness.

    A missing *required* item makes the packet ``incomplete``; a missing
    *optional* item (with all required items available) makes it ``partial``;
    an empty expectation list is ``unknown`` rather than vacuously
    ``complete``, since an adapter that declared nothing expected has not
    proven completeness either way.
    """
    expected = list(expected)
    available = [item for item in expected if item.availability == "available"]
    missing_required = [
        item for item in expected if item.required and item.availability != "available"
    ]
    missing_optional = [
        item
        for item in expected
        if not item.required and item.availability != "available"
    ]

    if not expected:
        overall_status: str = "unknown"
    elif missing_required:
        overall_status = "incomplete"
    elif missing_optional:
        overall_status = "partial"
    else:
        overall_status = "complete"

    notes = tuple(
        f"{'Required' if item.required else 'Optional'} evidence "
        f"'{item.evidence_type}' is {item.availability}"
        + (f" ({item.reason_code})" if item.reason_code else "")
        + "."
        for item in (*missing_required, *missing_optional)
    )
    return PacketCompleteness(
        expected_count=len(expected),
        available_count=len(available),
        missing_required_count=len(missing_required),
        missing_optional_count=len(missing_optional),
        overall_status=overall_status,  # type: ignore[arg-type]
        notes=notes,
    )
