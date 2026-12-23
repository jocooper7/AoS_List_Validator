# 0003: Scraper identity, army names and failure handling

Status: accepted (phase 1)

## Context
CLAUDE.md fixes `unit_id = slug(army)--slug(name)[--variant]` and the enhancement uniqueness key
`(army, type, name, source)`, but leaves `enh_id`, the army's display name and what to do with
unreadable rows open.

## Decisions
- **enh_id** = `slug(army)--slug(type)--slug(name)--slug(source)`: one part per uniqueness
  field, so two rows that differ only by source (battletome vs Scourge of Aqshy) never collide.
  Longer IDs are the price.
- **Army display name.** Faction headings are printed in capitals (`DAUGHTERS OF KHAINE`).
  Title-casing would give wrong names (`Flesh-Eater Courts`; the PDF prints `Flesh-eater Courts`).
  The display case comes from an enhancement source `<prefix>: <name>` (e.g.
  `Battletome: Daughters of Khaine`) whose name casefold-matches the heading. Armies that share
  a battletome are listed in `config/army_names.json` with a citation (Ironjawz and Kruleboyz
  both cite `Battletome: Orruk Warclans`); the configured name is used only if that source
  appears on the army's own pages. Otherwise the heading is kept as printed and the report
  raises a warning. Slugs and match keys are the same
  either way, so unit_ids do not change if a name is fixed later.
- **Universal enhancements.** A `NAME | POINTS | NOTES` table under a known title line
  (`UNIVERSAL MANIFESTATION LORES`, printed after the Sons of Behemat enhancements, p58) can be
  taken by any faction (developer, 2026-12-22). Its rows go to `enhancements.csv` with
  `army = Universal`, `enhancement_type = Manifestation Lore`, `source = Universal Manifestation
  Lores`, never the page's faction. Title -> (type, source) is an explicit map in
  `faction_pages.UNIVERSAL_TITLES`; an unknown title or a missing one leaves the table unclaimed.
  The validator (phase 7) must treat army `Universal` as available to every faction.
- **data_version** comes from the page's date line (`NOVEMBER 2026` -> `2026-11`), not a constant.
- **Nothing is guessed.** A row with a non-integer unit size or points, a cell with no name, an
  unknown column, an unrecognized base-size cell, or text in a table but in no cell is listed
  as unclaimed. A faction page with no footer page number, date line or heading emits no rows;
  its rows are listed as withheld.
- **All-or-nothing output.** All four CSVs are validated before any is written; on a schema
  error nothing is written (exit 2). Exit 1 means the CSVs were written but the report needs
  attention (unclaimed text, page problems, warnings, unexpected duplicate names).
- **Duplicate names** are checked across heroes and units, casefolded. Allowlist: Nagash,
  Supreme Lord of the Undead; Kragnos, the End of Empires (from the phase 1 task); Gaunt
  Summoner and Gaunt Summoner on Disc of Tzeentch (developer, 2026-12-22). The allowlist
  is a scraper QA constant, not a game rule, so it lives in code (`scrape/report.py`), not
  `config/`.

## Consequences
- Downstream phases join on `unit_id` / `enh_id`, never on name alone.
- A full-PDF run that is not CLEAN still produces usable CSVs plus a list of what was not read.
