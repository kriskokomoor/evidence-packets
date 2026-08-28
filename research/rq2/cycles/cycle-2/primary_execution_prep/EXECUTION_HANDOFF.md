# RQ2 cycle-2 shell-owned primary execution handoff

Status: **PREPARED — DO NOT LAUNCH WITHOUT SEPARATE PRIMARY AUTHORIZATION**

The post-freeze operational CLI is `python -m evidence_packets.rq2.primary_execution`.
It binds the frozen Stage-B contract and exposes `preflight`, `run`, `status`, `reconcile`,
`recover-local`, and `verify`. Only `run` has a provider-call path. Preflight, status,
reconciliation, local recovery, and verification do not invoke a provider.

## Preflight (no inference)

```bash
cd /home/kokomk/Projects/evidence-packets/evidence-packets-mvp
test -n "${GEMINI_API_KEY:-}" || { echo "GEMINI_API_KEY is missing" >&2; exit 1; }
/home/kokomk/.pyenv/versions/evidence-packets/bin/python -m evidence_packets.rq2.primary_execution preflight
```

## Launch — DO NOT RUN UNTIL EXPLICITLY AUTHORIZED

```bash
cd /home/kokomk/Projects/evidence-packets/evidence-packets-mvp
test -n "${GEMINI_API_KEY:-}" || { echo "GEMINI_API_KEY is missing" >&2; exit 1; }
RUN_ID="rq2-primary-$(date -u +%Y%m%dT%H%M%SZ)"
LOG_DIR="research/rq2/primary/launch-logs"
mkdir -p "$LOG_DIR"
/home/kokomk/.pyenv/versions/evidence-packets/bin/python -m evidence_packets.rq2.primary_execution preflight
nohup /home/kokomk/.pyenv/versions/evidence-packets/bin/python -u -m evidence_packets.rq2.primary_execution run --run-id "$RUN_ID" >"$LOG_DIR/$RUN_ID.log" 2>&1 &
PID=$!
printf '%s\n' "$PID" >"$LOG_DIR/$RUN_ID.pid"
printf '{"run_id":"%s","pid":%s,"launched_at_utc":"%s","command":"python -u -m evidence_packets.rq2.primary_execution run"}\n' "$RUN_ID" "$PID" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >"$LOG_DIR/$RUN_ID.launch.json"
printf 'RUN_ID=%s PID=%s LOG=%s\n' "$RUN_ID" "$PID" "$LOG_DIR/$RUN_ID.log"
```

The process is owned by `nohup`/the shell and does not depend on Codex remaining open.
The runner creates exactly one immutable run root at
`research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID`.

## Read-only status

Set the same `RUN_ID`, then:

```bash
cd /home/kokomk/Projects/evidence-packets/evidence-packets-mvp
LOG_DIR="research/rq2/primary/launch-logs"
PID="$(cat "$LOG_DIR/$RUN_ID.pid")"
kill -0 "$PID" 2>/dev/null && echo "process alive" || echo "process not alive"
tail -n 100 "$LOG_DIR/$RUN_ID.log"
/home/kokomk/.pyenv/versions/evidence-packets/bin/python -m evidence_packets.rq2.primary_execution status --run-dir "research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID"
find "research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID/requests" -name observation.json -type f 2>/dev/null | wc -l
find "research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID" -type f 2>/dev/null | wc -l
du -sh "research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID" 2>/dev/null
```

## Unexpected exit — never rerun blindly

First run the frozen reconciliation wrapper:

```bash
cd /home/kokomk/Projects/evidence-packets/evidence-packets-mvp
RUN_DIR="research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID"
/home/kokomk/.pyenv/versions/evidence-packets/bin/python -m evidence_packets.rq2.primary_execution reconcile --run-dir "$RUN_DIR"
```

Act only on its persisted classification:

| State | Consumed | Provider retry | Local recovery | Primary invalid | Next command |
|---|---:|---:|---:|---:|---|
| Died before submission marker | No | Only within frozen bound | No | No | Reconcile, then `run --run-id "$RUN_ID" --resume` only if `resume_permitted=true` |
| `SUBMISSION_ATTEMPTED`, no response/rejection | Yes | No | No | Yes | Stop; return audit root to Codex |
| Complete response persisted | Yes | No | Yes | Not by itself | `recover-local --run-dir "$RUN_DIR" --request-ordinal N`; reconcile again; resume only if permitted |
| Definitive pre-inference rejection | No | Within frozen bound | No | Only if bound exhausted | Reconcile, then resume only if permitted |
| Response received, persistence failed | Yes | No | No | Yes | Stop; return audit root to Codex |
| Normal clean completion | Yes | No | Not needed | No | Run `verify`; return to Codex |

Local recovery command (replace `N` with the ordinal reported by status/reconciliation):

```bash
/home/kokomk/.pyenv/versions/evidence-packets/bin/python -m evidence_packets.rq2.primary_execution recover-local --run-dir "$RUN_DIR" --request-ordinal N
```

Permitted resume command after reconciliation only:

```bash
nohup /home/kokomk/.pyenv/versions/evidence-packets/bin/python -u -m evidence_packets.rq2.primary_execution run --run-id "$RUN_ID" --resume >>"$LOG_DIR/$RUN_ID.log" 2>&1 &
echo $! >"$LOG_DIR/$RUN_ID.pid"
```

## Normal completion

Normal completion requires `PRIMARY_EXECUTION_COMPLETE.json`, 50 observations, 50 persisted
responses, zero ambiguous outcomes, and the expected frozen identities:

```bash
RUN_DIR="research/rq2/primary/provider-gemini-3.1-flash-lite/$RUN_ID"
/home/kokomk/.pyenv/versions/evidence-packets/bin/python -m evidence_packets.rq2.primary_execution verify --run-dir "$RUN_DIR"
test -f "$RUN_DIR/PRIMARY_EXECUTION_COMPLETE.json"
find "$RUN_DIR/requests" -name observation.json -type f | wc -l
find "$RUN_DIR/requests" -name provider-response.json -type f | wc -l
find "$RUN_DIR/requests" -name 'request-state-*-OUTCOME_AMBIGUOUS.json' -type f | wc -l
find "$RUN_DIR/requests" -path '*/attempt-002/*' -type f | wc -l
git status --short
```

Execution and scientific finalization are intentionally separate. The runner does not call
the finalizer. The existing finalizer requires a reviewed execution-to-finalizer binding;
therefore there is no safe automatic finalization command in this handoff. **DO NOT RUN A
FINALIZER UNTIL PRIMARY EXECUTION IS COMPLETE. Return the completed audit root to Codex for
integrity review and frozen finalization.**
