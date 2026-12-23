from pathlib import Path

import pytest

from aos_validator.scrape.schema import (
    ENHANCEMENTS,
    HEROES,
    PAGE_NOTES,
    UNITS,
    Row,
    SchemaError,
    make_enh_id,
    make_unit_id,
    read_csv,
    validate_rows,
    write_csv,
)


def hero(army: str, name: str, points: int, variant: str = "") -> Row:
    return {
        "unit_id": make_unit_id(army, name, variant),
        "army": army,
        "name": name,
        "variant": variant,
        "unit_size": 1,
        "points": points,
        "regiment_options_raw": "Any Gloomwood",
        "notes": "",
        "page": 3,
        "data_version": "2026-11",
    }


def unit(army: str, name: str, keywords: str = "Infantry") -> Row:
    return {
        "unit_id": make_unit_id(army, name, ""),
        "army": army,
        "name": name,
        "variant": "",
        "unit_size": 5,
        "points": 100,
        "keywords": keywords,
        "notes": "",
        "page": 3,
        "data_version": "2026-11",
    }


def test_exact_column_order() -> None:
    assert HEROES.columns == (
        "unit_id", "army", "name", "variant", "unit_size", "points",
        "regiment_options_raw", "notes", "page", "data_version",
    )  # fmt: skip
    assert UNITS.columns == (
        "unit_id", "army", "name", "variant", "unit_size", "points",
        "keywords", "notes", "page", "data_version",
    )  # fmt: skip
    assert ENHANCEMENTS.columns == (
        "enh_id", "army", "enhancement_type", "name", "points", "source", "page", "data_version",
    )  # fmt: skip
    assert PAGE_NOTES.columns == ("page", "army", "text")
    assert "keywords" not in HEROES.columns
    assert not any("base" in c for s in (HEROES, UNITS) for c in s.columns)


def test_unit_id_format() -> None:
    assert make_unit_id("Gloomwood Wardens", "Thorn-Mother, Voice of Bark", "") == (
        "gloomwood-wardens--thorn-mother-voice-of-bark"
    )
    assert make_unit_id("Gloomwood Wardens", "Bark Sentry", "scourge-of-aqshy") == (
        "gloomwood-wardens--bark-sentry--scourge-of-aqshy"
    )


def test_enh_id_includes_every_uniqueness_field() -> None:
    a = make_enh_id("Gloomwood Wardens", "Heroic Trait", "Mossheart", "Battletome: Gloomwood")
    b = make_enh_id("Gloomwood Wardens", "Heroic Trait", "Mossheart", "Scourge of Aqshy")
    assert a == "gloomwood-wardens--heroic-trait--mossheart--battletome-gloomwood"
    assert a != b


def test_same_hero_name_in_two_armies_gives_two_ids_and_validates() -> None:
    name = "Nagash, Supreme Lord of the Undead"
    rows = [hero("Gloomwood Wardens", name, 800), hero("Ashen Host", name, 850)]
    assert validate_rows(HEROES, rows) == []
    assert rows[0]["unit_id"] != rows[1]["unit_id"]
    assert {r["points"] for r in rows} == {800, 850}
    assert all(r["name"] == name for r in rows)


def test_duplicate_unit_id_is_an_error() -> None:
    rows = [hero("Gloomwood Wardens", "Bark Sentry", 100)] * 2
    assert any("duplicate unit_id" in e for e in validate_rows(HEROES, rows))


def test_variant_row_is_distinct_from_base_row() -> None:
    rows = [
        hero("Gloomwood Wardens", "Bark Sentry", 100),
        hero("Gloomwood Wardens", "Bark Sentry", 120, variant="scourge-of-aqshy"),
    ]
    assert validate_rows(HEROES, rows) == []


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("points", -5, "points must be >= 0"),
        ("points", "100", "points must be an integer"),
        ("unit_size", True, "unit_size must be an integer"),
        ("name", "", "name is required"),
        ("army", "  ", "army is required"),
        ("data_version", "Nov 2026", "data_version must look like YYYY-MM"),
    ],
)
def test_bad_values_are_reported(field: str, value: object, message: str) -> None:
    row = hero("Gloomwood Wardens", "Bark Sentry", 100)
    row[field] = value  # type: ignore[assignment]
    errors = validate_rows(HEROES, [row])
    assert any(message in e for e in errors), errors


def test_wrong_columns_are_reported() -> None:
    row = hero("Gloomwood Wardens", "Bark Sentry", 100)
    row["keywords"] = "Hero"
    assert any("columns" in e for e in validate_rows(HEROES, [row]))
    reordered = dict(reversed(list(hero("A", "B", 1).items())))
    assert any("columns" in e for e in validate_rows(HEROES, [reordered]))


def test_optional_cells_may_be_empty() -> None:
    assert validate_rows(UNITS, [unit("Gloomwood Wardens", "Bark Sentry", keywords="")]) == []


def test_write_refuses_invalid_rows(tmp_path: Path) -> None:
    bad = hero("Gloomwood Wardens", "Bark Sentry", -1)
    with pytest.raises(SchemaError, match="points must be >= 0"):
        write_csv(HEROES, [bad], tmp_path / "heroes.csv")
    assert not (tmp_path / "heroes.csv").exists()


def test_round_trip_keeps_commas_quotes_and_ints(tmp_path: Path) -> None:
    rows = [
        hero("Gloomwood Wardens", 'Thorn-Mother, Voice of "Bark"', 300),
        hero("Ashen Host", "Thorn-Mother, Voice of Bark", 310),
    ]
    path = tmp_path / "heroes.csv"
    write_csv(HEROES, rows, path)
    raw = path.read_bytes()
    assert raw.startswith(b"unit_id,army,name,variant,")
    assert b"\r\n" in raw  # csv module default line terminator, same on every OS
    assert read_csv(HEROES, path) == rows


def test_read_rejects_wrong_header(tmp_path: Path) -> None:
    path = tmp_path / "units.csv"
    path.write_text("unit_id,army\r\n", encoding="utf-8")
    with pytest.raises(SchemaError, match="header"):
        read_csv(UNITS, path)
