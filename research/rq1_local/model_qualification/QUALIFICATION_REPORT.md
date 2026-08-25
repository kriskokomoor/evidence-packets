# Local diagnostic model qualification report

> LOCAL MODEL QUALIFICATION — NOT RQ1 STUDY DATA

## Decision

**NO CANDIDATE QUALIFIED**

The 4B model was diagnostically competent (3/3 intended conditions and strong grounding), but only 1/3 responses completed as valid JSON and its mean case time was 614.65 seconds under substantial swap growth. The 9B challenger timed out twice, returned one malformed response, and offered no demonstrated diagnostic advantage. The 0.8B remains useful only as a **HARNESS/DEVELOPMENT MODEL**.

| Model | Structured output | Correct cases | Grounding | pp tok/s | tg tok/s | Mean wall time | Peak RSS | Qualification |
|---|---:|---:|---|---:|---:|---:|---:|---|
| Qwen3.5-0.8B | 0/3 | 2/3 | strong 3/3 | 41.77 | 4.15 | 191.15 s | 1.65 GiB | HARNESS-ONLY |
| Qwen3.5-4B | 1/3 | 3/3 | strong 3/3 | 11.54 | 1.72 | 614.65 s | 6.04 GiB | NOT VIABLE (schema/runtime/swap) |
| Qwen3.5-9B | 0/3 | 1/3 | strong 1/3; 2 timeouts | 8.01¹ | 1.22¹ | 891.82 s | 9.38 GiB | NOT VIABLE (timeouts/runtime/swap) |

¹ Exact completion timing was available only for the third 9B case; the first two HTTP requests timed out at 900 seconds.

## Final-report answers

1. **Cases.** Three synthetic cases were used: nominal/no-known-defect execution, a dbt parser/SQL execution failure (`from from`), and a missing PostgreSQL source relation (`raw.customer_events`).
2. **Permanent non-study status.** Every case carries `LOCAL MODEL QUALIFICATION — NOT RQ1 STUDY DATA`, lives under `research/rq1_local/model_qualification/qualification-cases`, has a qualification-only truth sidecar, and is explicitly excluded from future study corpora by the frozen protocol.
3. **Bounded evidence.** One generated neutral, conventional source-grouped view (Airflow, dbt, PostgreSQL, capture notes, and a common field guide) was applied identically. Exact inputs were 5,293–5,334 llama.cpp tokens, inside the frozen 5K–15K range.
4. **Models.** `Qwen3.5-0.8B-Q8_0.gguf`, SHA-256 `37ae482d336108d23516fa35e8e0c4126688d81018b87178a18d752a1357814f`; `Qwen3.5-4B-Q4_K_M.gguf`, `a97e1fcc11b0d93c1a87758365019841fe2ca100ef044c4fc7eadf9966d20026`; `Qwen3.5-9B-Q4_K_M.gguf`, `148ffb97ac1d4cbbaef95ff36dbc02948b9c25746d6df3bc86533b859060380a`.
5. **Build/config.** llama.cpp build 10593, commit `b0539c43e` (`b0539c43ed13b16bf0d8a0840646faea65469702`), version `0.2.0-dev`. Server arguments: `--host 127.0.0.1 --threads 4 --threads-batch 4 --ctx-size 32768 --parallel 1 --seed 42 --no-webui`, with the pinned GGUF and port 28174. Requests used temperature 0, seed 42, template thinking disabled, a 256-token ceiling, and the same strict JSON Schema. Mechanical adjustments are logged in the protocol.
6. **OOM.** No candidate OOMed; all three loaded successfully.
7. **Swap.** 0.8B showed no net swap growth. 4B consumed about 1.41 GiB additional swap and 9B about 0.71 GiB; both crossed the predeclared 512 MiB sustained-thrashing proxy. Swap was almost full when 9B began.
8. **Structured output.** 0.8B: 0/3; 4B: 1/3; 9B: 0/3 (two timeouts, one truncated/malformed JSON). No output was repaired.
9. **Correctness.** Inspecting the retained raw diagnosis at the intended causal level: 0.8B 2/3, 4B 3/3, 9B 1/3. A malformed output could be diagnostically readable but did not count as structured-valid.
10. **Grounding.** 0.8B supplied legitimate, strong evidence in 3/3 despite one wrong classification; 4B was strongly grounded in 3/3; 9B was strongly grounded only in its one returned partial response. No major unsupported-claim case was adjudicated.
11. **Mean wall time.** 0.8B 191.15 s; 4B 614.65 s; 9B 891.82 s (timeouts included).
12. **Peak memory.** 0.8B 1.65 GiB; 4B 6.04 GiB; 9B 9.38 GiB peak process-tree RSS.
13. **Selection rationale.** No model met all predeclared criteria. 4B is the capability leader and should be requalified after schema/output and memory conditions are redesigned; it cannot be selected from this run because all-three structured validity, no sustained thrashing, and practical runtime were mandatory.
14. **Why not 9B.** It corrected no demonstrated 4B diagnostic failure, timed out twice, failed structured validity in all cases, used 55% more peak RSS, and was 45% slower by mean wall time.
15. **0.8B harness use.** Yes. It is small enough for endpoint, tokenization, loopback, timeout, capture, and malformed-output-path development, but not a study diagnostic subject.
16. **Next context envelope.** Redesign around an 8,192-token server context with a scenario-blind 3K–5K evidence target, no more than 6K evidence tokens, and explicit room for prompt plus a concise 256–512-token answer. Then requalify 4B first. The existing 32K allocation and ~5.3K repetitive qualification input were operationally expensive under current memory pressure.
17. **Paid API calls.** None. All nine final inference attempts and mechanical checks used `127.0.0.1`; external metered cost was $0 and no fallback exists.

## Boundary statement

The hosted RQ1 remains partial/incomplete and untouched. These outputs are not treatment trials, were not compared across packet/conventional representations, and must not be merged into any RQ1 study corpus. No local RQ1 study trial began.

NEXT RESEARCH STEP:
Design and freeze a bounded, scenario-blind local RQ1 evidence-capture policy sized for the selected local model.
