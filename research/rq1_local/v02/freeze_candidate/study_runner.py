#!/usr/bin/env python3
"""Bounded manifest-only RQ1 runner. Importing/status/preflight never performs inference."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
MAX_REQUESTS = 120


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(name):
    return json.loads((ROOT / name).read_text())


def validate_loopback(endpoint):
    parsed = urllib.parse.urlparse(endpoint)
    if parsed.scheme != "http" or not parsed.hostname or not parsed.port:
        raise ValueError("explicit HTTP loopback endpoint with port required")
    addresses = {x[4][0] for x in socket.getaddrinfo(parsed.hostname, parsed.port)}
    if not addresses or any(
        not (x.startswith("127.") or x == "::1") for x in addresses
    ):
        raise ValueError("endpoint must resolve exclusively to loopback")
    return endpoint.rstrip("/")


def verify_runtime(pin=None):
    pin = pin or load("runtime-pin.json")
    model = Path(pin["model"]["absolute_local_path"])
    server = Path(pin["llama_cpp"]["executable_path"])
    if sha256_file(model) != pin["model"]["sha256"]:
        raise RuntimeError("pinned GGUF hash mismatch")
    if sha256_file(server) != pin["llama_cpp"]["sha256"]:
        raise RuntimeError("pinned llama-server hash mismatch")
    return True


def validate_manifest(manifest):
    trials = manifest["ordered_trials"]
    pairs = manifest["pairs"]
    if (
        manifest["planned_pairs"] != 60
        or len(pairs) != 60
        or manifest["planned_requests"] != 120
        or len(trials) != 120
    ):
        raise ValueError("frozen study must contain exactly 60 pairs/120 trials")
    tids = [x["trial_id"] for x in trials]
    pids = [x["pair_id"] for x in pairs]
    if len(tids) != len(set(tids)) or len(pids) != len(set(pids)):
        raise ValueError("duplicate trial or pair ID")
    trial_by_pair = {p: set() for p in pids}
    for trial in trials:
        if trial["pair_id"] not in trial_by_pair:
            raise ValueError("trial references unknown pair")
        trial_by_pair[trial["pair_id"]].add(trial["treatment"])
        if (
            trial["scenario_id"].startswith("q-")
            or "qualification" in trial["scenario_id"]
        ):
            raise ValueError("qualification case in study manifest")
        if "research/rq1/" in json.dumps(trial):
            raise ValueError("hosted artifact in local manifest")
    if any(v != {"conventional", "packet"} for v in trial_by_pair.values()):
        raise ValueError("each pair requires both treatments")
    by_id = {p["pair_id"]: p for p in pairs}
    for trial in trials:
        pair = by_id[trial["pair_id"]]
        if (
            trial["execution_id"] != pair["execution_id"]
            or trial["canonical_capture_ref"] != pair["canonical_capture_ref"]
        ):
            raise ValueError("pair treatments must share execution/capture")
    if [x["order_index"] for x in trials] != list(range(120)):
        raise ValueError("order indices are not immutable 0..119")
    return True


def state_dir(path):
    path.mkdir(parents=True, exist_ok=True)
    return path


def completion_paths(state):
    return (
        sorted((state / "completions").glob("*.json"))
        if (state / "completions").exists()
        else []
    )


def read_completions(state):
    records = {}
    for path in completion_paths(state):
        wrapper = json.loads(path.read_text())
        expected = hashlib.sha256(canonical(wrapper["record"])).hexdigest()
        if wrapper["record_sha256"] != expected:
            raise RuntimeError(f"completion hash mismatch: {path}")
        tid = wrapper["record"]["trial_id"]
        if tid in records:
            raise RuntimeError("duplicate completion trial ID")
        records[tid] = wrapper["record"]
    return records


def atomic_complete(state, record):
    dest = state_dir(state / "completions") / f"{record['trial_id']}.json"
    if dest.exists():
        raise FileExistsError(f"completion already exists: {record['trial_id']}")
    wrapper = {
        "record": record,
        "record_sha256": hashlib.sha256(canonical(record)).hexdigest(),
    }
    fd, tmp = tempfile.mkstemp(prefix=".partial-", dir=dest.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(wrapper, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(tmp, dest)
        os.unlink(tmp)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    return dest


def status(manifest, state):
    completed = read_completions(state)
    trials = manifest["ordered_trials"]
    attempted = len(completed)
    successful = sum(x["status"] == "COMPLETED" for x in completed.values())
    failed = sum(x["status"] == "INFRASTRUCTURE_FAILURE" for x in completed.values())
    invalid = sum(x["status"] == "INVALID" for x in completed.values())
    pair_trials = {
        p["pair_id"]: {t["trial_id"] for t in p["trials"]} for p in manifest["pairs"]
    }
    complete_pairs = sum(ids <= set(completed) for ids in pair_trials.values())
    return {
        "planned_pairs": 60,
        "completed_pairs": complete_pairs,
        "planned_requests": 120,
        "attempted_requests": attempted,
        "completed_requests": successful,
        "failed_requests": failed,
        "invalid_trials": invalid,
        "remaining_requests": 120 - attempted,
        "external_inference_requests": 0,
        "paid_inference_requests": 0,
        "next_trial_id": next(
            (t["trial_id"] for t in trials if t["trial_id"] not in completed), None
        ),
    }


def load_binding(state, pair_id):
    path = state / "bindings" / f"{pair_id}.json"
    if not path.is_file():
        raise FileNotFoundError(f"subject execution binding not ready: {pair_id}")
    binding = json.loads(path.read_text())
    capture = ROOT / binding["canonical_capture_ref"]
    if sha256_file(capture) != binding["canonical_capture_hash"]:
        raise RuntimeError("canonical capture binding hash mismatch")
    return binding


def post(endpoint, payload, timeout):
    request = urllib.request.Request(
        endpoint + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def run_resume(manifest, state, endpoint):
    endpoint = validate_loopback(endpoint)
    verify_runtime()
    completed = read_completions(state)
    config = load("diagnostic-config.json")
    prompt = (ROOT / config["prompt"]).read_text()
    schema = json.loads((ROOT / config["schema"]).read_text())
    if len(completed) >= MAX_REQUESTS:
        return status(manifest, state)
    for trial in manifest["ordered_trials"]:
        if trial["trial_id"] in completed:
            continue
        if len(completed) >= MAX_REQUESTS:
            raise RuntimeError("hard request limit reached")
        binding = load_binding(state, trial["pair_id"])
        presentation = ROOT / binding["presentations"][trial["treatment"]]["ref"]
        if (
            sha256_file(presentation)
            != binding["presentations"][trial["treatment"]]["sha256"]
        ):
            raise RuntimeError("presentation hash mismatch")
        context_id = str(uuid.uuid4())
        started = time.time()
        record = {
            "trial_id": trial["trial_id"],
            "pair_id": trial["pair_id"],
            "execution_id": trial["execution_id"],
            "canonical_capture_hash": binding["canonical_capture_hash"],
            "presentation_sha256": binding["presentations"][trial["treatment"]][
                "sha256"
            ],
            "treatment": trial["treatment"],
            "order_index": trial["order_index"],
            "context_id": context_id,
            "attempt_number": 1,
            "automatic_retries": 0,
            "started_at_epoch": started,
        }
        payload = {
            "model": "Qwen3.5-4B",
            "messages": [
                {"role": "user", "content": prompt + "\n\n" + presentation.read_text()}
            ],
            "temperature": config["temperature"],
            "seed": config["seed"],
            "max_tokens": config["max_output_tokens"],
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "diagnosis_v02",
                    "strict": True,
                    "schema": schema,
                },
            },
        }
        try:
            response = post(endpoint, payload, config["timeout_seconds"])
            record.update(
                {
                    "status": "COMPLETED",
                    "response": response,
                    "elapsed_seconds": time.time() - started,
                }
            )
        except Exception as error:  # noqa: BLE001 - one terminal infrastructure record, never retried
            record.update(
                {
                    "status": "INFRASTRUCTURE_FAILURE",
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "elapsed_seconds": time.time() - started,
                }
            )
        atomic_complete(state, record)
        completed[trial["trial_id"]] = record
    return status(manifest, state)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--resume", action="store_true")
    parser.add_argument("--endpoint", default="http://127.0.0.1:28179")
    parser.add_argument("--state-dir", type=Path, default=ROOT / "study_state")
    args = parser.parse_args()
    manifest = load("trial-manifest.json")
    validate_manifest(manifest)
    state = state_dir(args.state_dir)
    if args.preflight:
        validate_loopback(args.endpoint)
        verify_runtime()
        result = {"preflight": "PASS", "manifest": "PASS", **status(manifest, state)}
    elif args.status:
        result = status(manifest, state)
    else:
        result = run_resume(manifest, state, args.endpoint)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
