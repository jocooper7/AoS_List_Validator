# Project plan

Each phase maps to one planning chat and one commit prefix (`phaseN: what`).
A phase is not done until its **gate** passes and the Definition of Done in `CLAUDE.md` is met.

| Phase | Name | Inputs | Produces | Gate |
|------:|------|--------|----------|------|
| 0 | Repo bootstrap | Context block | Repo skeleton, CI, CLAUDE.md, Commands section filled in | CI green on a trivial test |
| 1 | Scraper: faction pages | Context + sample pages | `heroes.csv`, `units.csv`, `enhancements.csv` | Golden counts; no unclaimed text |
| 2 | Scraper: Regiments of Renown + cross-file checks | Context + CSV headers | 3 RoR CSVs, integrity checks | RoR goldens; full-PDF run report |
| 3 | Hand-maintained data | Context | `unit_attributes.csv`, rules config (versioned, cited) | Schema tests |
| 4 | Regiment-option parser | Context + distinct option strings from CSVs | Pure-function parser | Table-driven tests |
| 5 | Neo4j loader | Context + CSV headers | Graph + queries | "What can Hag Queen on Cauldron take" test |
| 6 | List parser | Context + sample lists (all 3 formats) | Parser | All formats parse; known-traps tests pass |
| 7 | Validator | Context + graph schema | Rules with explainable errors | Pass/fail fixtures |
| 8 | FastAPI | Context + validator interface | API + OpenAPI types | Contract tests |
| 9 | TypeScript front end | Context + OpenAPI | React app | Component and e2e tests |
| 10 | Chatbot | Context + API | Tool-calling bot (`validate_list`, `generate_list`) | Mocked-LLM tests and eval set |
| 11 | Docs and demo | Context + repo | README, ADRs, process write-up | Fresh-clone setup works |

## Cross-cutting notes

- **Fixtures and CI.** Real PDF pages and derived CSVs are gitignored. Any test that needs them is
  marked `real_pdf("<file>")` or `full_pdf` and skipped in CI. CI must also run against small
  **synthetic fixtures** (invented units, same structure) so the pipeline is still tested in public.
- **Phase 6 note.** Four sample lists exist, covering three formats (Sigdex v21 glued, Sigdex v24, WH app).
- **Phase 7 depends on the Open Questions** in `docs/open-questions.md` (General's Handbook rules).
  Unresolved rules stay in versioned config with a citation, or remain open. They are never guessed.
- **Invariant.** The LLM never judges list validity. Phase 10 only calls the validator.

## Phase log

Fill in as phases complete: date, commit range, test counts, ADRs written, surprises.

| Phase | Done | Tests | ADRs | Tag | Notes |
|------:|------|-------|------|-----|-------|
| 0 | 2026-12-15 | 2 pass / 0 skip | 0001 | `phase-0` | [phase-0.md](phase-notes/phase-0.md) |
| 1a | 2026-12-22 | 113 pass / 0 fail (+4 full_pdf pass locally) | 0002, 0003 | `phase-1a` | [phase-1.md](phase-notes/phase-1.md); full PDF CLEAN |
