# RQ1 local diagnostic model qualification

> LOCAL MODEL QUALIFICATION — NOT RQ1 STUDY DATA

This directory is a new local instrument-qualification line, separate from the partial/incomplete hosted RQ1 study. Nothing here is RQ1 study data. The generated cases are synthetic, permanently non-study, and use one neutral source-oriented view.

Run locally with:

```bash
python generate_cases.py
python run_qualification.py
```

The runner accepts only a hard-coded loopback HTTP provider, has no API key or hosted-provider path, uses JSON-Schema constrained generation, records raw output and operational measurements, and refuses inputs outside the frozen 5K–15K exact-token envelope.
