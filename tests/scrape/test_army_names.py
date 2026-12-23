"""Army display names: battletome sources, plus shared battletomes from config/army_names.json."""

import json
from pathlib import Path

import pytest

from aos_validator.scrape.army_names import (
    DEFAULT_CONFIG,
    SharedBattletome,
    load_shared_battletomes,
)
from aos_validator.scrape.faction_pages import (
    FACTION_ENHANCEMENTS,
    EnhancementRecord,
    PageResult,
    resolve_army_names,
)

SHARED = [
    SharedBattletome(
        source="Battletome: Greenskin Warbands",
        armies=("Grunta Boyz", "Mire Gitz"),
        citation="invented for tests",
    )
]


def enh_page(index: int, heading: str, source: str) -> PageResult:
    page = PageResult(index=index, page_type=FACTION_ENHANCEMENTS, heading=heading)
    page.enhancements.append(EnhancementRecord("Heroic Trait", f"Trait {index}", 0, source))
    page.enhancements.append(
        EnhancementRecord("Heroic Trait", f"SoA {index}", 0, "Scourge of Aqshy")
    )
    return page


def test_repo_config_maps_orruk_warclans_to_ironjawz_and_kruleboyz() -> None:
    entries = load_shared_battletomes(DEFAULT_CONFIG)
    orruk = [e for e in entries if e.source == "Battletome: Orruk Warclans"]
    assert len(orruk) == 1
    assert orruk[0].armies == ("Ironjawz", "Kruleboyz")
    assert all(e.citation.strip() for e in entries)


def test_entry_without_citation_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "army_names.json"
    path.write_text(
        json.dumps(
            {
                "data_version": "2026-11",
                "shared_battletomes": [
                    {"source": "Battletome: X", "armies": ["A"], "citation": ""}
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="citation"):
        load_shared_battletomes(path)


def test_shared_battletome_gives_each_army_its_display_name() -> None:
    pages = [
        enh_page(0, "GRUNTA BOYZ", "Battletome: Greenskin Warbands"),
        enh_page(1, "MIRE GITZ", "Battletome: Greenskin Warbands"),
    ]
    names, warnings = resolve_army_names(pages, SHARED)
    assert names == {"GRUNTA BOYZ": "Grunta Boyz", "MIRE GITZ": "Mire Gitz"}
    assert warnings == []


def test_shared_entry_whose_source_is_absent_from_the_pages_warns() -> None:
    pages = [enh_page(0, "GRUNTA BOYZ", "Battletome: Something Else")]
    names, warnings = resolve_army_names(pages, SHARED)
    assert names == {"GRUNTA BOYZ": "GRUNTA BOYZ"}
    assert len(warnings) == 1
    assert "config/army_names.json" in warnings[0]
    assert "Battletome: Greenskin Warbands" in warnings[0]


def test_own_battletome_match_wins_without_config() -> None:
    pages = [enh_page(0, "GLOOMWOOD WARDENS", "Battletome: Gloomwood Wardens")]
    assert resolve_army_names(pages, []) == ({"GLOOMWOOD WARDENS": "Gloomwood Wardens"}, [])


def test_source_of_one_army_does_not_name_another() -> None:
    # A shared source seen on Grunta Boyz pages must not name Mire Gitz.
    pages = [
        enh_page(0, "GRUNTA BOYZ", "Battletome: Greenskin Warbands"),
        enh_page(1, "MIRE GITZ", "Battletome: Other"),
    ]
    names, warnings = resolve_army_names(pages, SHARED)
    assert names["MIRE GITZ"] == "MIRE GITZ"
    assert len(warnings) == 1
