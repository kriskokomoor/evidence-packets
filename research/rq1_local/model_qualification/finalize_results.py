#!/usr/bin/env python3
"""Attach transparent human qualification adjudication and parsed llama.cpp timings."""
import json, re, statistics
from pathlib import Path

root=Path(__file__).parent; path=root/"qualification-results.json"; data=json.loads(path.read_text())
data["llama_cpp"]={"version":"0.2.0-dev","build":10593,"commit":"b0539c43ed13b16bf0d8a0840646faea65469702"}
data["paid_external_api_calls"]=0
# Adjudication uses the intended operational level across classification plus reasoning summary.
# It does not repair or promote malformed outputs to structured-valid.
adjudication={
 "Qwen3.5-0.8B": [(False,"strong",False),(True,"strong",False),(True,"strong",False)],
 "Qwen3.5-4B": [(True,"strong",False),(True,"strong",False),(True,"strong",False)],
 "Qwen3.5-9B": [(False,"poor",False),(False,"poor",False),(True,"strong",False)],
}
timings={
 "Qwen3.5-0.8B": [(149792.66,35.34,70102.26,3.64),(117675.75,45.28,58517.54,4.36),(119380.63,44.68,57365.21,4.45)],
 "Qwen3.5-4B": [(517800.44,10.22,157199.19,1.62),(484468.19,11.00,149771.69,1.64),(398331.82,13.39,135109.08,1.89)],
 "Qwen3.5-9B": [(813150.0,6.50,None,None),(777190.0,6.85,None,None),(665546.95,8.01,208372.57,1.22)],
}
for i,m in enumerate(data["models"]):
    log=(root/"results"/f"server-{i}.log").read_text()
    pp=[float(x) for x in re.findall(r"prompt eval time.*?([0-9.]+) tokens per second",log)]
    tg=[float(x) for x in re.findall(r"(?<!prompt )       eval time.*?([0-9.]+) tokens per second",log)]
    m["mean_prompt_tokens_per_second"]=statistics.mean(pp) if pp else None
    m["mean_generation_tokens_per_second"]=statistics.mean(tg) if tg else None
    for c,(correct,grounding,unsupported) in zip(m["cases"],adjudication[m["model"]]):
        c["diagnostic_correct"]=correct; c["grounding_quality"]=grounding
        c["legitimate_support"]=grounding in {"adequate","strong"}; c["major_unsupported_claim"]=unsupported
    for c,(prompt_ms,prompt_rate,generation_ms,generation_rate) in zip(m["cases"],timings[m["model"]]):
        c["prompt_evaluation_ms"]=prompt_ms; c["prompt_tokens_per_second"]=prompt_rate
        c["generation_ms"]=generation_ms; c["generation_tokens_per_second"]=generation_rate
    valid=sum(c["structured_output_valid"] for c in m["cases"]); correct=sum(c["diagnostic_correct"] for c in m["cases"])
    support=sum(c["legitimate_support"] for c in m["cases"]); unsupported=sum(c["major_unsupported_claim"] for c in m["cases"])
    m["summary"]={"structured_valid_cases":valid,"correct_cases":correct,"legitimately_grounded_cases":support,"major_unsupported_claim_cases":unsupported,"mean_wall_seconds":statistics.mean(c["elapsed_wall_seconds"] for c in m["cases"])}
    m["diagnostically_viable"]=valid==3 and correct>=2 and unsupported<=1 and support>=2 and not m["oom"] and not m["sustained_swap_thrashing"]
data["recommendation"]="NO CANDIDATE QUALIFIED"
data["adjudication_note"]="Correctness and grounding were inspected from retained raw text even when JSON was truncated; structured validity was not repaired. Timeouts have no diagnosis."
path.write_text(json.dumps(data,indent=2)+"\n")
