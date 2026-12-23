# Known traps

Each trap is a real ambiguity or inconsistency that has bitten (or will bite) a parser.
Every entry needs a test. Use invented names in examples that get committed; the real lists stay local.

## Entry template

```
### T-NNN: Short title
- **Area:** list-parser | scraper | validator | regiment-parser
- **Seen in:** which sample list / PDF page (local only)
- **Input:** minimal example
- **Naive result:** what a simple implementation does wrong
- **Expected:** what the correct behavior is
- **Test:** path::test_name
- **Status:** open | covered | needs-decision (link to open question)
```

## Entries

### T-001: Glued name and points (Sigdex v21)
- **Area:** list-parser
- **Seen in:** List 2 (Sigdex v21)
- **Input:** `Branchwych100`, `Kurnoth Hunters with Greatscythes410`
- **Naive result:** Name includes the digits, so the unit is not found in the graph.
- **Expected:** Trailing digits are points; name is `Branchwych` / `Kurnoth Hunters with Greatscythes`.
- **Test:** `tests/listparse/test_traps.py::test_glued_points`
- **Status:** covered
- **Watch for:** any real unit name that ends in a digit. Check against known names before stripping.

### T-002: Enhancement points inconsistent across exports
- **Area:** list-parser / validator
- **Seen in:** Lists 2, 4 (v21 vs v24), List 3 (app)
- **Input:** v21 `• Aspect of Heartwood - (10) Points` under a unit line that already includes it; v24 `• Glamourweave (20)` excluded from the line; app prints none
- **Naive result:** Double-counting or under-counting, so the header total never matches.
- **Expected:** Recompute from data, compare with header total, accept a printed line that matches either figure, record which, warn if a list mixes them.
- **Test:** `tests/validate/test_traps.py::test_points_reconciliation`
- **Status:** covered

### T-003: Scourge of Aqshy marker position
- **Area:** list-parser
- **Seen in:** List 3 (prefix), List 4 (suffix)
- **Input:** `Scourge of Aqshy: Auric Runeson on Magmadroth (330)` and `Kurnoth Hunters with Kurnoth Greatswords (Scourge of Aqshy) (440)`
- **Naive result:** Prefix kept in the name, or the suffix parsed as the points group.
- **Expected:** Both map to variant `scourge-of-aqshy` with a clean name; points are the last parenthesis group.
- **Test:** `tests/listparse/test_traps.py::test_variant_markers`
- **Status:** covered

### T-004: "Battle Tactic Cards" vs "Battle Tactics Cards"
- **Area:** list-parser
- **Seen in:** Lists 2, 4 (`Cards:` comma list) vs List 3 (`Cards:` with "and")
- **Input:** `Battle Tactics Cards: A and B` / `Battle Tactic Cards: A, B`
- **Naive result:** One format ignored; or a card name containing "and" is split.
- **Expected:** Accept both labels and both separators.
- **Test:** `tests/listparse/test_traps.py::test_battle_tactic_cards`
- **Status:** needs-decision (cards whose names contain "and"; check the card list)

### T-005: Name casing and hyphenation differ between PDF and lists
- **Area:** scraper / validator
- **Seen in:** "Spirit-song" (PDF) vs "Spirit-Song" (list); U+2010/2011/2013 hyphens in the PDF
- **Naive result:** Lookup misses.
- **Expected:** Normalize on both sides; match on casefolded keys; keep display case.
- **Test:** `tests/scrape/test_normalize.py`
- **Status:** covered

### T-006: Unit renamed between data sources
- **Area:** validator
- **Seen in:** "Kurnoth Scythes" vs "Greatscythes"
- **Expected:** Unknown name produces an error that suggests the closest match; never auto-substitutes.
- **Test:** `tests/validate/test_traps.py::test_unknown_unit_suggests_closest`
- **Status:** needs-decision (which name is current; see open questions)

### T-007: Duplicate unit lines
- **Area:** list-parser
- **Seen in:** Lists 1, 2, 4 (e.g. repeated `Blood Sisters`)
- **Expected:** Separate entries, never merged. Duplicate limits are a validator concern.
- **Test:** `tests/listparse/test_traps.py::test_duplicates_preserved`
- **Status:** covered

### T-008: Separator and header variations
- **Area:** list-parser
- **Seen in:** List 3 (`-----` and `---` separators, `Grand Alliance | Faction | Formation`), Lists 1/2/4 (blank lines, optional list name)
- **Expected:** All three formats detected and parsed into the same model; header total (`N/2000 pts`) read from the title line even when the list name is long or contains a number.
- **Test:** `tests/listparse/test_formats.py`
- **Status:** covered

### T-009: Zero-point and unpriced bullets
- **Area:** list-parser
- **Seen in:** `• Seed of Rebirth`, `• Realmroot Guide`, `• Ash-beard`
- **Expected:** A bullet with no number is an enhancement of unknown printed cost; look up the type and cost in `enhancements.csv`. Only `• General` and `• Reinforced` are reserved.
- **Test:** `tests/listparse/test_traps.py::test_bullets_without_points`
- **Status:** covered

### T-010: Enhancement not found in data
- **Area:** validator
- **Seen in:** `• Intense Fyrestream` (needs the Fyreslayers pages)
- **Expected:** Report "enhancement not in data", never guess its type or cost.
- **Test:** `tests/validate/test_traps.py::test_unknown_enhancement`
- **Status:** needs-decision (see open questions)

### T-011: Control characters inside PDF cells
- **Area:** scraper
- **Seen in:** DoK p8 and Sylvaneth p24 name cells (e.g. `Hag Queen on Cauldron of Blood`, `Treelord`)
- **Input:** `"\x07Hag Queen on Cauldron of Blood"` (U+0007 BEL from pdfplumber)
- **Naive result:** Invisible character in the name, so slugs and lookups differ from the list.
- **Expected:** Control characters become spaces before whitespace is collapsed.
- **Test:** `tests/scrape/test_normalize.py::test_normalize_strips_control_characters`
- **Status:** covered

### T-012: Hyphenated word wrapped at the hyphen
- **Area:** scraper
- **Seen in:** not yet seen in the samples; guards the wrap-joining rule
- **Input:** `"Thorn-\nWardens"`
- **Naive result:** `Thorn- Wardens` (space inserted when joining wrapped lines).
- **Expected:** `Thorn-Wardens`; other line breaks become one space.
- **Test:** `tests/scrape/test_normalize.py::test_normalize_joins_hyphen_at_line_wrap_without_space`
- **Status:** covered
