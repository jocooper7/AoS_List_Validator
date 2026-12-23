# Phase 1a: Scraper, faction pages

- **Status:** done 2026-12-22. Gate passed: full-PDF rerun `STATUS: CLEAN`, `full_pdf` 4 passed
- **Branch:** `phase-1/scraper`
- **Tests:** 113 passed, 0 failed, 4 deselected (`full_pdf`) locally with the real sample pages.
  In CI the 16 `real_pdf` tests skip (files absent). First full-PDF run: `full_pdf` 1 passed.
- **ADRs:** [0002 extraction method](../decisions/0002-pdf-extraction-method.md),
  [0003 identity and naming](../decisions/0003-scrape-identity-and-naming.md)
- **Traps added:** T-011 to T-018
- **Config added:** `config/army_names.json` (shared battletomes, cited)

## First full-PDF run (75 pages)
- 61 faction pages, 25 factions, 6 Regiments of Renown pages, 2 unknown (cover, contents),
  11 Warhammer Legends pages. 407 heroes / 382 units / 537 enhancements before fixes
  (Legends enhancements included).
- 132 unclaimed lines: ~120 Legends pages, 3 base-size cells, 7 universal lores table.
- Warnings: IRONJAWZ, KRULEBOYZ (cite "Battletome: Orruk Warclans"), 5 Legends headings.
- Unexpected duplicates: Gaunt Summoner, Gaunt Summoner on Disc of Tzeentch.

## Full-PDF rerun after fixes (gate)
- Page types: faction_units 31, faction_mixed 12, faction_enhancements 13,
  regiments_of_renown 6, warhammer_legends 11, unknown 2 (cover, contents).
- 0 unclaimed lines, 0 page problems, 0 warnings, 10 page notes.
- 25 factions + Universal: 407 heroes, 382 units, 504 enhancements (537 - 39 Legends + 6
  universal lores).
- Cross-army names, all allowlisted: Gaunt Summoner, Gaunt Summoner on Disc of Tzeentch,
  Kragnos (5 armies), Nagash (4 armies).
- `pytest -m full_pdf`: 4 passed.

## Developer decisions (2026-12-22)
- Warhammer Legends pages hold retired data: not tracked, not scraped (T-017).
- Ironjawz and Kruleboyz both cite "Battletome: Orruk Warclans" (config/army_names.json).
- Gaunt Summoner and Gaunt Summoner on Disc of Tzeentch are expected cross-army names.
- Universal Manifestation Lores (p58) can be used by any faction: army `Universal`, type
  `Manifestation Lore`, source `Universal Manifestation Lores` (T-019, ADR 0003).

## Notes
- Hybrid extraction: pdfplumber table cells for rows, word-coordinate lines outside tables.
- pdfplumber returns U+0007 in some name cells (T-011).
- Base-size column also holds "Use model" and "60 × 35mm. Champion is 40mm." (T-018).
- Parsing runs on a JSON-serialisable `PageLayout`, so CI tests every rule on invented data.
- Facts for `docs/domain.md` (not edited here; the developer has it open): Legends pages are
  retired; Orruk Warclans is a shared battletome for Ironjawz and Kruleboyz; Universal
  Manifestation Lores are available to every faction.

## Deferred (out of scope for 1a)
- Regiments of Renown scraper (pages are classified `regiments_of_renown` and skipped).
- Regiment-option parsing, unit_attributes.csv.
