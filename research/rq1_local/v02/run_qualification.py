#!/usr/bin/env python3
"""Exactly six fresh-context Qwen3.5-4B v0.2 qualification requests."""

import argparse
import hashlib
import json
import os
import re
import signal
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from itertools import pairwise
from pathlib import Path

from protocol import MARK, grade

ROOT = Path(__file__).parent.resolve()
MODEL = Path(
    "/home/kokomk/.cache/huggingface/hub/models--openresearchtools--Qwen3.5-4B-GGUF/snapshots/29b57c36b0daf76cad64c109a2b42d098d0e79fa/Qwen3.5-4B-Q4_K_M.gguf"
)
SERVER = Path("/home/kokomk/Projects/tools/llama.cpp/build/bin/llama-server")


def req(url, method="GET", payload=None, timeout=900):
    data = None if payload is None else json.dumps(payload).encode()
    with urllib.request.urlopen(
        urllib.request.Request(
            url, data=data, method=method, headers={"Content-Type": "application/json"}
        ),
        timeout=timeout,
    ) as r:
        return json.load(r)


def system_mem():
    v = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        k, x = line.split(":", 1)
        if k in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            v[k] = int(x.split()[0]) * 1024
    return {
        **v,
        "system_ram_used_bytes": v["MemTotal"] - v["MemAvailable"],
        "swap_used_bytes": v["SwapTotal"] - v["SwapFree"],
    }


def paging():
    v = {}
    for line in Path("/proc/vmstat").read_text().splitlines():
        k, x = line.split()
        if k in {"pswpin", "pswpout"}:
            v[k] = int(x)
    return v


def descendants(pid):
    ppids = {}
    for p in Path("/proc").glob("[0-9]*"):
        try:
            status = (p / "status").read_text()
            parent = int(
                next(x.split()[1] for x in status.splitlines() if x.startswith("PPid:"))
            )
            ppids[int(p.name)] = parent
        except (OSError, StopIteration, ValueError):
            pass
    out = {pid}
    changed = True
    while changed:
        before = len(out)
        out.update(p for p, parent in ppids.items() if parent in out)
        changed = len(out) > before
    return out


def rss_tree_bytes(pid):
    total = 0
    for child in descendants(pid):
        try:
            status = Path(f"/proc/{child}/status").read_text()
            total += (
                int(
                    next(
                        x.split()[1]
                        for x in status.splitlines()
                        if x.startswith("VmRSS:")
                    )
                )
                * 1024
            )
        except (OSError, StopIteration):
            pass
    return total


def validate_frozen():
    record = json.loads((ROOT / "qualification-input-hashes.json").read_text())
    for rel, want in record["sha256"].items():
        got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        if got != want:
            raise SystemExit(f"frozen input hash mismatch: {rel}")


def grounded_in_visible(observations, visible):
    evidence_terms = set(re.findall(r"[a-z0-9_.-]{4,}", visible.lower()))
    return bool(observations) and any(
        len(set(re.findall(r"[a-z0-9_.-]{4,}", observation.lower())) & evidence_terms)
        >= 2
        for observation in observations
        if isinstance(observation, str)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preflight", type=Path, required=True)
    ap.add_argument("--port", type=int, default=28177)
    a = ap.parse_args()
    pre = json.loads(a.preflight.read_text())
    assert pre["planned_requests"] == 6 and pre["external_paid_cost_usd"] == 0
    validate_frozen()
    leak = json.loads((ROOT / "leakage-report.json").read_text())
    assert leak["passed"]
    inputs = sorted((ROOT / "qualification-inputs").glob("q-*"))
    assert len(inputs) == 3
    for d in inputs:
        eq = json.loads((d / "equivalence.json").read_text())
        assert (
            eq["source_to_packet_coverage"] == eq["packet_to_source_coverage"] == 1
            and eq["relationships_traceable"]
        )
    base = f"http://127.0.0.1:{a.port}"
    host = urllib.parse.urlparse(base).hostname
    assert host and all(
        x[4][0].startswith("127.") or x[4][0] == "::1"
        for x in socket.getaddrinfo(host, a.port)
    )
    schema = json.loads((ROOT / "diagnostic-schema-v0.2.json").read_text())
    prompt = (ROOT / "diagnostic-prompt-v0.2.txt").read_text()
    out = ROOT / "qualification-results"
    out.mkdir(exist_ok=True)
    log = (out / "server.log").open("w")
    cmd = [
        str(SERVER),
        "--model",
        str(MODEL),
        "--host",
        "127.0.0.1",
        "--port",
        str(a.port),
        "--threads",
        "4",
        "--threads-batch",
        "4",
        "--ctx-size",
        "24576",
        "--parallel",
        "1",
        "--seed",
        "42",
        "--no-webui",
    ]
    before = {**system_mem(), **paging()}
    proc = subprocess.Popen(
        cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
    )
    samples = []
    stop = threading.Event()

    def monitor():
        while not stop.is_set():
            samples.append(
                {
                    "time": time.time(),
                    **system_mem(),
                    **paging(),
                    "process_tree_rss_bytes": rss_tree_bytes(proc.pid),
                }
            )
            stop.wait(1)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    result = {
        "designation": MARK,
        "model": "Qwen3.5-4B Q4_K_M",
        "configuration": {
            "threads": 4,
            "parallel_slots": 1,
            "temperature": 0,
            "seed": 42,
            "max_tokens": 384,
            "fresh_stateless_messages": True,
        },
        "cases": [],
        "external_paid_calls": 0,
        "transport_retries": 0,
    }
    exit_status = None
    try:
        deadline = time.time() + 180
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"server exited {proc.returncode}")
            try:
                req(base + "/health", timeout=2)
                break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(0.5)
        for d in inputs:
            truth = json.loads((d / ".truth.json").read_text())
            cr = {"qualification_id": d.name, "truth": truth, "treatments": []}
            for treatment in ("conventional", "packet"):
                visible = (d / f"{treatment}.json").read_text()
                user = prompt + "\n\n" + visible
                tokens = len(
                    req(
                        base + "/tokenize",
                        "POST",
                        {"content": user, "add_special": True},
                    )["tokens"]
                )
                payload = {
                    "model": "Qwen3.5-4B",
                    "messages": [{"role": "user", "content": user}],
                    "temperature": 0,
                    "seed": 42,
                    "max_tokens": 384,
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
                start = time.monotonic()
                response = req(base + "/v1/chat/completions", "POST", payload)
                wall = time.monotonic() - start
                raw = response["choices"][0]["message"]["content"]
                try:
                    obj = json.loads(raw)
                    schema_valid = (
                        set(obj) == set(schema["required"])
                        and obj["execution_outcome"]
                        in schema["properties"]["execution_outcome"]["enum"]
                        and obj["root_cause"]
                        in schema["properties"]["root_cause"]["enum"]
                    )
                except (json.JSONDecodeError, KeyError, TypeError):
                    obj = {}
                    schema_valid = False
                scored = (
                    grade(truth, obj)
                    if obj
                    else {
                        "execution_outcome_correct": False,
                        "root_cause_correct": False,
                        "contract_correct": False,
                    }
                )
                grounding = grounded_in_visible(
                    obj.get("supporting_observations", []), visible
                )
                timing = response.get("timings", {})
                rec = {
                    "treatment": treatment,
                    "input_tokens": response.get("usage", {}).get(
                        "prompt_tokens", tokens
                    ),
                    "output_tokens": response.get("usage", {}).get("completion_tokens"),
                    "wall_seconds": wall,
                    "prompt_tokens_per_second": timing.get("prompt_per_second"),
                    "generation_tokens_per_second": timing.get("predicted_per_second"),
                    "schema_valid": schema_valid,
                    "parse_status": "valid" if schema_valid else "invalid",
                    "repair_attempts": 0,
                    "timeout": False,
                    "fresh_context": True,
                    "grounded": grounding,
                    **scored,
                    "raw_output": raw,
                }
                cr["treatments"].append(rec)
                (out / f"{d.name}-{treatment}.json").write_text(
                    json.dumps(rec, indent=2) + "\n"
                )
            result["cases"].append(cr)
        exit_status = 0
    finally:
        stop.set()
        thread.join(2)
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=30)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log.close()
    after = {**system_mem(), **paging()}
    active = [
        b["pswpin"] > a["pswpin"] or b["pswpout"] > a["pswpout"]
        for a, b in pairwise(samples)
    ]
    longest = cur = 0
    for x in active:
        cur = cur + 1 if x else 0
        longest = max(longest, cur)
    result["resources"] = {
        "peak_process_tree_rss_bytes": max(
            s["process_tree_rss_bytes"] for s in samples
        ),
        "rss_definition": "sum VmRSS of llama-server PID and recursive descendants sampled every second",
        "system_ram_used_before_bytes": before["system_ram_used_bytes"],
        "system_ram_used_peak_bytes": max(s["system_ram_used_bytes"] for s in samples),
        "system_ram_available_min_bytes": min(s["MemAvailable"] for s in samples),
        "swap_before_bytes": before["swap_used_bytes"],
        "swap_peak_bytes": max(s["swap_used_bytes"] for s in samples),
        "swap_after_bytes": after["swap_used_bytes"],
        "pswpin_delta_pages": after["pswpin"] - before["pswpin"],
        "pswpout_delta_pages": after["pswpout"] - before["pswpout"],
        "longest_consecutive_paging_seconds": longest,
        "sustained_swap_io_observed": longest >= 60,
        "server_exit_status": exit_status,
        "oom_or_kill": False,
        "sample_count": len(samples),
    }
    runs = [t for c in result["cases"] for t in c["treatments"]]
    result["qualification"] = {
        "schema_valid": sum(t["schema_valid"] for t in runs),
        "outcome_correct": sum(t["execution_outcome_correct"] for t in runs),
        "root_cause_correct": sum(t["root_cause_correct"] for t in runs),
        "contract_correct_cases": sum(
            all(t["contract_correct"] for t in c["treatments"]) for c in result["cases"]
        ),
        "grounded": sum(t["grounded"] for t in runs),
        "mean_wall_seconds": sum(t["wall_seconds"] for t in runs) / 6,
        "qualified": all(
            t["schema_valid"] and t["contract_correct"] and t["grounded"] for t in runs
        )
        and not result["resources"]["sustained_swap_io_observed"]
        and not result["resources"]["oom_or_kill"],
    }
    (out / "qualification-results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
