"""Faction pages (Heroes, Units, Enhancements tables) -> heroes.csv, units.csv, enhancements.csv.

Parsing works on PageLayout (layout.py), so it is testable without a PDF. Every piece of text on
a faction page ends up in exactly one place: a table row, an explicit ignore rule (page title,
date, heading, footer page number, table header row, base-size column), page_notes, or the
page's unclaimed list. Nothing is dropped silently.
"""

from __future__ import annotations

import argparse
import io
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from aos_validator.scrape.army_names import SharedBattletome, load_shared_battletomes
from aos_validator.scrape.layout import PageLayout, TableBlock, TextLine
from aos_validator.scrape.normalize import match_key, normalize_text, slug
from aos_validator.scrape.schema import (
    ENHANCEMENTS,
    HEROES,
    PAGE_NOTES,
    UNITS,
    Row,
    make_enh_id,
    make_unit_id,
    read_csv,
    validate_rows,
    write_csv,
)

# Page types
FACTION_UNITS = "faction_units"
FACTION_ENHANCEMENTS = "faction_enhancements"
FACTION_MIXED = "faction_mixed"
REGIMENTS_OF_RENOWN = "regiments_of_renown"
WARHAMMER_LEGENDS = "warhammer_legends"
UNKNOWN = "unknown"
FACTION_TYPES = frozenset({FACTION_UNITS, FACTION_ENHANCEMENTS, FACTION_MIXED})

PAGE_TITLE = "battle profiles"
RENOWN_HEADING = "regiments of renown"
# Warhammer Legends pages hold retired units and are not tracked (developer, 2026-12-22).
LEGENDS_HEADING_PREFIX = "warhammer legends"
VARIANT_PREFIXES = ("Scourge of Aqshy",)
IGNORED_SYMBOLS = frozenset({"®", "©", "™"})
FOOTER_ZONE = 0.9  # lines below this fraction of the page height are footer candidates

_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        "january february march april may june july august september october november "
        "december".split()
    )
}
_DATE_LINE = re.compile(r"^([a-z]+) (\d{4})$")
_INTEGER = re.compile(r"^\d+$")
# One base size: "32mm", "28.5mm", "120 × 92mm", optional model count "[3]".
_BASE_ITEM = r"\d+(?:\.\d+)?(?:\s*[×x]\s*\d+(?:\.\d+)?)?\s*mm(?:\s*\[\d+\])?"
_BASE_LIST = rf"{_BASE_ITEM}(?:\s*(?:,|\bor\b)\s*{_BASE_ITEM})*"
# Seen in the full PDF (trap T-018): "60 × 35mm. Champion is 40mm." and "Use model".
_BASE_MODEL_NOTE = rf"\.\s*[A-Z][A-Za-z' -]* is {_BASE_ITEM}"
_BASE_SIZE = re.compile(
    rf"^(?:{_BASE_LIST}(?:{_BASE_MODEL_NOTE})*\.?|[Uu]se model)$",
)
# Free text with two bare integers in a row ("1 140" = unit size, points) is probably a table
# row the table detector missed; it is reported as unclaimed instead of becoming a page note.
_LOOKS_LIKE_ROW = re.compile(r"(?<![\d.-])\d+ \d+(?![\d.-])")
_SOURCE_NAME = re.compile(r"^[^:]+:\s*(.+)$")  # "Battletome: Sylvaneth" -> "Sylvaneth"

# Table kinds, keyed by the first header cell; header cells are matched without spaces/case.
HEROES_TABLE = "heroes"
UNITS_TABLE = "units"
ENHANCEMENTS_TABLE = "enhancements"
BASE_SIZE = "base_size"  # column role that is recognized and discarded
UNIVERSAL_TABLE = "universal"  # NAME | POINTS | NOTES, under a "UNIVERSAL ..." title line
_TABLE_KIND = {
    "heroes": HEROES_TABLE,
    "units": UNITS_TABLE,
    "type": ENHANCEMENTS_TABLE,
    "name": UNIVERSAL_TABLE,
}

# Universal enhancements can be taken by any faction, so they are not tagged with the faction
# whose page they are printed on (developer decision, 2026-12-22; full PDF p58).
# Title line (match key) -> (enhancement_type, source). Unknown titles stay unclaimed.
UNIVERSAL_ARMY = "Universal"
UNIVERSAL_TITLES = {
    "universal manifestation lores": ("Manifestation Lore", "Universal Manifestation Lores"),
}
_COLUMN_ROLES: dict[str, dict[str, str]] = {
    HEROES_TABLE: {
        "heroes": "name",
        "unitsize": "unit_size",
        "points": "points",
        "regimentoptions": "regiment_options",
        "notes": "notes",
        "basesize": BASE_SIZE,
    },
    UNITS_TABLE: {
        "units": "name",
        "unitsize": "unit_size",
        "points": "points",
        "relevantkeywords": "keywords",
        "notes": "notes",
        "basesize": BASE_SIZE,
    },
    ENHANCEMENTS_TABLE: {"type": "type", "name": "name", "points": "points", "notes": "source"},
    UNIVERSAL_TABLE: {"name": "name", "points": "points", "notes": "notes"},
}
_REQUIRED_ROLES = {
    HEROES_TABLE: frozenset({"name", "unit_size", "points", "regiment_options"}),
    UNITS_TABLE: frozenset({"name", "unit_size", "points"}),
    ENHANCEMENTS_TABLE: frozenset({"type", "name", "points", "source"}),
    UNIVERSAL_TABLE: frozenset({"name", "points"}),
}
_INT_ROLES = ("unit_size", "points")


@dataclass(frozen=True)
class HeroRecord:
    name: str
    variant: str
    unit_size: int
    points: int
    regiment_options_raw: str
    notes: str


@dataclass(frozen=True)
class UnitRecord:
    name: str
    variant: str
    unit_size: int
    points: int
    keywords: tuple[str, ...]
    notes: str


@dataclass(frozen=True)
class EnhancementRecord:
    enhancement_type: str
    name: str
    points: int
    source: str


@dataclass
class PageResult:
    index: int
    page_type: str = UNKNOWN
    reason: str = ""
    heading: str | None = None
    page_number: int | None = None
    data_version: str | None = None
    heroes: list[HeroRecord] = field(default_factory=list)
    units: list[UnitRecord] = field(default_factory=list)
    enhancements: list[EnhancementRecord] = field(default_factory=list)
    universal: list[EnhancementRecord] = field(default_factory=list)  # army UNIVERSAL_ARMY
    notes: list[str] = field(default_factory=list)
    unclaimed: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def pdf_page(self) -> int:
        """1-based page position in the PDF file."""
        return self.index + 1


@dataclass
class ScrapeOutput:
    pages: list[PageResult]
    heroes: list[Row] = field(default_factory=list)
    units: list[Row] = field(default_factory=list)
    enhancements: list[Row] = field(default_factory=list)
    page_notes: list[Row] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    army_names: dict[str, str] = field(default_factory=dict)  # heading -> display name
    rows_by_page: dict[int, list[Row]] = field(default_factory=dict)

    def pages_rows(self, index: int) -> list[Row]:
        """All hero, unit and enhancement rows produced by the page at this PDF index."""
        return self.rows_by_page.get(index, [])


# --- small helpers -----------------------------------------------------------------------


def _header_key(text: str) -> str:
    return re.sub(r"\s+", "", match_key(text))


def split_variant(name: str) -> tuple[str, str]:
    """'Scourge of Aqshy Treelord Ancient' -> ('Treelord Ancient', 'scourge-of-aqshy')."""
    for prefix in VARIANT_PREFIXES:
        head, rest = name[: len(prefix)], name[len(prefix) :]
        if head.casefold() == prefix.casefold() and rest[:1] in (" ", ":"):
            clean = rest.lstrip(" :")
            if clean:
                return clean, slug(prefix)
    return name, ""


def data_version_from(line: str) -> str | None:
    """'NOVEMBER 2026' -> '2026-11'."""
    match = _DATE_LINE.match(match_key(line))
    if match and match.group(1) in _MONTHS:
        return f"{match.group(2)}-{_MONTHS[match.group(1)]:02d}"
    return None


def is_base_size(text: str) -> bool:
    return bool(_BASE_SIZE.match(text))


def _row_text(cells: Iterable[str]) -> str:
    return " | ".join(t for t in (normalize_text(c) for c in cells) if t)


# --- page chrome: title, date, heading, footer, free text --------------------------------


@dataclass
class _Chrome:
    has_title: bool = False
    data_version: str | None = None
    heading: str | None = None
    page_number: int | None = None
    before_heading: list[str] = field(default_factory=list)  # unexpected header-zone text
    # free text below the heading (normalized): page notes or table titles
    after_heading: list[TextLine] = field(default_factory=list)


def _read_chrome(layout: PageLayout) -> _Chrome:
    chrome = _Chrome()
    lines = sorted(layout.lines, key=lambda ln: ln.top)
    footer = _footer_line(lines, layout.height)
    if footer is not None:
        chrome.page_number = int(normalize_text(footer.text))
    for line in lines:
        text = normalize_text(line.text)
        if not text or line is footer or text in IGNORED_SYMBOLS:
            continue
        if chrome.heading is not None:
            chrome.after_heading.append(TextLine(text, line.top, line.bottom))
        elif not chrome.has_title and match_key(text) == PAGE_TITLE:
            chrome.has_title = True
        elif chrome.has_title and chrome.data_version is None and data_version_from(text):
            chrome.data_version = data_version_from(text)
        elif chrome.has_title:
            chrome.heading = text
        else:
            chrome.before_heading.append(text)
    return chrome


def _footer_line(lines: list[TextLine], height: float) -> TextLine | None:
    candidates = [
        ln
        for ln in lines
        if ln.top >= height * FOOTER_ZONE and _INTEGER.match(normalize_text(ln.text))
    ]
    return candidates[-1] if candidates else None


# --- tables ------------------------------------------------------------------------------


def _table_kind(table: TableBlock) -> tuple[str | None, list[str | None]]:
    """Return (kind, role per column) or (None, []) for an unrecognized table."""
    if not table.rows:
        return None, []
    header = [_header_key(c) for c in table.rows[0]]
    kind = _TABLE_KIND.get(header[0]) if header else None
    if kind is None:
        return None, []
    roles = [_COLUMN_ROLES[kind].get(h) for h in header]
    if not _REQUIRED_ROLES[kind] <= {r for r in roles if r}:
        return None, []
    return kind, roles


def _title_above(table: TableBlock, lines: Sequence[TextLine]) -> TextLine | None:
    """The free-text line closest above the table, if any."""
    above = [ln for ln in lines if ln.bottom <= table.top + 1]
    return max(above, key=lambda ln: ln.top) if above else None


def _parse_table(
    table: TableBlock,
    kind: str,
    roles: list[str | None],
    page: PageResult,
    universal: tuple[str, str] | None = None,
) -> None:
    header = table.rows[0]
    header_keys = [_header_key(c) for c in header]
    for col, role in enumerate(roles):
        if role is None:
            page.unclaimed.append(f"unknown column {normalize_text(header[col])!r} in {kind} table")
    for stray in table.stray:
        if normalize_text(stray):
            page.unclaimed.append(f"text inside {kind} table but in no cell: {stray}")

    for cells in table.rows[1:]:
        if [_header_key(c) for c in cells] == header_keys:
            continue  # repeated header row
        values: dict[str, str] = {}
        for col, cell in enumerate(cells):
            text = normalize_text(cell)
            role = roles[col] if col < len(roles) else None
            if not text:
                continue
            if role is None:
                column = normalize_text(header[col]) if col < len(header) else f"#{col + 1}"
                page.unclaimed.append(f"unknown column {column!r}: {text}")
            elif role == BASE_SIZE:
                if not is_base_size(text):
                    page.unclaimed.append(f"base-size cell not recognized: {text}")
            else:
                values[role] = text
        if not values:
            continue  # empty row (or only a discarded base size)
        if not values.get("name"):
            page.unclaimed.append(f"{kind} row without a name: {_row_text(cells)}")
            continue
        bad = [r for r in _INT_ROLES if r in values and not _INTEGER.match(values[r])]
        if bad:
            page.unclaimed.append(
                f"{kind} row rejected, {', '.join(bad)} not an integer: {_row_text(cells)}"
            )
            continue
        if universal is not None:
            enhancement_type, source = universal
            if values.get("notes"):
                page.unclaimed.append(f"universal row has unexpected notes: {_row_text(cells)}")
            page.universal.append(
                EnhancementRecord(enhancement_type, values["name"], int(values["points"]), source)
            )
            continue
        _add_record(kind, values, page)


def _add_record(kind: str, values: dict[str, str], page: PageResult) -> None:
    if kind == ENHANCEMENTS_TABLE:
        page.enhancements.append(
            EnhancementRecord(
                enhancement_type=values["type"],
                name=values["name"],
                points=int(values["points"]),
                source=values["source"],
            )
        )
        return
    name, variant = split_variant(values["name"])
    if kind == HEROES_TABLE:
        page.heroes.append(
            HeroRecord(
                name=name,
                variant=variant,
                unit_size=int(values["unit_size"]),
                points=int(values["points"]),
                regiment_options_raw=values.get("regiment_options", ""),
                notes=values.get("notes", ""),
            )
        )
    else:
        keywords = tuple(k.strip() for k in values.get("keywords", "").split(",") if k.strip())
        page.units.append(
            UnitRecord(
                name=name,
                variant=variant,
                unit_size=int(values["unit_size"]),
                points=int(values["points"]),
                keywords=keywords,
                notes=values.get("notes", ""),
            )
        )


# --- one page ----------------------------------------------------------------------------


def parse_page(layout: PageLayout) -> PageResult:
    page = PageResult(index=layout.index)
    chrome = _read_chrome(layout)
    page.heading = chrome.heading
    page.page_number = chrome.page_number
    page.data_version = chrome.data_version

    if not chrome.has_title:
        page.reason = "no 'BATTLE PROFILES' title"
        return page
    if chrome.heading is not None and match_key(chrome.heading) == RENOWN_HEADING:
        page.page_type = REGIMENTS_OF_RENOWN
        page.reason = "Regiments of Renown: scraped in a later phase"
        return page
    if chrome.heading is not None and match_key(chrome.heading).startswith(LEGENDS_HEADING_PREFIX):
        page.page_type = WARHAMMER_LEGENDS
        page.reason = "Warhammer Legends: retired units, not scraped"
        return page

    # Universal tables are recognized only under a known title line, which they then use up.
    kinds: list[tuple[TableBlock, str | None, list[str | None], tuple[str, str] | None]] = []
    titled: dict[int, str] = {}  # table position -> title text, for unclaimed messages
    used_lines: set[int] = set()
    for position, table in enumerate(layout.tables):
        kind, roles = _table_kind(table)
        universal = None
        if kind == UNIVERSAL_TABLE:
            title = _title_above(table, chrome.after_heading)
            if title is not None:
                used_lines.add(id(title))
                titled[position] = title.text
                universal = UNIVERSAL_TITLES.get(match_key(title.text))
            if universal is None:
                kind, roles = None, []
        kinds.append((table, kind, roles, universal))
    known = {kind for _, kind, _, _ in kinds if kind}
    if not known:
        headers = [_row_text(t.rows[0]) for t in layout.tables if t.rows]
        page.reason = f"heading {chrome.heading!r} has no Heroes, Units or Enhancements table" + (
            f" (tables: {headers})" if headers else ""
        )
        return page
    has_units = bool(known & {HEROES_TABLE, UNITS_TABLE})
    has_enh = bool(known & {ENHANCEMENTS_TABLE, UNIVERSAL_TABLE})
    page.page_type = (
        FACTION_MIXED
        if has_units and has_enh
        else FACTION_UNITS
        if has_units
        else FACTION_ENHANCEMENTS
    )

    for text in chrome.before_heading:
        page.unclaimed.append(f"text above the page title: {text}")
    for line in chrome.after_heading:
        if id(line) in used_lines:
            continue  # title of a universal table
        if _LOOKS_LIKE_ROW.search(line.text):
            page.unclaimed.append(f"free text looks like a table row (missed table?): {line.text}")
        else:
            page.notes.append(line.text)
    for position, (table, kind, roles, universal) in enumerate(kinds):
        if kind is None:
            label = "unrecognized table"
            if position in titled:
                label += f" (title {titled[position]!r})"
            for cells in table.rows:
                page.unclaimed.append(f"{label}: {_row_text(cells)}")
            for stray in table.stray:
                page.unclaimed.append(f"{label}: {stray}")
        else:
            _parse_table(table, kind, roles, page, universal)

    if chrome.heading is None:
        page.problems.append("no faction heading below the page title")
    if chrome.page_number is None:
        page.problems.append("no page number in the footer")
    if chrome.data_version is None:
        page.problems.append("no data version (month and year line) below the page title")
    if page.problems:
        _withhold_rows(page)
    return page


def _withhold_rows(page: PageResult) -> None:
    """Rows from a page with problems are not emitted; they stay visible as unclaimed."""
    records: list[HeroRecord | UnitRecord | EnhancementRecord] = [
        *page.heroes,
        *page.units,
        *page.enhancements,
        *page.universal,
    ]
    for record in records:
        page.unclaimed.append(f"row withheld because the page has problems: {record.name}")
    for note in page.notes:
        page.unclaimed.append(f"note withheld because the page has problems: {note}")
    page.heroes, page.units, page.enhancements, page.notes = [], [], [], []
    page.universal = []


# --- all pages -> rows -------------------------------------------------------------------


def resolve_army_names(
    pages: Iterable[PageResult], shared: Sequence[SharedBattletome] = ()
) -> tuple[dict[str, str], list[str]]:
    """Map each faction heading to its display name.

    Headings are printed in capitals. The display case is taken from, in order:
    1. an enhancement source such as "Battletome: Daughters of Khaine" whose name matches
       the heading (casefolded);
    2. a shared-battletome entry (config/army_names.json) naming the army, provided that
       entry's source appears on this army's own pages.
    Otherwise the heading is kept as printed and a warning is returned (no guessing).
    """
    pages = list(pages)
    candidates: dict[str, str] = {}
    sources_by_heading: dict[str, set[str]] = {}
    for page in pages:
        for enh in page.enhancements:
            if page.heading is not None:
                sources_by_heading.setdefault(page.heading, set()).add(match_key(enh.source))
            match = _SOURCE_NAME.match(enh.source)
            if match:
                candidates.setdefault(match_key(match.group(1)), normalize_text(match.group(1)))
    names: dict[str, str] = {}
    warnings: list[str] = []
    for page in pages:
        heading = page.heading
        if page.page_type not in FACTION_TYPES or heading is None or heading in names:
            continue
        display = candidates.get(match_key(heading))
        if display is None:
            display, warning = _shared_name(heading, sources_by_heading.get(heading, set()), shared)
            if warning:
                warnings.append(warning)
        names[heading] = display
    return names, warnings


def _shared_name(
    heading: str, sources: set[str], shared: Sequence[SharedBattletome]
) -> tuple[str, str | None]:
    key = match_key(heading)
    for entry in shared:
        for army in entry.armies:
            if match_key(army) != key:
                continue
            if match_key(entry.source) in sources:
                return army, None
            return heading, (
                f"army {heading!r}: config/army_names.json says it cites {entry.source!r}, "
                "but no enhancement on its pages does; using the heading as printed"
            )
    return heading, (
        f"army {heading!r}: no 'Battletome: <name>' source matches the heading and "
        "config/army_names.json has no entry; using the heading as printed"
    )


def build_output(
    pages: list[PageResult], shared: Sequence[SharedBattletome] | None = None
) -> ScrapeOutput:
    """shared=None loads config/army_names.json; pass [] to use no config."""
    if shared is None:
        shared = load_shared_battletomes()
    out = ScrapeOutput(pages=pages)
    out.army_names, out.warnings = resolve_army_names(pages, shared)
    versions = {p.data_version for p in pages if p.page_type in FACTION_TYPES and p.data_version}
    if len(versions) > 1:
        out.warnings.append(f"pages disagree on the data version: {sorted(versions)}")
    for page in pages:
        if page.page_type not in FACTION_TYPES or page.problems or page.heading is None:
            continue
        assert page.page_number is not None and page.data_version is not None
        army = out.army_names[page.heading]
        common: Row = {"page": page.page_number, "data_version": page.data_version}
        page_rows = out.rows_by_page.setdefault(page.index, [])
        for hero in page.heroes:
            row: Row = {
                "unit_id": make_unit_id(army, hero.name, hero.variant),
                "army": army,
                "name": hero.name,
                "variant": hero.variant,
                "unit_size": hero.unit_size,
                "points": hero.points,
                "regiment_options_raw": hero.regiment_options_raw,
                "notes": hero.notes,
                **common,
            }
            out.heroes.append(row)
            page_rows.append(row)
        for unit in page.units:
            row = {
                "unit_id": make_unit_id(army, unit.name, unit.variant),
                "army": army,
                "name": unit.name,
                "variant": unit.variant,
                "unit_size": unit.unit_size,
                "points": unit.points,
                "keywords": "|".join(unit.keywords),
                "notes": unit.notes,
                **common,
            }
            out.units.append(row)
            page_rows.append(row)
        tagged = [(army, e) for e in page.enhancements]
        tagged += [(UNIVERSAL_ARMY, e) for e in page.universal]
        for enh_army, enh in tagged:
            row = {
                "enh_id": make_enh_id(enh_army, enh.enhancement_type, enh.name, enh.source),
                "army": enh_army,
                "enhancement_type": enh.enhancement_type,
                "name": enh.name,
                "points": enh.points,
                "source": enh.source,
                **common,
            }
            out.enhancements.append(row)
            page_rows.append(row)
        for note in page.notes:
            out.page_notes.append({"page": page.page_number, "army": army, "text": note})
    return out


def scrape_layouts(
    layouts: Iterable[PageLayout], shared: Sequence[SharedBattletome] | None = None
) -> ScrapeOutput:
    return build_output([parse_page(layout) for layout in layouts], shared)


# --- CLI ---------------------------------------------------------------------------------

EXIT_CLEAN, EXIT_ATTENTION, EXIT_SCHEMA = 0, 1, 2


def run(
    layouts: Iterable[PageLayout],
    out_dir: Path,
    source: str,
    report_path: Path | None = None,
) -> tuple[str, int]:
    """Scrape, validate all four outputs, write them (only if all are valid), report."""
    from aos_validator.scrape.report import format_report  # report imports this module

    out = scrape_layouts(layouts)
    outputs = (
        (HEROES, out.heroes),
        (UNITS, out.units),
        (ENHANCEMENTS, out.enhancements),
        (PAGE_NOTES, out.page_notes),
    )
    errors = [e for schema, rows in outputs for e in validate_rows(schema, rows)]
    written: dict[str, int] | None = None
    if not errors:
        written = {}
        for schema, rows in outputs:
            path = out_dir / schema.file_name
            write_csv(schema, rows, path)
            written[str(path)] = len(read_csv(schema, path))  # re-read: validates the file
    report, clean = format_report(out, source, written=written, schema_errors=errors)
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8", newline="\n")
    code = EXIT_SCHEMA if errors else EXIT_CLEAN if clean else EXIT_ATTENTION
    return report, code


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m aos_validator.scrape.faction_pages",
        description="Scrape Battle Profiles faction pages into heroes/units/enhancements CSVs.",
    )
    parser.add_argument("pdf", type=Path, help="Battle Profiles PDF (or a page extract)")
    parser.add_argument("--out", type=Path, default=Path("data"), help="output folder")
    parser.add_argument("--report", type=Path, help="also write the report here (UTF-8)")
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        parser.error(f"PDF not found: {args.pdf}")
    from aos_validator.scrape.pdf_extract import read_layouts

    report, code = run(read_layouts(args.pdf), args.out, args.pdf.name, args.report)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")  # Windows consoles may not be UTF-8
    print(report, end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
