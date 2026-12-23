"""Golden tests on the real sample pages (tests/fixtures/real/, gitignored, local only).

Expected values are read off the printed pages: DoK p8-9 and Sylvaneth p24-25.
"""

from pathlib import Path

import pytest

from aos_validator.scrape.faction_pages import ScrapeOutput, scrape_layouts
from aos_validator.scrape.pdf_extract import read_layouts
from aos_validator.scrape.schema import ENHANCEMENTS, HEROES, PAGE_NOTES, UNITS, Row, validate_rows

REAL = Path(__file__).parents[1] / "fixtures" / "real"
DOK = "Daughters of Khaine"
SYL = "Sylvaneth"
BAD_CHARS = ("\u2010", "\u2011", "\u2013", "\u2019", "\x07", "\n")


@pytest.fixture(scope="module")
def dok() -> ScrapeOutput:
    return scrape_layouts(read_layouts(REAL / "Daughters_of_Khaine.pdf"))


@pytest.fixture(scope="module")
def syl() -> ScrapeOutput:
    return scrape_layouts(read_layouts(REAL / "Sylvaneth.pdf"))


def one(rows: list[Row], unit_id: str) -> Row:
    found = [r for r in rows if r.get("unit_id", r.get("enh_id")) == unit_id]
    assert len(found) == 1, f"{unit_id}: {len(found)} rows"
    return found[0]


def assert_clean(out: ScrapeOutput) -> None:
    problems = [(p.pdf_page, p.unclaimed, p.problems) for p in out.pages]
    assert all(not u and not pr for _, u, pr in problems), problems
    assert out.warnings == []
    assert validate_rows(HEROES, out.heroes) == []
    assert validate_rows(UNITS, out.units) == []
    assert validate_rows(ENHANCEMENTS, out.enhancements) == []
    assert validate_rows(PAGE_NOTES, out.page_notes) == []
    for row in out.heroes + out.units + out.enhancements + out.page_notes:
        for value in row.values():
            assert not any(c in str(value) for c in BAD_CHARS), row


# --- Daughters of Khaine p8-9 ------------------------------------------------------------


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_golden_counts_and_clean(dok: ScrapeOutput) -> None:
    assert (len(dok.heroes), len(dok.units), len(dok.enhancements)) == (12, 10, 20)
    assert_clean(dok)


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_pages_heading_and_footer(dok: ScrapeOutput) -> None:
    assert [(p.page_type, p.heading, p.page_number, p.data_version) for p in dok.pages] == [
        ("faction_units", "DAUGHTERS OF KHAINE", 8, "2026-11"),
        ("faction_enhancements", "DAUGHTERS OF KHAINE", 9, "2026-11"),
    ]
    assert {r["army"] for r in dok.heroes + dok.units + dok.enhancements} == {DOK}
    assert {r["page"] for r in dok.heroes + dok.units} == {8}
    assert {r["page"] for r in dok.enhancements} == {9}


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_morathi_regiment_options(dok: ScrapeOutput) -> None:
    morathi = one(dok.heroes, "daughters-of-khaine--morathi-khaine")
    assert morathi["regiment_options_raw"] == (
        "The Shadow Queen (required), 0-1 Coven Matriarch, Any Daughters of Khaine"
    )
    assert morathi["points"] == 770


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_any_non_aelf_is_a_regiment_option_not_a_keyword(dok: ScrapeOutput) -> None:
    medusa = one(dok.heroes, "daughters-of-khaine--bloodwrack-medusa")
    assert medusa["regiment_options_raw"] == "Any non-Aelf"
    assert "keywords" not in medusa
    assert not any("non-" in str(u["keywords"]) for u in dok.units)


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_normalized_hyphen_and_apostrophe(dok: ScrapeOutput) -> None:
    queen = one(dok.heroes, "daughters-of-khaine--the-shadow-queen")
    assert queen["notes"] == "This unit can only be taken in Morathi-Khaine's regiment."
    assert (queen["points"], queen["regiment_options_raw"]) == (0, "None")


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_variants_and_wrapped_names(dok: ScrapeOutput) -> None:
    base = one(dok.heroes, "daughters-of-khaine--melusai-ironscale")
    variant = one(dok.heroes, "daughters-of-khaine--melusai-ironscale--scourge-of-aqshy")
    assert (base["points"], variant["points"]) == (100, 150)
    assert variant["name"] == "Melusai Ironscale"
    assert variant["variant"] == "scourge-of-aqshy"
    cauldron = one(dok.heroes, "daughters-of-khaine--slaughter-queen-on-cauldron-of-blood")
    assert (cauldron["name"], cauldron["points"]) == ("Slaughter Queen on Cauldron of Blood", 300)
    stalkers = one(dok.units, "daughters-of-khaine--khainite-shadowstalkers--scourge-of-aqshy")
    assert (stalkers["name"], stalkers["unit_size"], stalkers["points"]) == (
        "Khainite Shadowstalkers",
        9,
        120,
    )
    assert stalkers["keywords"] == "Aelf|Infantry"


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_notes_and_page_note(dok: ScrapeOutput) -> None:
    warlocks = one(dok.units, "daughters-of-khaine--doomfire-warlocks")
    assert warlocks["notes"] == "This unit will move to Warhammer Legends on 1 June 2027."
    assert warlocks["keywords"] == "Aelf|Cavalry"
    assert dok.page_notes == [
        {
            "page": 8,
            "army": DOK,
            "text": "Avatars of Khaine are now Manifestations that can be summoned by "
            "Bloodwrack Shrines.",
        }
    ]


@pytest.mark.real_pdf("Daughters_of_Khaine.pdf")
def test_dok_enhancements(dok: ScrapeOutput) -> None:
    coven = one(
        dok.enhancements,
        "daughters-of-khaine--battle-formation--coven-of-blood--battletome-daughters-of-khaine",
    )
    assert (coven["points"], coven["source"]) == (20, "Battletome: Daughters of Khaine")
    boons = [r for r in dok.enhancements if r["enhancement_type"] == "Boon of Shadow"]
    assert {(r["name"], r["points"], r["source"]) for r in boons} == {
        ("Ulguan Reactions", 10, "Scourge of Aqshy"),
        ("Talismans of Shadow", 10, "Scourge of Aqshy"),
        ("Tenebrous Aura", 10, "Scourge of Aqshy"),
    }
    assert "Shadow-blooded" in {r["name"] for r in dok.enhancements}


# --- Sylvaneth p24-25 --------------------------------------------------------------------


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_syl_golden_counts_and_clean(syl: ScrapeOutput) -> None:
    assert (len(syl.heroes), len(syl.units), len(syl.enhancements)) == (11, 12, 20)
    assert_clean(syl)
    assert syl.page_notes == []


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_syl_pages_heading_and_footer(syl: ScrapeOutput) -> None:
    assert [(p.page_type, p.heading, p.page_number) for p in syl.pages] == [
        ("faction_units", "SYLVANETH", 24),
        ("faction_enhancements", "SYLVANETH", 25),
    ]
    assert {r["army"] for r in syl.heroes + syl.units + syl.enhancements} == {SYL}


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_syl_wrapped_kurnoth_names_and_variant(syl: ScrapeOutput) -> None:
    swords = one(syl.units, "sylvaneth--kurnoth-hunters-with-greatswords")
    assert (swords["name"], swords["points"], swords["keywords"]) == (
        "Kurnoth Hunters with Greatswords",
        210,
        "Kurnothi|Infantry",
    )
    scythes = one(syl.units, "sylvaneth--kurnoth-hunters-with-greatscythes")
    assert scythes["points"] == 200
    variant = one(syl.units, "sylvaneth--kurnoth-hunters-with-greatswords--scourge-of-aqshy")
    assert (variant["name"], variant["points"]) == ("Kurnoth Hunters with Greatswords", 220)
    ancient = one(syl.heroes, "sylvaneth--treelord-ancient--scourge-of-aqshy")
    assert (ancient["points"], ancient["regiment_options_raw"]) == (
        290,
        "0-1 Forest Sentinel, Any Sylvaneth",
    )


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_twistweald_base_size_discarded(syl: ScrapeOutput) -> None:
    row = one(syl.units, "sylvaneth--the-twistweald")
    assert (row["name"], row["unit_size"], row["points"]) == ("The Twistweald", 8, 160)
    assert row["keywords"] == "Revenant|Infantry"
    assert row["notes"] == ""
    for r in syl.heroes + syl.units:
        assert not any("mm" in str(v) for v in r.values()), r


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_syl_hero_columns(syl: ScrapeOutput) -> None:
    belthanos = one(syl.heroes, "sylvaneth--belthanos-first-thorn-of-kurnoth")
    assert (belthanos["name"], belthanos["points"]) == ("Belthanos, First Thorn of Kurnoth", 290)
    arch = one(syl.heroes, "sylvaneth--arch-revenant")
    assert arch["regiment_options_raw"] == "Any non-Monster Sylvaneth"
    assert arch["notes"] == "This Hero can join an eligible regiment as a Forest Sentinel."


@pytest.mark.real_pdf("Sylvaneth.pdf")
def test_syl_enhancements(syl: ScrapeOutput) -> None:
    lore = [r for r in syl.enhancements if r["enhancement_type"] == "Prayer Lore"]
    assert [r["name"] for r in lore] == ["Lore of the Spirit-song"]
    glamour = [r for r in syl.enhancements if r["name"] == "Glamourweave"][0]
    assert (glamour["enhancement_type"], glamour["points"], glamour["source"]) == (
        "Artefact of Power",
        20,
        "Scourge of Aqshy",
    )
    aspects = [r for r in syl.enhancements if r["enhancement_type"] == "Aspect of the Deepwoods"]
    assert len(aspects) == 3
