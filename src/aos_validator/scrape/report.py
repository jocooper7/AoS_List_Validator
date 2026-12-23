"""Scrape reports: duplicate names across armies and the per-page / summary text report."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from aos_validator.scrape.faction_pages import FACTION_TYPES, ScrapeOutput
from aos_validator.scrape.normalize import match_key
from aos_validator.scrape.schema import Row

# Names expected in more than one army, each army with its own points.
# Nagash, Kragnos: phase 1 task spec. Gaunt Summoner (both profiles): developer, 2026-12-22,
# after the full-PDF run found them in Disciples of Tzeentch and Slaves to Darkness.
EXPECTED_CROSS_ARMY_NAMES = frozenset(
    {
        "Nagash, Supreme Lord of the Undead",
        "Kragnos, the End of Empires",
        "Gaunt Summoner",
        "Gaunt Summoner on Disc of Tzeentch",
    }
)
_EXPECTED_KEYS = {match_key(n) for n in EXPECTED_CROSS_ARMY_NAMES}
_MAX_TEXT = 100


@dataclass(frozen=True)
class DuplicateName:
    name: str
    armies: tuple[str, ...]
    expected: bool


def duplicate_names(rows: Iterable[Row]) -> list[DuplicateName]:
    """Every unit or hero name (casefolded) that appears in more than one army."""
    armies: dict[str, set[str]] = defaultdict(set)
    display: dict[str, str] = {}
    for row in rows:
        key = match_key(str(row["name"]))
        armies[key].add(str(row["army"]))
        display.setdefault(key, str(row["name"]))
    return [
        DuplicateName(
            name=display[key],
            armies=tuple(sorted(armies[key], key=str.casefold)),
            expected=key in _EXPECTED_KEYS,
        )
        for key in sorted(armies)
        if len(armies[key]) > 1
    ]


def _short(text: str) -> str:
    return text if len(text) <= _MAX_TEXT else text[: _MAX_TEXT - 3] + "..."


def format_report(
    out: ScrapeOutput,
    source: str,
    written: Mapping[str, int] | None = None,
    schema_errors: Iterable[str] = (),
) -> tuple[str, bool]:
    """Return (report text, clean?). Clean = no unclaimed text, problems, warnings or errors."""
    schema_errors = list(schema_errors)
    lines: list[str] = [f"Faction pages scrape: {source} ({len(out.pages)} PDF pages)", ""]

    lines.append("PAGES")
    lines.append(
        f"{'pdf':>4} {'printed':>7}  {'type':<21} {'army / heading':<28}"
        f" {'heroes':>6} {'units':>5} {'enh':>4} {'notes':>5} {'unclaimed':>9}"
    )
    for page in out.pages:
        label = out.army_names.get(page.heading or "", page.heading or "-")
        printed = str(page.page_number) if page.page_number is not None else "-"
        lines.append(
            f"{page.pdf_page:>4} {printed:>7}  {page.page_type:<21} {_short(label)[:28]:<28}"
            f" {len(page.heroes):>6} {len(page.units):>5} {len(page.enhancements):>4}"
            f" {len(page.notes):>5} {len(page.unclaimed):>9}"
        )

    flagged = [p for p in out.pages if p.unclaimed or p.problems]
    if flagged:
        lines += ["", "UNCLAIMED TEXT AND PAGE PROBLEMS"]
        for page in flagged:
            lines.append(f"  pdf {page.pdf_page} (printed {page.page_number or '-'}):")
            lines += [f"    problem: {p}" for p in page.problems]
            lines += [f"    unclaimed: {_short(u)}" for u in page.unclaimed]

    lines += ["", "SUMMARY"]
    types = Counter(p.page_type for p in out.pages)
    lines.append("page types: " + ", ".join(f"{t}={n}" for t, n in sorted(types.items())))
    unknown = [p for p in out.pages if p.page_type == "unknown"]
    lines.append(
        "unclassified pages: "
        + ("; ".join(f"pdf {p.pdf_page} ({_short(p.reason)})" for p in unknown) or "none")
    )
    total_unclaimed = sum(len(p.unclaimed) for p in out.pages)
    lines.append(f"unclaimed lines: {total_unclaimed}")
    lines.append(f"page problems: {sum(len(p.problems) for p in out.pages)}")
    lines.append(f"page notes: {len(out.page_notes)} (free text kept in page_notes.csv)")

    lines.append("rows per faction:")
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for table, rows in (
        ("heroes", out.heroes),
        ("units", out.units),
        ("enhancements", out.enhancements),
    ):
        for row in rows:
            counts[str(row["army"])][table] += 1
    for page in out.pages:  # factions whose pages produced no rows still get a line
        if page.page_type in FACTION_TYPES and page.heading:
            counts.setdefault(out.army_names.get(page.heading, page.heading), Counter())
    for army in sorted(counts, key=str.casefold):
        c = counts[army]
        lines.append(
            f"  {army}: heroes {c['heroes']}, units {c['units']}, enhancements {c['enhancements']}"
        )
    lines.append(
        f"  TOTAL: heroes {len(out.heroes)}, units {len(out.units)}, "
        f"enhancements {len(out.enhancements)}, factions {len(counts)}"
    )

    duplicates = duplicate_names(out.heroes + out.units)
    lines.append("duplicate names across armies:")
    for dup in duplicates:
        status = "ok" if dup.expected else "WARNING"
        lines.append(f"  {status:<8} {dup.name}: {', '.join(dup.armies)}")
    if not duplicates:
        lines.append("  none")
    found = {match_key(d.name) for d in duplicates}
    for name in sorted(EXPECTED_CROSS_ARMY_NAMES):
        if match_key(name) not in found:
            lines.append(f"  allowlisted name not found in 2+ armies: {name}")
    unexpected = [d for d in duplicates if not d.expected]

    lines.append(f"warnings: {len(out.warnings)}")
    lines += [f"  {_short(w)}" for w in out.warnings]
    if schema_errors:
        lines.append(f"schema errors: {len(schema_errors)} (no CSV written)")
        lines += [f"  {e}" for e in schema_errors]
    if written is not None:
        lines.append("written:")
        lines += [f"  {path} ({n} rows)" for path, n in written.items()]

    reasons = []
    if total_unclaimed:
        reasons.append(f"{total_unclaimed} unclaimed")
    if any(p.problems for p in out.pages):
        reasons.append("page problems")
    if out.warnings:
        reasons.append(f"{len(out.warnings)} warnings")
    if unexpected:
        reasons.append(f"{len(unexpected)} unexpected duplicate names")
    if schema_errors:
        reasons.append("schema errors")
    lines += [
        "",
        "STATUS: CLEAN" if not reasons else f"STATUS: NEEDS ATTENTION ({', '.join(reasons)})",
    ]
    return "\n".join(lines) + "\n", not reasons
