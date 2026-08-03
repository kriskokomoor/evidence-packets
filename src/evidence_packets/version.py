from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version


def collector_version() -> str:
    try:
        return version("evidence-packets")
    except PackageNotFoundError:
        # Source checkouts are not necessarily installed. Keep this synchronized
        # with pyproject.toml and verify it in tests.
        return "0.2.0"
