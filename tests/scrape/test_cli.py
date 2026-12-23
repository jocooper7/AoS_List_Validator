"""CLI, CSV output, page notes and the duplicate-name report."""

import os
from dataclasses import replace
from pathlib import Path

import pytest

from aos_validator.scrape.faction_pages import ScrapeOutput, main, run, scrape_layouts
from aos_validator.scrape.layout import layouts_from_json
from aos_validator.scrape.pdf_extract import read_layouts
from aos_validator.scrape.report import EXPECTED_CROSS_ARMY_NAMES, duplicate_names
from aos_validator.scrape.schema import ENHANCEMENTS, HEROES, PAGE_NOTES, UNITS, read_csv

SYNTHETIC = Path(__file__).parents[1] / "fixtures" / "synthetic"
REAL = Path(__file__).parents[1] / "fixtures" / "real"
OUTPUT_FILES = ("heroes.csv", "units.csv", "enhancements.csv", "page_notes.csv")
NAGASH = "Nagash, Supreme Lord of the Undead"
KRAGNOS = "Kragnos, the End of Empires"


def synthetic_layouts(name: str = "faction_pages.json"):  # type: ignore[no-untyped-def]
    return layouts_from_json(SYNTHETIC / name)


# --- duplicate-name report ---------------------------------------------------------------


def test_allowlist_is_exactly_the_known_cross_army_heroes() -> None:
    assert EXPECTED_CROSS_ARMY_NAMES == frozenset(
        {NAGASH, KRAGNOS, "Gaunt Summoner", "Gaunt Summoner on Disc of Tzeentch"}
    )


def test_duplicate_name_report() -> None:
    out = scrape_layouts(synthetic_layouts())
    report = {d.name: d for d in duplicate_names(out.heroes + out.units)}
    assert set(report) == {NAGASH, "Wandering Hermit"}
    assert report[NAGASH].expected is True
    assert report[NAGASH].armies == ("ASHEN HOST", "Gloomwood Wardens")
    assert report["Wandering Hermit"].expected is False


def test_variant_of_same_unit_in_one_army_is_not_a_duplicate() -> None:
    out = scrape_layouts(synthetic_layouts())
    names = {d.name for d in duplicate_names(out.heroes + out.units)}
    assert "Bark Sentry" not in names


# --- run(): writes CSVs and returns a report ---------------------------------------------


def test_run_writes_all_csvs_that_read_back_valid(tmp_path: Path) -> None:
    report, code = run(synthetic_layouts(), tmp_path, source="synthetic.json")
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(OUTPUT_FILES)
    heroes = read_csv(HEROES, tmp_path / "heroes.csv")
    assert len(heroes) == 8
    assert len(read_csv(UNITS, tmp_path / "units.csv")) == 6
    assert len(read_csv(ENHANCEMENTS, tmp_path / "enhancements.csv")) == 9  # 7 + 2 universal
    notes = read_csv(PAGE_NOTES, tmp_path / "page_notes.csv")
    assert [(n["page"], n["army"]) for n in notes] == [(3, "Gloomwood Wardens")]
    assert any(h["name"] == NAGASH for h in heroes)
    # The synthetic data has warnings (unmatched army heading, unexpected duplicate name).
    assert code == 1


def test_report_contents(tmp_path: Path) -> None:
    report, _ = run(synthetic_layouts(), tmp_path, source="synthetic.json")
    for expected in (
        "page types: faction_enhancements=1, faction_units=2, regiments_of_renown=1, unknown=1, "
        "warhammer_legends=1",
        "unclassified pages: pdf 4",
        "unclaimed lines: 0",
        "page notes: 1",
        "Gloomwood Wardens: heroes 6, units 5, enhancements 7",
        "ASHEN HOST: heroes 2, units 1, enhancements 0",
        "Universal: heroes 0, units 0, enhancements 2",
        f"ok       {NAGASH}: ASHEN HOST, Gloomwood Wardens",
        "WARNING  Wandering Hermit: ASHEN HOST, Gloomwood Wardens",
        f"allowlisted name not found in 2+ armies: {KRAGNOS}",
        "STATUS: NEEDS ATTENTION",
    ):
        assert expected in report, f"missing {expected!r} in:\n{report}"


def test_problem_pages_are_listed_and_status_needs_attention(tmp_path: Path) -> None:
    report, code = run(synthetic_layouts("faction_pages_problems.json"), tmp_path, source="x")
    assert code == 1
    assert "unclaimed lines: " in report and "unclaimed lines: 0" not in report
    assert "1OO" in report
    assert "no page number in the footer" in report


def test_schema_error_writes_nothing(tmp_path: Path) -> None:
    layouts = synthetic_layouts()
    first = layouts[0]
    heroes = first.tables[0]
    doubled = replace(heroes, rows=(*heroes.rows, heroes.rows[3]))  # Bark Sentry twice
    layouts[0] = replace(first, tables=(doubled, *first.tables[1:]))
    report, code = run(layouts, tmp_path, source="x")
    assert code == 2
    assert "duplicate unit_id 'gloomwood-wardens--bark-sentry'" in report
    assert list(tmp_path.iterdir()) == []


def test_report_file_is_utf8(tmp_path: Path) -> None:
    layouts = synthetic_layouts("faction_pages_problems.json")
    report, _ = run(layouts, tmp_path / "out", source="x", report_path=tmp_path / "r.txt")
    assert (tmp_path / "r.txt").read_text(encoding="utf-8") == report


# --- real PDFs ---------------------------------------------------------------------------


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_cli_on_sylvaneth_pages(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(REAL / "Sylvaneth.pdf"), "--out", str(tmp_path)])
    printed = capsys.readouterr().out
    assert "Sylvaneth: heroes 11, units 12, enhancements 20" in printed
    assert "STATUS: CLEAN" in printed
    assert code == 0
    assert len(read_csv(UNITS, tmp_path / "units.csv")) == 12
    assert read_csv(PAGE_NOTES, tmp_path / "page_notes.csv") == []


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_cli_on_dok_pages_writes_page_note(tmp_path: Path) -> None:
    assert main([str(REAL / "Daughters_of_Khaine.pdf"), "--out", str(tmp_path)]) == 0
    notes = read_csv(PAGE_NOTES, tmp_path / "page_notes.csv")
    assert [(n["page"], n["army"]) for n in notes] == [(8, "Daughters of Khaine")]


@pytest.fixture(scope="module")
def full_out() -> ScrapeOutput:
    path = Path(os.environ.get("AOS_FULL_PDF", REAL / "full_data.pdf"))
    return scrape_layouts(read_layouts(path))


@pytest.mark.full_pdf
def test_allowlisted_heroes_appear_in_at_least_two_armies(full_out: ScrapeOutput) -> None:
    for name in sorted(EXPECTED_CROSS_ARMY_NAMES):
        armies = {r["army"] for r in full_out.heroes if r["name"] == name}
        assert len(armies) >= 2, f"{name}: {sorted(map(str, armies))}"


@pytest.mark.full_pdf
def test_full_pdf_army_names_resolve_without_warnings(full_out: ScrapeOutput) -> None:
    armies = {str(r["army"]) for r in full_out.heroes + full_out.units + full_out.enhancements}
    assert {"Ironjawz", "Kruleboyz"} <= armies
    assert not any(a.isupper() for a in armies), sorted(armies)
    assert full_out.warnings == []
    assert not any(p.page_type == "warhammer_legends" and p.enhancements for p in full_out.pages)


@pytest.mark.full_pdf
def test_full_pdf_universal_manifestation_lores(full_out: ScrapeOutput) -> None:
    universal = [r for r in full_out.enhancements if r["army"] == "Universal"]
    assert {(r["name"], r["points"]) for r in universal} == {
        ("Krondspine Incarnate", 0),
        ("Forbidden Power", 20),
        ("Morbid Conjuration", 20),
        ("Aetherwrought Machineries", 0),
        ("Primal Energy", 10),
        ("Twilit Sorceries", 0),
    }
    assert {r["enhancement_type"] for r in universal} == {"Manifestation Lore"}
    behemat = {r["name"] for r in full_out.enhancements if r["army"] == "Sons of Behemat"}
    assert not behemat & {r["name"] for r in universal}
    assert not any("UNIVERSAL" in str(n["text"]).upper() for n in full_out.page_notes)


@pytest.mark.full_pdf
def test_full_pdf_has_no_unclaimed_text(full_out: ScrapeOutput) -> None:
    unclaimed = [(p.pdf_page, u) for p in full_out.pages for u in p.unclaimed]
    assert unclaimed == []
