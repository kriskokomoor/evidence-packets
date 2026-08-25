# Local diagnostic model qualification protocol

> LOCAL MODEL QUALIFICATION — NOT RQ1 STUDY DATA

This protocol qualifies an instrument. It neither resumes the partial hosted GPT-5.4 study nor begins a local RQ1 trial.

## Frozen design

- Exactly three synthetic cases: nominal execution, dbt SQL/execution failure, and missing PostgreSQL relation.
- One source-grouped representation generator, section order, field guide, prompt, and JSON Schema apply unchanged to all cases and models.
- Each input must be 5,000–15,000 exact llama.cpp tokens and must not exceed 20,000.
- Candidates, in order: Qwen3.5-0.8B Q8_0, Qwen3.5-4B Q4_K_M, Qwen3.5-9B Q4_K_M.
- Server: 4 threads, 1 parallel slot, 32,768-token context; temperature 0; seed 42; 256 output-token ceiling; template thinking disabled; JSON-Schema constrained output.
- HTTP base URL must resolve to a loopback address. There is no provider fallback.

## Predeclared viability rule

A candidate is viable only if all three outputs are schema-valid, at least two conditions are correct at the intended level, major unsupported claims occur in no more than one case, legitimate support appears in at least two cases, and the run has neither OOM nor sustained swap thrashing. Output states are valid, malformed, schema-repair-required, refusal, or timeout. Raw output is retained and repair is never silent.

The 0.8B model is HARNESS-ONLY if it fails. A passing 4B is PRIMARY VIABLE. The 9B is selected over 4B only for an obvious practical gain: corrected causal distinctions, materially stronger grounding, or reliably better schema adherence. Similar adequate quality selects 4B.

## Cost/runtime gate

Before execution the harness records 9 estimated requests, the exact estimated input tokens after tokenization, estimated wall time, and an external metered cost ceiling of **$0**. The run is rejected if the URL is not loopback. Repeated study inference requires the same four-field gate; this qualification does not authorize study inference.

Case truth sidecars are qualification-only adjudication keys. The directory is permanently excluded from any future RQ1 study corpus by its path and designation marker.

## Mechanical adjustments log

- Port 18080 was unavailable; the execution port was changed to 28173 without changing inference settings.
- The initial common padding produced 4,280 exact tokens, so the generator's common field-guide repetitions were increased uniformly from 22 to 28 before inference.
- The first 0.8B call spent its output ceiling on template-level hidden reasoning and returned empty content. That non-result was retained under `results/mechanical-attempts/`; template thinking was then disabled uniformly before the qualification run.
- A no-thinking attempt at 512 output tokens showed ceiling-filling repetition and, under contemporaneous memory pressure, 4B generation near 1.6 tokens/s. It was interrupted and retained as a mechanical attempt. The uniform ceiling was reduced to 256 tokens, sufficient for the six-field schema, before restarting every candidate from case 1.
