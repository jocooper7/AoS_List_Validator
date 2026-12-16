# 0001: Stack choices

Status: accepted (phase 0)

## Context
This is a portfolio project. It scrapes a copyrighted PDF ("Battle Profiles") into CSVs,
loads them into a graph, validates army lists against that graph, and serves the result
through an API, a web UI and a tool-calling chatbot. The developer works on Windows 11 and
knows Python, Java, SQL, Mongo and Neo4j, but is new to TypeScript.

## Decision
- **Python 3.13**: the version installed on the developer machine. CI pins the same
  version so local and CI results match.
- **src layout** (`src/aos_validator/`): tests run against the installed package
  (`pip install -e`), not files that happen to sit on the path.
- **pytest**: plain-function tests, fixtures and markers. The markers `full_pdf` and
  `local_fixtures` label tests that need gitignored data. CI deselects them.
- **pdfplumber** (MIT) for PDF table extraction. AGPL libraries such as PyMuPDF are
  rejected: AGPL would affect the licensing of the whole project and of any hosted API.
- **FastAPI** for the HTTP back end: typed request and response models, and OpenAPI for free.
- **Neo4j via Docker Compose**: unit, regiment and faction relationships are a graph, and
  the developer already knows Cypher. Compose gives the same database version on any machine.
- **React + Vite + TypeScript**, tested with **Vitest** (unit) and **Playwright** (end to end).
- **ruff** for lint and format (a single fast tool) and **mypy --strict** on `src`.
- **GitHub Actions** on ubuntu-latest and windows-latest, so Windows path and encoding bugs
  show up in CI.
- **Copyrighted source data is gitignored**: `data/` (except `.gitkeep`), `*.pdf` and
  `tests/fixtures/real/`. Only invented data under `tests/fixtures/synthetic/` is committed.

## Consequences
- Tests that need the real PDF or real fixtures run only locally. CI coverage of the scraper
  depends on synthetic fixtures.
- Every new dependency must have a permissive license, which rules out some PDF tools.
- Two languages and two toolchains (pip and npm) to maintain. CI runs only the Python side
  until `web/` has code.
- The Windows CI job costs extra minutes, accepted to catch platform bugs early.
