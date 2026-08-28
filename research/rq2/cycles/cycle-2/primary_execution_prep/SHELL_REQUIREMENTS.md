# RQ2 primary shell requirements

- Repository: `/home/kokomk/Projects/evidence-packets/evidence-packets-mvp`
- Interpreter: `/home/kokomk/.pyenv/versions/evidence-packets/bin/python`
- Python: 3.11 or newer (the selected environment is Python 3.14.2).
- Credential: `GEMINI_API_KEY`, exported manually in the launching shell.
- `.env`: not loaded automatically.
- `PYTHONPATH`: unnecessary when launched from the repository with the selected environment;
  pytest uses `src` from `pyproject.toml`, and the installed development environment imports
  this checkout.
- Dependencies: project runtime dependencies plus `jsonschema`; the selected environment
  has the validated dependency set.

Presence check without disclosure:

```bash
test -n "${GEMINI_API_KEY:-}" && echo "GEMINI_API_KEY is present (${#GEMINI_API_KEY} characters)" || echo "GEMINI_API_KEY is missing"
```

The runner does not load credentials from repository files and never prints the key.
