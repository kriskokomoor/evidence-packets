#!/usr/bin/env python3
"""Qwen3.5-4B-only, loopback-only bounded capture qualification."""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
MARK = "LOCAL CAPTURE POLICY QUALIFICATION — NOT RQ1 STUDY DATA"
MODEL = Path(
    "/home/kokomk/.cache/huggingface/hub/models--openresearchtools--Qwen3.5-4B-GGUF/snapshots/29b57c36b0daf76cad64c109a2b42d098d0e79fa/Qwen3.5-4B-Q4_K_M.gguf"
)
SERVER = Path("/home/kokomk/Projects/tools/llama.cpp/build/bin/llama-server")
SCHEMA = Path(__file__).parents[1] / "model_qualification/output-schema.json"
PROMPT = Path(__file__).parents[1] / "model_qualification/qualification_prompt.txt"


def request(url, method="GET", payload=None, timeout=900):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def mem():
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            values[key] = int(value.split()[0]) * 1024
    values["ram_used_bytes"] = values["MemTotal"] - values["MemAvailable"]
    values["swap_used_bytes"] = values["SwapTotal"] - values["SwapFree"]
    return values


def paging():
    values = {}
    for line in Path("/proc/vmstat").read_text().splitlines():
        key, value = line.split()
        if key in {"pswpin", "pswpout"}:
            values[key] = int(value)
    return values


def correct(truth, obj):
    text = obj.get("classification", "").lower()
    if truth == "nominal/no-known-defect":
        return any(x in text for x in ("nominal", "successful", "success"))
    if truth == "dbt SQL/execution failure":
        return ("syntax" in text or "sql" in text) and (
            "failure" in text or "error" in text
        )
    return "relation" in text and any(
        x in text for x in ("missing", "does not exist", "absent")
    )


def grounded(truth, obj):
    text = " ".join(obj.get("supporting_observations", [])).lower()
    terms = {
        "nominal/no-known-defect": ("returncode=0", "success", "1842"),
        "dbt SQL/execution failure": ("syntax", "returncode=1", "from from"),
        "missing PostgreSQL relation": (
            "does not exist",
            "catalog_lookup_rows",
            "returncode=1",
        ),
    }[truth]
    return sum(term in text for term in terms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preflight", type=Path, required=True)
    ap.add_argument("--port", type=int, default=28175)
    args = ap.parse_args()
    preflight = json.loads(args.preflight.read_text())
    required = {
        "planned_requests",
        "mean_input_tokens",
        "max_input_tokens",
        "estimated_wall_clock_runtime",
        "expected_peak_ram_bytes",
        "expected_swap_behavior",
        "external_paid_cost_usd",
    }
    if not required <= set(preflight) or preflight["external_paid_cost_usd"] != 0:
        raise SystemExit("valid zero-cost resource preflight is required")
    base = f"http://127.0.0.1:{args.port}"
    host = urllib.parse.urlparse(base).hostname
    if not host or any(
        not (x[4][0].startswith("127.") or x[4][0] == "::1")
        for x in socket.getaddrinfo(host, args.port)
    ):
        raise SystemExit("loopback endpoint required")
    if not MODEL.is_file() or not SERVER.is_file():
        raise SystemExit("pinned local model/runtime unavailable")
    schema = json.loads(SCHEMA.read_text())
    prompt = PROMPT.read_text()
    result = {
        "designation": MARK,
        "model": "Qwen3.5-4B",
        "quantization": "Q4_K_M",
        "threads": 4,
        "parallel_slots": 1,
        "external_paid_calls": 0,
        "preflight": preflight,
        "cases": [],
    }
    out = ROOT / "qualification-results"
    out.mkdir(exist_ok=True)
    log = (out / "server.log").open("w")
    before_mem, before_page = mem(), paging()
    cmd = [
        str(SERVER),
        "--model",
        str(MODEL),
        "--host",
        "127.0.0.1",
        "--port",
        str(args.port),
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
    proc = subprocess.Popen(
        cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
    )
    samples, stop = [], threading.Event()

    def monitor():
        while not stop.is_set():
            samples.append({"t": time.time(), **mem(), **paging()})
            stop.wait(1)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 180
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"server exited {proc.returncode}")
            try:
                request(base + "/health", timeout=2)
                break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(0.5)
        for case_dir in sorted((ROOT / "qualification").glob("case-*")):
            truth = json.loads((case_dir / ".truth.json").read_text())[
                "intended_condition"
            ]
            case_record = {
                "case_id": case_dir.name,
                "intended_condition": truth,
                "treatments": [],
            }
            for treatment in ("conventional", "packet"):
                evidence = (case_dir / f"{treatment}.json").read_text()
                user = prompt + "\n\n" + MARK + "\n\n" + evidence
                tokens = len(
                    request(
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
                    "max_tokens": 512,
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "diagnosis",
                            "strict": True,
                            "schema": schema,
                        },
                    },
                }
                start = time.monotonic()
                response = request(base + "/v1/chat/completions", "POST", payload)
                wall = time.monotonic() - start
                raw = response["choices"][0]["message"]["content"]
                status, obj = "valid", {}
                try:
                    obj = json.loads(raw)
                    if set(obj) != set(schema["required"]) or not isinstance(
                        obj["supporting_observations"], list
                    ):
                        status = "schema-invalid"
                except (json.JSONDecodeError, KeyError, TypeError):
                    status = "parse-invalid"
                timings = response.get("timings", {})
                rec = {
                    "treatment": treatment,
                    "input_tokens": response.get("usage", {}).get(
                        "prompt_tokens", tokens
                    ),
                    "output_tokens": response.get("usage", {}).get("completion_tokens"),
                    "wall_seconds": wall,
                    "prompt_ms": timings.get("prompt_ms"),
                    "predicted_ms": timings.get("predicted_ms"),
                    "prompt_tokens_per_second": timings.get("prompt_per_second"),
                    "generation_tokens_per_second": timings.get("predicted_per_second"),
                    "parse_status": status,
                    "schema_valid": status == "valid",
                    "repair_attempts": 0,
                    "diagnostic_correct": correct(truth, obj) if obj else False,
                    "grounding_matches": grounded(truth, obj) if obj else 0,
                    "raw_output": raw,
                }
                case_record["treatments"].append(rec)
                (out / f"{case_dir.name}-{treatment}.json").write_text(
                    json.dumps(rec, indent=2) + "\n"
                )
            result["cases"].append(case_record)
    finally:
        stop.set()
        thread.join(timeout=2)
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=30)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log.close()
    after_mem, after_page = mem(), paging()
    result["resources"] = {
        "ram_before_bytes": before_mem["ram_used_bytes"],
        "ram_peak_bytes": max(s["ram_used_bytes"] for s in samples),
        "swap_before_bytes": before_mem["swap_used_bytes"],
        "swap_peak_bytes": max(s["swap_used_bytes"] for s in samples),
        "swap_after_bytes": after_mem["swap_used_bytes"],
        "pswpin_delta_pages": after_page["pswpin"] - before_page["pswpin"],
        "pswpout_delta_pages": after_page["pswpout"] - before_page["pswpout"],
        "samples": samples,
    }
    all_runs = [t for c in result["cases"] for t in c["treatments"]]
    result["qualification"] = {
        "correct_cases_both_treatments": sum(
            all(t["diagnostic_correct"] for t in c["treatments"])
            for c in result["cases"]
        ),
        "schema_valid_outputs": sum(t["schema_valid"] for t in all_runs),
        "grounded_cases_both_treatments": sum(
            all(t["grounding_matches"] >= 1 for t in c["treatments"])
            for c in result["cases"]
        ),
        "mean_wall_seconds": sum(t["wall_seconds"] for t in all_runs) / len(all_runs),
        "max_input_tokens": max(t["input_tokens"] for t in all_runs),
        "qualified": all(
            t["diagnostic_correct"] and t["schema_valid"] for t in all_runs
        )
        and sum(
            all(t["grounding_matches"] >= 1 for t in c["treatments"])
            for c in result["cases"]
        )
        >= 2,
    }
    (out / "qualification-results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
