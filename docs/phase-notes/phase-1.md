# Phase 1a: Scraper, faction pages

- **Status:** code done on sample pages; gate waits for the full-PDF run report
- **Branch:** `phase-1/scraper`
- **Tests:** 91 passed, 0 failed, 1 deselected (`full_pdf`) locally with the real sample pages.
  In CI the 16 `real_pdf` tests skip (files absent).
- **ADRs:** [0002 extraction method](../decisions/0002-pdf-extraction-method.md),
  [0003 identity and naming](../decisions/0003-scrape-identity-and-naming.md)
- **Traps added:** T-011 to T-016

## Notes
- Hybrid extraction: pdfplumber table cells for rows, word-coordinate lines outside tables.
- pdfplumber returns U+0007 in some name cells (T-011).
- Army display names come from `Battletome: <name>` sources; headings are all caps.
- Parsing runs on a JSON-serialisable `PageLayout`, so CI tests every rule on invented data.
- Golden counts match: DoK p8-9 12/10/20, Sylvaneth p24-25 11/12/20, 0 unclaimed lines.

## Deferred (out of scope for 1a)
- Regiments of Renown scraper (pages are classified `regiments_of_renown` and skipped).
- Regiment-option parsing, unit_attributes.csv.
