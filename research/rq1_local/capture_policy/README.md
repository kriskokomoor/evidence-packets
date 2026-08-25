# RQ1 local bounded capture policy v0.1

This directory is a new protocol lineage. Hosted RQ1 used same-evidence full capture and remains partial/cost-limited; local RQ1 uses scenario-blind bounded capture and a new local diagnostic subject. Results must never be merged.

The flow is `execution -> capture() -> canonical bounded evidence hash -> conventional/packet presentations`. Presentation builders receive the frozen capture object only and perform zero source queries. Qualification material is permanently marked **LOCAL CAPTURE POLICY QUALIFICATION — NOT RQ1 STUDY DATA**.

Reproduce deterministic artifacts with `python generate_qualification.py && python analyze.py`. `run_qualification.py` is 4B-only, loopback-only, requires `--preflight`, and has no external fallback. It is a qualification harness, not a study launcher.

Files:

- `CAPTURE_POLICY_V01.md`: normative policy and fairness boundary.
- `SOURCE_RULES.md`: exact source selection and bounds.
- `policy-v0.1.json`: freezeable machine-readable parameters.
- `qualification/`: three synthetic source bundles, canonical captures, both views, and equivalence reports.
- `metrics/`: historical size analysis, resource preflight, and qualification summary.
- `qualification-results/`: raw model outputs, timing, and server log.

No local RQ1 study result has been generated.

