# Project: AoS list validator (portfolio: agentic software engineering)

## Goal
Scrape Warhammer Age of Sigmar "Battle Profiles" PDFs into CSVs, load them into Neo4j,
validate army lists (Sigdex text exports) against graph relationships, and expose this
through a FastAPI back end, a TypeScript (React + Vite) front end, and a chatbot that
calls validate_list / generate_list tools. The LLM never judges validity itself.

## Stack and environment
Windows 11, VS Code. Python 3.13 + pytest + pdfplumber (MIT; avoid AGPL libs), FastAPI, Neo4j.
TypeScript + React + Vite + Vitest + Playwright. Docker Compose for Neo4j. GitHub Actions CI.
The developer knows Python, Java, SQL, Mongo, Neo4j; is NEW to TypeScript, so explain TS
idioms briefly when first used. Windows pitfalls: open CSVs with newline="" and encoding="utf-8",
use pathlib, no bash-only scripts.

## Agentic working rules
- Test-first: write failing tests, then implementation, then show real test output.
- Never claim a step is done without running the tests. Report exact pass/fail counts.
- Small steps, one commit per step, message format "phaseN: what".
- Record each non-obvious choice in docs/decisions/NNNN-title.md (short ADR).
- Do not invent game rules. Anything not in the data goes in versioned config with a
  source citation, or is listed under Open Questions.
- Stay inside the task given in the chat. Note out-of-scope ideas instead of building them.

## Invariants
- The LLM never judges list validity. Only the validator (graph + rules config) does.
- No game rule is invented. Rules come from data or from versioned config with a source citation.
- Copyrighted PDFs, derived CSVs and real page fixtures are never committed (see .gitignore).

## Source data
PDF: "Battle Profiles", release November 2026 (data_version "2026-11"), ~80 pages.
Per faction: Heroes table, Units table, Enhancements table; plus a global Regiments of
Renown page. Variant tables prefixed "Scourge of Aqshy" repeat a Hero/Unit with different
points and a "legal under General's Handbook 2026-27" note.
- Fixtures: tests/fixtures/real/ (gitignored, local only) holds the sample PDF pages (Daughters of
  Khaine p8-9, Sylvaneth p24-25, Regiments of Renown p59) and the real list exports.
  tests/fixtures/synthetic/ (committed) holds hand-made inputs for CI. Tests needing real files use
  the `real_pdf` marker and skip with a clear reason when files are absent. data/ is scraper
  output only, never an input location. Never commit third-party PDFs or data derived from them.

## Normalization rules
Replace U+2010/2011/2013 with "-", U+2019 with "'", collapse whitespace, strip, keep display
case. Matching keys are casefolded (the PDF says "Spirit-song", lists say "Spirit-Song").

## CSV schema (UTF-8, comma-delimited, pipe "|" inside multi-value cells)
heroes.csv: unit_id, army, name, variant, unit_size, points, regiment_options_raw, notes, page, data_version
units.csv:  unit_id, army, name, variant, unit_size, points, keywords, notes, page, data_version
enhancements.csv: enh_id, army, enhancement_type, name, points, source, page, data_version
regiments_of_renown.csv: ror_id, name, points, page, data_version
ror_units.csv: ror_id, line_order, unit_name, unit_size, quantity   (repeated lines -> quantity)
ror_factions.csv: ror_id, faction
- variant is empty, no "scourge-of-aqshy". unit_id = slug(army)--slug(name)[--variant].
- enhancement_type is free text (varies per faction). Uniqueness: (army, type, name, source).
- Heroes have NO keywords (column intentionally absent). Regiment options stay raw text in CSV.
- Hand-maintained, never overwritten by a scrape: unit_attributes.csv (army, name, unique,
  warmaster, extra_keywords).
- Base sizes are intentionally not captured anywhere.
- name never contains the army. Some names appear in several armies with different points
  (Nagash, Supreme Lord of the Undead; Kragnos, the End of Empires). Identity = unit_id
  (army + name + variant). Names contain commas: always use a CSV library, never string splits.
- unit_attributes.csv uses separate army and name columns (not a faction suffix on the name).


## Commands (Windows / PowerShell)
```powershell
# Python env
python scripts\setup_env.py ; .\.venv\Scripts\Activate.ps1
# manual equivalent: python -m venv .venv ; .\.venv\Scripts\Activate.ps1 ; pip install -e ".[dev]"
# if Activate.ps1 is blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
# after any dependency change in pyproject.toml, rerun: pip install -e ".[dev]"

# Tests
pytest -m "not full_pdf"   # what CI runs (real_pdf tests skip themselves when files are absent)
pytest                     # everything, needs the full PDF and real fixtures locally
ruff check . ; ruff format --check .
mypy src

# Services
# docker-compose.yml is added in the graph phase
docker compose up -d neo4j
# run inside the activated .venv; api/main.py is added in the API phase
uvicorn aos_validator.api.main:app --reload

# Front end
# web/ is scaffolded in the front-end phase; npm ci needs package-lock.json
cd web ; npm ci
npm run dev ; npm run test ; npm run lint ; npx tsc --noEmit
npx playwright test
```

## Repo layout
```
src/aos_validator/
  scrape/        PDF scrapers (faction_pages.py, later regiments_of_renown.py)
  regiment/      regiment-option parser (pure functions)
  graph/         Neo4j loader and queries
  listparse/     army-list text parser
  validate/      rules and explainable errors
  api/           FastAPI
  chatbot/       tool-calling bot
config/          versioned rules, each entry with a source citation
data/            gitignored: scraper output only
tests/
  fixtures/synthetic/   committed, invented data
  fixtures/real/        gitignored
web/             TypeScript app (later), React + Vite
docs/
  plan.md  domain.md  open-questions.md  known-traps.md  decisions/
```
If a task prompt names a path that conflicts with this section, follow this section and
mention the conflict in your report.

## Definition of done (every step)
1. Failing test written first, then implementation.
2. Full test run shown with exact pass/fail/skip counts.
3. Lint, format and type checks clean (`ruff`, `mypy`, `tsc`).
4. ADR added in `docs/decisions/` if a non-obvious choice was made.
5. New edge cases added to `docs/known-traps.md` with a test.
6. One commit, message `phaseN: what`.
7. Out-of-scope ideas noted in the commit body or `docs/open-questions.md`, not built.

## Escalation: stop and ask instead of choosing
Stop and ask the developer, and do not proceed, when:
- A game rule is not in the PDF data, `config/`, or `docs/domain.md`.
- A list line parses two plausible ways (for example glued names and numbers).
- A test would need an expected value you cannot derive from the data.
- A change would touch files outside the current phase.
- A dependency is needed that is not on the approved stack, or has a non-permissive license (avoid AGPL).
- The data contradicts `docs/domain.md`. Report the contradiction; do not silently "fix" either side.

When blocked, write the question under "Open questions" with the evidence (file, line, page) and
the options you see. Do not pick one.

## Known traps
Before touching a parser, read `docs/known-traps.md`. Every trap there must have a test.
