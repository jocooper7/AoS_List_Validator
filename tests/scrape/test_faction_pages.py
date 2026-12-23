"""Faction-page parsing on committed synthetic layouts (runs in CI, no PDF needed)."""

from dataclasses import replace
from pathlib import Path

import pytest

from aos_validator.scrape.faction_pages import (
    ScrapeOutput,
    is_base_size,
    parse_page,
    scrape_layouts,
)
from aos_validator.scrape.layout import TextLine, layouts_from_json
from aos_validator.scrape.schema import ENHANCEMENTS, HEROES, PAGE_NOTES, UNITS, Row, validate_rows

SYNTHETIC = Path(__file__).parents[1] / "fixtures" / "synthetic"
GLOOM = "Gloomwood Wardens"


@pytest.fixture(scope="module")
def out() -> ScrapeOutput:
    return scrape_layouts(layouts_from_json(SYNTHETIC / "faction_pages.json"))


@pytest.fixture(scope="module")
def bad() -> ScrapeOutput:
    return scrape_layouts(layouts_from_json(SYNTHETIC / "faction_pages_problems.json"))


def by_id(rows: list[Row], unit_id: str) -> Row:
    matches = [r for r in rows if r.get("unit_id", r.get("enh_id")) == unit_id]
    assert len(matches) == 1, f"{unit_id}: {len(matches)} matches"
    return matches[0]


def army_rows(rows: list[Row], army: str) -> list[Row]:
    return [r for r in rows if r["army"] == army]


# --- page classification, heading, footer ------------------------------------------------


def test_page_types_are_classified_from_headings(out: ScrapeOutput) -> None:
    assert [p.page_type for p in out.pages] == [
        "faction_units",
        "faction_enhancements",
        "faction_units",
        "unknown",
        "regiments_of_renown",
        "warhammer_legends",
    ]


def test_heading_page_number_and_data_version(out: ScrapeOutput) -> None:
    first = out.pages[0]
    assert first.heading == "GLOOMWOOD WARDENS"
    assert first.page_number == 3
    assert first.data_version == "2026-11"
    assert [p.page_number for p in out.pages] == [3, 4, 5, None, 6, 7]


def test_unknown_renown_and_legends_pages_are_reported_not_scraped(out: ScrapeOutput) -> None:
    for page in out.pages[3:]:
        assert page.heroes == page.units == page.enhancements == []
        assert page.unclaimed == [] and page.notes == []
    assert "CONTENTS" in out.pages[3].reason
    assert "later phase" in out.pages[4].reason
    assert "retired" in out.pages[5].reason


def test_legends_rows_and_enhancements_never_reach_the_output(out: ScrapeOutput) -> None:
    rows = out.heroes + out.units + out.enhancements
    assert not any(r["name"] in ("Old Bark Sentry", "Forgotten Root") for r in rows)
    assert not any("LEGENDS" in str(r["army"]) for r in rows)
    assert not any("LEGENDS" in w for w in out.warnings)


# --- counts and clean-page invariants ---------------------------------------------------


def test_row_counts(out: ScrapeOutput) -> None:
    assert len(army_rows(out.heroes, GLOOM)) == 6
    assert len(army_rows(out.units, GLOOM)) == 5
    assert len(army_rows(out.enhancements, GLOOM)) == 7


def test_clean_fixture_has_no_unclaimed_text_or_problems(out: ScrapeOutput) -> None:
    assert [
        (p.pdf_page, p.unclaimed, p.problems) for p in out.pages if p.unclaimed or p.problems
    ] == []


def test_output_passes_schema_validation(out: ScrapeOutput) -> None:
    assert validate_rows(HEROES, out.heroes) == []
    assert validate_rows(UNITS, out.units) == []
    assert validate_rows(ENHANCEMENTS, out.enhancements) == []
    assert validate_rows(PAGE_NOTES, out.page_notes) == []


# --- army name, identity -----------------------------------------------------------------


def test_army_display_case_comes_from_battletome_source(out: ScrapeOutput) -> None:
    assert {r["army"] for r in out.pages_rows(0)} == {GLOOM}
    assert not any(r["army"] == "GLOOMWOOD WARDENS" for r in out.heroes)


def test_army_without_battletome_source_keeps_heading_and_warns(out: ScrapeOutput) -> None:
    assert {r["army"] for r in out.pages_rows(2)} == {"ASHEN HOST"}
    assert any("ASHEN HOST" in w and "Battletome" in w for w in out.warnings)


def test_name_never_contains_army(out: ScrapeOutput) -> None:
    for row in out.heroes + out.units + out.enhancements:
        assert str(row["army"]).casefold() not in str(row["name"]).casefold()


def test_same_hero_in_two_armies_gives_two_rows(out: ScrapeOutput) -> None:
    nagash = [r for r in out.heroes if r["name"] == "Nagash, Supreme Lord of the Undead"]
    assert {(r["unit_id"], r["points"]) for r in nagash} == {
        ("gloomwood-wardens--nagash-supreme-lord-of-the-undead", 800),
        ("ashen-host--nagash-supreme-lord-of-the-undead", 850),
    }


# --- variant rows, wrapped names ---------------------------------------------------------


def test_scourge_variant_hero(out: ScrapeOutput) -> None:
    base = by_id(out.heroes, "gloomwood-wardens--bark-sentry")
    variant = by_id(out.heroes, "gloomwood-wardens--bark-sentry--scourge-of-aqshy")
    assert (base["name"], base["variant"], base["points"]) == ("Bark Sentry", "", 100)
    assert (variant["name"], variant["variant"], variant["points"]) == (
        "Bark Sentry",
        "scourge-of-aqshy",
        120,
    )
    assert "General's Handbook 2026-27" in str(variant["notes"])


def test_scourge_variant_unit_with_prefix_on_wrapped_line(out: ScrapeOutput) -> None:
    uid = "gloomwood-wardens--thornback-riders-with-bramblelances--scourge-of-aqshy"
    row = by_id(out.units, uid)
    assert row["name"] == "Thornback Riders with Bramblelances"
    assert row["variant"] == "scourge-of-aqshy"
    assert row["points"] == 220


def test_wrapped_names_are_joined(out: ScrapeOutput) -> None:
    names = {r["name"] for r in out.units} | {r["name"] for r in out.heroes}
    assert "Thornback Riders with Bramblelances" in names
    assert "Wandering Hermit" in names
    assert not any("\n" in str(n) or "  " in str(n) for n in names)


# --- hero columns ------------------------------------------------------------------------


def test_regiment_options_keep_all_items(out: ScrapeOutput) -> None:
    row = by_id(out.heroes, "gloomwood-wardens--thorn-mother-voice-of-bark")
    assert row["regiment_options_raw"] == (
        "Moss Guardian (required), 0-1 Grove Warden, Any Gloomwood Wardens"
    )
    assert row["name"] == "Thorn-Mother, Voice of Bark"  # U+0007 removed


def test_any_non_keyword_stays_in_regiment_options_and_heroes_have_no_keywords(
    out: ScrapeOutput,
) -> None:
    row = by_id(out.heroes, "gloomwood-wardens--bark-sentry")
    assert row["regiment_options_raw"] == "Any non-Monster"
    assert "keywords" not in row
    assert all("Monster" not in str(u["keywords"]) for u in out.units)


def test_notes_are_kept_and_normalized(out: ScrapeOutput) -> None:
    guardian = by_id(out.heroes, "gloomwood-wardens--moss-guardian")
    assert guardian["notes"] == "This unit can only be taken in Thorn-Mother's regiment."
    assert guardian["points"] == 0
    hags = by_id(out.units, "gloomwood-wardens--gloom-hags")
    assert hags["notes"] == "This unit will move to Warhammer Legends on 1 June 2027."


# --- unit columns, base size -------------------------------------------------------------


def test_keywords_are_pipe_delimited(out: ScrapeOutput) -> None:
    assert by_id(out.units, "gloomwood-wardens--rootlings")["keywords"] == "Infantry"
    riders = by_id(out.units, "gloomwood-wardens--thornback-riders-with-bramblelances")
    assert riders["keywords"] == "Wildkin|Cavalry"
    assert by_id(out.units, "ashen-host--cinder-wraiths")["keywords"] == ""


def test_multiline_base_size_is_discarded(out: ScrapeOutput) -> None:
    row = by_id(out.units, "gloomwood-wardens--the-mossbound")
    assert row["keywords"] == "Wildkin|Infantry"
    assert row["notes"] == ""
    assert (row["unit_size"], row["points"]) == (8, 160)
    for r in out.heroes + out.units:
        assert not any("mm" in str(v) and k != "notes" for k, v in r.items()), r


@pytest.mark.parametrize(
    ("cell", "recognized"),
    [
        ("32mm", True),
        ("120 × 92mm", True),
        ("40mm [1], 28.5mm [8]", True),
        ("40mm [2], 32mm [3], 28.5mm [3] or 40mm [1], 32mm [4], 28.5mm [3]", True),
        # T-018: forms found in the full PDF (Stormcast p22, Gloomspite p49-50)
        ("60 × 35mm. Champion is 40mm.", True),
        ("Use model", True),
        ("use model", True),
        # still rejected: these would hide real bleed-through
        ("Any Infantry", False),
        ("This unit is 40mm.", False),
        ("Use model 40mm", False),
        ("40mm. See errata", False),
    ],
)
def test_base_size_cell_recognition(cell: str, recognized: bool) -> None:
    assert is_base_size(cell) is recognized


# --- enhancements ------------------------------------------------------------------------


def test_enhancements(out: ScrapeOutput) -> None:
    rows = army_rows(out.enhancements, GLOOM)
    assert {r["enhancement_type"] for r in rows} == {
        "Battle Formation",
        "Heroic Trait",
        "Artefact of Power",
        "Prayer Lore",
        "Boon of Loam",
    }
    crown = [r for r in rows if r["enhancement_type"] == "Artefact of Power"][0]
    assert crown["name"] == "Bark-Crown of the Elder's Grove"
    assert crown["points"] == 10
    assert crown["page"] == 4
    lore = [r for r in rows if r["enhancement_type"] == "Prayer Lore"][0]
    assert lore["name"] == "Lore of the Moss-song"


def test_same_enhancement_name_with_two_sources_gives_two_ids(out: ScrapeOutput) -> None:
    ids = {r["enh_id"] for r in out.enhancements if r["name"] == "Mossheart"}
    assert ids == {
        "gloomwood-wardens--heroic-trait--mossheart--battletome-gloomwood-wardens",
        "gloomwood-wardens--heroic-trait--mossheart--scourge-of-aqshy",
    }


def test_universal_lores_are_not_tagged_with_the_pages_faction(out: ScrapeOutput) -> None:
    # Universal Manifestation Lores sit on a faction's enhancement page but any faction
    # may take them (developer, 2026-12-22): army "Universal", never the page's faction.
    universal = [r for r in out.enhancements if r["army"] == "Universal"]
    assert [(r["name"], r["points"]) for r in universal] == [
        ("Spore Tempest", 0),
        ("Glimmering Wisps", 20),
    ]
    for row in universal:
        assert row["enhancement_type"] == "Manifestation Lore"
        assert row["source"] == "Universal Manifestation Lores"
        assert row["page"] == 4
    assert by_id(
        out.enhancements,
        "universal--manifestation-lore--spore-tempest--universal-manifestation-lores",
    )
    gloom_names = {r["name"] for r in army_rows(out.enhancements, GLOOM)}
    assert "Spore Tempest" not in gloom_names


def test_universal_title_line_is_consumed_not_a_page_note(out: ScrapeOutput) -> None:
    assert not any("UNIVERSAL" in str(n["text"]).upper() for n in out.page_notes)
    assert out.pages[1].unclaimed == []


def test_universal_army_needs_no_heading_or_battletome(out: ScrapeOutput) -> None:
    assert "Universal" not in out.army_names.values()
    assert not any("Universal" in w for w in out.warnings)


def test_name_points_table_without_a_known_universal_title_is_unclaimed(
    bad: ScrapeOutput,
) -> None:
    text = "\n".join(bad.pages[0].unclaimed)
    assert "Untitled Lore" in text  # no title line above it
    assert "Pearl Charm" in text and "UNIVERSAL TIDE CHARMS" in text  # title not in the map
    assert not any(r["army"] == "Universal" for r in bad.enhancements)


# --- page notes --------------------------------------------------------------------------


def test_free_text_footnote_goes_to_page_notes(out: ScrapeOutput) -> None:
    assert out.page_notes == [
        {
            "page": 3,
            "army": GLOOM,
            "text": "Mossbound Shrines are now Faction Terrain that can be set up by "
            "Thorn-Mothers' kin.",
        }
    ]


def test_rows_carry_page_and_data_version(out: ScrapeOutput) -> None:
    assert {r["page"] for r in army_rows(out.heroes, GLOOM)} == {3}
    assert {r["data_version"] for r in out.heroes + out.units + out.enhancements} == {"2026-11"}


# --- problems are reported, never dropped ------------------------------------------------


def test_free_text_that_looks_like_a_table_row_is_unclaimed_not_a_note() -> None:
    # A row the table detector missed would land outside every table; it must not
    # silently become a page note. "1 140" = unit size then points.
    layout = layouts_from_json(SYNTHETIC / "faction_pages.json")[0]
    lines = (*layout.lines, TextLine("Gloom Stalker 1 140 Any Infantry 40mm", 660, 668))
    page = parse_page(replace(layout, lines=lines))
    assert page.notes == [layout.lines[4].text.replace("\u2011", "-").replace("\u2019", "'")]
    assert any("looks like a table row" in u and "Gloom Stalker" in u for u in page.unclaimed)


def test_problem_page_does_not_crash_and_reports_everything(bad: ScrapeOutput) -> None:
    page = bad.pages[0]
    text = "\n".join(page.unclaimed)
    assert "*see errata" in text  # text inside the table but outside every cell
    assert "1OO" in text  # points not an integer: row rejected, not guessed
    assert "See warscroll" in text  # unrecognized base-size cell
    assert "Any Infantry" in text  # orphan cell with no unit name
    assert "WOUNDS" in text and "Coral Spear" in text  # unknown column and unknown table
    names = {r["name"] for r in bad.heroes}
    assert names == {"Tide Caller", "Kelp Seer"}
    assert [r["name"] for r in bad.units] == ["Brine Guard"]


def test_page_without_footer_or_date_is_a_problem_and_rows_stay_unclaimed(
    bad: ScrapeOutput,
) -> None:
    page = bad.pages[1]
    assert page.page_type == "faction_enhancements"
    assert any("page number" in p for p in page.problems)
    assert any("data version" in p for p in page.problems)
    assert bad.enhancements == []
    assert any("Salt Blood" in u for u in page.unclaimed)
