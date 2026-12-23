# 0002: PDF extraction method for faction pages

Status: accepted (phase 1)

## Context
Faction pages hold ruled tables (Heroes, Units, Enhancements) with wrapped names, multi-line
notes and multi-line base-size cells, plus a heading, a footer page number and sometimes a
free-text footnote. pdfplumber (MIT, ADR 0001) offers two ways to read them:

1. **Table extraction** (`page.find_tables()` / `table.extract()`): builds a cell grid from the
   drawn row fills and rules, then puts each character in its cell.
2. **Word coordinates** (`extract_words()` / `extract_text_lines()`): words with x/y boxes. Rows
   and columns must then be rebuilt by clustering coordinates.

Compared on the sample pages (DoK p8-9, Sylvaneth p24-25):

| Case | Table extraction | Text lines from word coordinates |
|------|------------------|----------------------------------|
| Wrapped name (`Slaughter Queen on` / `Cauldron of Blood`) | one cell, `\n` inside | three lines; the middle one holds the other columns |
| Notes beside a row (Doomfire Warlocks) | own cell | merged into the row: `... Aelf, Cavalry Warhammer Legends on 60 × 35mm` |
| Variant row (`Scourge of Aqshy` / `Melusai Ironscale`) | one cell | interleaved with notes text |
| Twistweald base size (7 lines) | one cell | 7 short lines spread over the row's height |
| Heading, footer, footnote | not in any table | clean single lines |

Word coordinates could be made to work, but only by rebuilding the row grid from the same
rules that table extraction already uses, plus column x-ranges per table type.

## Decision
Hybrid, in `scrape/pdf_extract.py`:
- **Tables:** `find_tables()` with default (ruled) settings; cells are mapped to columns by
  header text, not position. The BASE SIZE column is mapped to an explicit discard role, and a
  cell there that does not look like a base size is reported as unclaimed.
- **Everything outside tables:** text lines from word coordinates on the page filtered to chars
  outside every table box. These feed the title/date/heading/footer ignore rules and page notes.
- **Stray check:** words whose centre is inside a table box but in no cell are kept and
  reported as unclaimed.
- Text only; font style (bold, italic, small caps) is not read.
- Parsing runs on a PDF-independent `PageLayout`, so all rules are tested in CI from
  committed synthetic JSON. Only the pdfplumber adapter needs the real PDF.

## Consequences
- Depends on tables being ruled. A table pdfplumber does not detect leaves its text outside
  tables. Guard: free text containing two bare integers in a row (`1 140`, unit size then
  points) is reported as unclaimed ("missed table?"), not stored as a page note. A page with no
  recognized table is reported as an unknown page type.
- A row is rejected (unclaimed), never guessed, when unit size or points is not an integer.
- pdfplumber returns U+0007 in some cells; normalization handles it (trap T-011).
- If the full-PDF run shows layouts this cannot read, revisit with explicit `table_settings`
  before switching method.
