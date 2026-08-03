from pathlib import Path

import pytest

from evidence_packets.errors import CollectorError
from evidence_packets.service import collect
from evidence_packets.version import collector_version
from tests.fixtures.dbt_artifacts import SCHEMA, write_artifacts


def test_collector_version_is_package_version() -> None:
    assert collector_version() == "0.2.0"


@pytest.mark.parametrize("missing", ["manifest.json", "run_results.json"])
def test_file_only_missing_required_artifact_still_fails(
    tmp_path: Path, missing: str
) -> None:
    write_artifacts(tmp_path)
    (tmp_path / missing).unlink()
    with pytest.raises(CollectorError):
        collect(
            project_dir=tmp_path,
            target_dir=tmp_path,
            schema_path=SCHEMA,
            dsn=None,
            output_path=None,
        )
