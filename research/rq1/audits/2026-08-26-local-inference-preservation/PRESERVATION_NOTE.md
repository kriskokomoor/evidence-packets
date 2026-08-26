# Local inference run preservation

Preserved on 2026-08-26 before any hosted-provider substitution work.

Classification: **engineering/apparatus evidence only — excluded from the primary RC1 study**.

The local Qwen3.5-4B/llama.cpp run was terminated after repeated timeout/failure behavior made it unsuitable as the inference instrument for the primary RC1 study. Its completed and failed trials must not be pooled with hosted-provider results. No additional local trial was executed during preservation.

## Final preserved state

- Repository HEAD at inspection: `28358a73541d6fac57adb72f3a59c3bb09cdc8db`.
- Planned: 60 pairs / 120 requests.
- Attempted: 33; completed: 21; infrastructure failures: 12; invalid: 0; remaining: 87.
- Completed pairs: 16.
- Next trial: `trial-pair-rq1l-006-04-packet`.
- First recoverable request start: 2026-08-25T11:15:34-04:00.
- Last recoverable record completion: 2026-08-25T16:51:06-04:00.
- Span between those timestamps: approximately 5 h 35 m 33 s.
- Sum of recorded request runtimes: 20,132.494 seconds; mean: 610.076 seconds.
- Failures: 12 `TimeoutError` records, each at approximately 900.1 seconds.
- Automatic retries: 0.
- Successful-response token accounting: 182,109 prompt, 6,389 completion, 188,498 total tokens across 21 responses.
- External inference requests: 0; paid inference requests: 0.
- Runner and pinned llama.cpp server were not active when preservation began; no stop signal was required.

## Preserved evidence

- `RUN_STATE.json` records status, timing, request/token accounting, model/runtime configuration, failure summary, and termination state.
- `GIT_AND_PROCESS_STATE.txt` records the inspected Git and process state.
- `completed-response-artifacts.tar.gz` contains exact copies of all 33 atomic completion records, including the 21 completed response artifacts and 12 failure/timeout records.
- `completed-response-artifacts.tar.gz.sha256` authenticates the archive.

The aggregate SHA-256 over the sorted per-record SHA-256 listing at preservation time was `ce9e3bec2c4dd11ce6beae70a661785aec3cb49871363075e381395f18580dc7`.

No standalone runner/server transcript survived the interrupted terminal sessions. The atomic completion records are the authoritative request log; process/session identifiers recoverable from the prior execution were runner session `57039`, monitoring cell `609`, server session `59517`, and server PID `1059728` (all exited before this preservation pass).

