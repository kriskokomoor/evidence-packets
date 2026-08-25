import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2] / "research/rq1_local/v02/freeze_candidate"


def module(name):
    sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


runner = module("study_runner")
builder = module("build_freeze_content")


def manifest():
    return json.loads((ROOT / "trial-manifest.json").read_text())


def test_exact_pairs_trials_treatments_and_shared_capture():
    m = manifest()
    assert len(m["pairs"]) == 60 and len(m["ordered_trials"]) == 120
    runner.validate_manifest(m)
    for pair in m["pairs"]:
        assert {t["treatment"] for t in pair["trials"]} == {"conventional", "packet"}
        assert (
            len({t["execution_id"] for t in pair["trials"]})
            == len({t["canonical_capture_ref"] for t in pair["trials"]})
            == 1
        )


def test_randomization_is_deterministic_and_seeded():
    scenarios = builder.scenarios()
    assert builder.manifest(scenarios) == builder.manifest(scenarios)
    assert manifest()["randomization"]["seed"] == builder.SEED


def test_loopback_only():
    assert runner.validate_loopback("http://127.0.0.1:12345")
    with pytest.raises(ValueError):
        runner.validate_loopback("http://8.8.8.8:80")


def test_request_hard_limit_and_fresh_context_no_retry():
    source = (ROOT / "study_runner.py").read_text()
    assert runner.MAX_REQUESTS == 120 and "uuid.uuid4()" in source
    assert (
        json.loads((ROOT / "diagnostic-config.json").read_text())["automatic_retries"]
        == 0
    )
    assert (
        "while" not in source[source.index("def run_resume") : source.index("def main")]
    )


def test_atomic_duplicate_completion_and_partial_not_complete(tmp_path):
    record = {"trial_id": "trial-x", "status": "COMPLETED"}
    path = runner.atomic_complete(tmp_path, record)
    assert path.is_file() and runner.read_completions(tmp_path)["trial-x"] == record
    with pytest.raises(FileExistsError):
        runner.atomic_complete(tmp_path, record)
    partial = tmp_path / "completions/.partial-interrupted"
    partial.write_text("partial")
    assert len(runner.read_completions(tmp_path)) == 1


def test_resume_status_skips_completed_in_frozen_order(tmp_path):
    m = manifest()
    first = m["ordered_trials"][0]
    runner.atomic_complete(
        tmp_path, {"trial_id": first["trial_id"], "status": "COMPLETED"}
    )
    status = runner.status(m, tmp_path)
    assert (
        status["attempted_requests"] == 1
        and status["next_trial_id"] == m["ordered_trials"][1]["trial_id"]
    )


def test_runtime_substitution_rejected(tmp_path):
    model = tmp_path / "m"
    server = tmp_path / "s"
    model.write_bytes(b"model")
    server.write_bytes(b"server")
    pin = {
        "model": {
            "absolute_local_path": str(model),
            "sha256": runner.sha256_file(model),
        },
        "llama_cpp": {
            "executable_path": str(server),
            "sha256": runner.sha256_file(server),
        },
    }
    assert runner.verify_runtime(pin)
    pin["model"]["sha256"] = "0" * 64
    with pytest.raises(RuntimeError):
        runner.verify_runtime(pin)
    pin["model"]["sha256"] = runner.sha256_file(model)
    pin["llama_cpp"]["sha256"] = "0" * 64
    with pytest.raises(RuntimeError):
        runner.verify_runtime(pin)


def test_stale_component_dirty_scope_and_executed_study_rejected(tmp_path, monkeypatch):
    gate = module("freeze_gate")
    root = tmp_path / "root"
    root.mkdir()
    (root / "x").write_text("x")
    candidate = {"component_files": {"x": "0" * 64}}
    assert gate.stale_components(candidate, root) == ["x"]
    out = tmp_path / "out"
    (out / "study_state/completions").mkdir(parents=True)
    assert not gate.study_has_completions(out)
    (out / "study_state/completions/x.json").write_text("{}")
    assert gate.study_has_completions(out)
    monkeypatch.setattr(
        gate.subprocess,
        "check_output",
        lambda args, cwd, text: (
            "research/rq1_local/v02/untracked-critical.json\n"
            if "--others" in args
            else ""
        ),
    )
    assert gate.study_dirty() == ["research/rq1_local/v02/untracked-critical.json"]


def test_manifest_excludes_hosted_and_qualification_inputs():
    text = json.dumps(manifest())
    assert (
        "research/rq1/" not in text
        and "q-a7f3" not in text
        and "qualification-inputs" not in text
    )
