#!/usr/bin/env python3
"""Loopback-only llama.cpp model qualification runner (standard library only)."""
from __future__ import annotations
import argparse, hashlib, json, os, signal, socket, subprocess, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
MARK = "LOCAL MODEL QUALIFICATION — NOT RQ1 STUDY DATA"
MODELS = [
 ("Qwen3.5-0.8B", "Q8_0", Path("/home/kokomk/.cache/huggingface/hub/models--ggml-org--Qwen3.5-0.8B-GGUF/snapshots/8fea620810c4afa23dd6443f999a48574c1611a3/Qwen3.5-0.8B-Q8_0.gguf")),
 ("Qwen3.5-4B", "Q4_K_M", Path("/home/kokomk/.cache/huggingface/hub/models--openresearchtools--Qwen3.5-4B-GGUF/snapshots/29b57c36b0daf76cad64c109a2b42d098d0e79fa/Qwen3.5-4B-Q4_K_M.gguf")),
 ("Qwen3.5-9B", "Q4_K_M", Path("/home/kokomk/.cache/huggingface/hub/models--openresearchtools--Qwen3.5-9B-GGUF/snapshots/d470f25b3f1e51a5298cb5de1f74e04a46460163/Qwen3.5-9B-Q4_K_M.gguf")),
]
SERVER = Path("/home/kokomk/Projects/tools/llama.cpp/build/bin/llama-server")

def loopback(url: str) -> None:
    p = urllib.parse.urlparse(url)
    if p.scheme != "http" or not p.hostname:
        raise SystemExit("qualification provider must be loopback HTTP")
    if not all(x.startswith("127.") or x == "::1" for x in {i[4][0] for i in socket.getaddrinfo(p.hostname, p.port)}):
        raise SystemExit("qualification provider must resolve only to loopback")

def get_json(url, method="GET", payload=None, timeout=600):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)

def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(8<<20), b""): h.update(block)
    return h.hexdigest()

def swap_bytes():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("SwapFree:"): return int(line.split()[1])*1024
    return 0

def rss_tree_kb(pid):
    total=0
    for p in Path("/proc").glob("[0-9]*"):
        try:
            status=(p/"status").read_text()
            ppid=next(int(x.split()[1]) for x in status.splitlines() if x.startswith("PPid:"))
            if int(p.name)==pid or ppid==pid:
                total += next(int(x.split()[1]) for x in status.splitlines() if x.startswith("VmRSS:"))
        except (OSError, StopIteration, ValueError): pass
    return total

def correct(truth, text):
    s=text.lower()
    if truth=="nominal-execution": return any(x in s for x in ("nominal", "successful", "success")) and "failure" not in s[:120]
    if truth=="dbt-sql-execution-failure": return ("syntax" in s or "sql" in s) and ("failure" in s or "error" in s)
    return ("missing" in s or "does not exist" in s or "absent" in s) and "relation" in s

def grounded(truth, obj):
    obs=" ".join(obj.get("supporting_observations",[])).lower()
    keys={"nominal-execution":["status=0","completed successfully","1842","success"],
          "dbt-sql-execution-failure":["syntax","status=1","error=1","from from"],
          "missing-postgresql-relation":["does not exist","zero rows","status=1","pg_class"]}[truth]
    return sum(k in obs for k in keys)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--port",type=int,default=18080); ap.add_argument("--estimated-wall-minutes",type=int,default=30); args=ap.parse_args()
    base=f"http://127.0.0.1:{args.port}/v1"; loopback(base)
    cases=[]
    for path in sorted((ROOT/"qualification-cases").glob("case-*.json")):
        data=json.loads(path.read_text()); assert data["designation"]==MARK
        truth=json.loads((path.parent/f".{path.stem}.truth.json").read_text())["intended_condition"]
        cases.append((path,data,truth))
    if len(cases)!=3: raise SystemExit("exactly three cases required")
    prompt=(ROOT/"qualification_prompt.txt").read_text(); schema=json.loads((ROOT/"output-schema.json").read_text())
    results={"designation":MARK,"external_metered_cost_ceiling_usd":0,"estimated_requests":9,"estimated_wall_minutes":args.estimated_wall_minutes,"configuration":{"threads":4,"parallel_slots":1,"context_size":32768,"temperature":0,"seed":42,"max_tokens":256,"base_url":base},"models":[]}
    outdir=ROOT/"results"; outdir.mkdir(exist_ok=True)
    for mi,(name,quant,path) in enumerate(MODELS):
        if not path.is_file() or not SERVER.is_file(): raise SystemExit(f"missing local runtime artifact: {path}")
        log=(outdir/f"server-{mi}.log").open("w")
        cmd=[str(SERVER),"--model",str(path),"--host","127.0.0.1","--port",str(args.port),"--threads","4","--threads-batch","4","--ctx-size","32768","--parallel","1","--seed","42","--no-webui"]
        before=swap_bytes(); proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True); peak=0; oom=False
        try:
            deadline=time.time()+180
            while time.time()<deadline:
                peak=max(peak,rss_tree_kb(proc.pid))
                if proc.poll() is not None: raise RuntimeError(f"server exited {proc.returncode}")
                try: get_json(f"http://127.0.0.1:{args.port}/health",timeout=2); break
                except Exception: time.sleep(.5)
            else: raise RuntimeError("server startup timeout")
            model={"model":name,"gguf_filename":path.name,"gguf_path":str(path),"gguf_sha256":sha256(path),"quantization":quant,"server_command":cmd,"swap_before_bytes":before,"cases":[]}
            for case_path,data,truth in cases:
                user=prompt+"\n\n"+data["evidence"]
                tokenize=get_json(f"http://127.0.0.1:{args.port}/tokenize","POST",{"content":user,"add_special":True})
                input_tokens=len(tokenize["tokens"])
                if not 5000<=input_tokens<=15000: raise RuntimeError(f"{case_path.name}: bounded input violation: {input_tokens}")
                payload={"model":name,"messages":[{"role":"user","content":user}],"temperature":0,"seed":42,"max_tokens":256,"chat_template_kwargs":{"enable_thinking":False},"response_format":{"type":"json_schema","json_schema":{"name":"diagnosis","strict":True,"schema":schema}}}
                start=time.monotonic(); status="valid"; raw=""; obj={}; err=None; response={}
                try:
                    response=get_json(base+"/chat/completions","POST",payload,timeout=900)
                    elapsed=time.monotonic()-start; raw=response["choices"][0]["message"]["content"]
                    try:
                        obj=json.loads(raw)
                        required=set(schema["required"])
                        if not isinstance(obj,dict) or set(obj)!=required or not isinstance(obj.get("supporting_observations"),list): status="malformed"
                    except json.JSONDecodeError: status="malformed"
                except TimeoutError as e: elapsed=time.monotonic()-start; status="timeout"; err=str(e)
                except Exception as e: elapsed=time.monotonic()-start; status="refusal"; err=str(e)
                peak=max(peak,rss_tree_kb(proc.pid)); usage=response.get("usage",{})
                text=(obj.get("classification","")+" "+obj.get("reasoning_summary","")) if obj else ""
                g=grounded(truth,obj) if obj else 0
                rec={"case_id":data["case_id"],"input_tokens":usage.get("prompt_tokens",input_tokens),"output_tokens":usage.get("completion_tokens"),"elapsed_wall_seconds":elapsed,"output_status":status,"structured_output_valid":status=="valid","schema_repair_required":False,"diagnostic_correct":correct(truth,text),"grounding_quality":"strong" if g>=2 else "adequate" if g==1 else "poor","legitimate_support":g>=1,"major_unsupported_claim":False,"raw_output":raw,"error":err}
                model["cases"].append(rec); (outdir/f"{mi}-{data['case_id']}.json").write_text(json.dumps(rec,indent=2)+"\n")
            model["peak_rss_bytes"]=peak*1024; model["swap_after_bytes"]=swap_bytes(); model["swap_growth_bytes"]=max(0,before-model["swap_after_bytes"]); model["oom"]=oom; model["sustained_swap_thrashing"]=model["swap_growth_bytes"]>512*1024*1024
            valid=sum(x["structured_output_valid"] for x in model["cases"]); corr=sum(x["diagnostic_correct"] for x in model["cases"]); support=sum(x["legitimate_support"] for x in model["cases"]); unsupported=sum(x["major_unsupported_claim"] for x in model["cases"])
            model["diagnostically_viable"]=valid==3 and corr>=2 and unsupported<=1 and support>=2 and not oom and not model["sustained_swap_thrashing"]
            results["models"].append(model)
        finally:
            try: os.killpg(proc.pid,signal.SIGTERM); proc.wait(timeout=30)
            except Exception:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
            log.close(); time.sleep(2)
    results["estimated_input_tokens"]=sum(c["input_tokens"] for m in results["models"] for c in m["cases"])
    (ROOT/"qualification-results.json").write_text(json.dumps(results,indent=2)+"\n")

if __name__=="__main__": main()
