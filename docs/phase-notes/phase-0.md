# Phase 0: Repo bootstrap

- **Done:** 2026-12-15
- **Commits:** `091cbac..f0faa27` (5 commits)
- **Tests:** 2 passed, 0 failed, 0 skipped
- **ADRs:** [0001 stack choices](../decisions/0001-stack-choices.md)

## Notes
- Python 3.13 instead of 3.12; CLAUDE.md updated to match.
- Test-first demo: `e26ecd7` red (`AttributeError`), `7506c44` green.
- CI green on ubuntu-latest and windows-latest.
- CLAUDE.md Commands verified; the CI marker expression is `not full_pdf and not local_fixtures`.
- fastapi, uvicorn and httpx added to `pyproject.toml`.
- `.gitignore` uses `data/*` so `data/.gitkeep` can be un-ignored.

## Deferred
- `docker-compose.yml` (phase 5)
- `api/main.py` (phase 8)
- `web/` (phase 9)

## Open
- CI actions run on deprecated Node 20 (`actions/checkout@v4`, `actions/setup-python@v5`).

