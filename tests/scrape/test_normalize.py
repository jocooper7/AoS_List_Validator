import pytest

from aos_validator.scrape.normalize import match_key, normalize_text, slug


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Spirit\u2010song", "Spirit-song"),  # U+2010 hyphen
        ("Morathi\u2011Khaine", "Morathi-Khaine"),  # U+2011 non-breaking hyphen
        ("2026\u201327", "2026-27"),  # U+2013 en dash
        ("General\u2019s Handbook", "General's Handbook"),  # U+2019 curly apostrophe
        ("  Blood   Sisters \t", "Blood Sisters"),  # collapse and strip
        ("Kurnoth Hunters\nwith Greatswords", "Kurnoth Hunters with Greatswords"),  # wrap
        ("Gloom\u00a0Reaver", "Gloom Reaver"),  # no-break space is whitespace
        ("Lore of the Spirit-song", "Lore of the Spirit-song"),  # display case kept
    ],
)
def test_normalize_text(raw: str, expected: str) -> None:
    assert normalize_text(raw) == expected


def test_normalize_strips_control_characters() -> None:
    # T-011: pdfplumber returns U+0007 (BEL) at the start of some name cells.
    assert normalize_text("\x07Hag Queen on Cauldron of Blood") == "Hag Queen on Cauldron of Blood"
    assert normalize_text("Gloom\x07Reaver") == "Gloom Reaver"


def test_normalize_joins_hyphen_at_line_wrap_without_space() -> None:
    # T-012: a hyphenated word wrapped after its hyphen must not gain a space.
    assert normalize_text("Thorn-\nWardens") == "Thorn-Wardens"
    assert normalize_text("Thorn\u2011\nWardens") == "Thorn-Wardens"
    assert normalize_text("0-\n1 Grove Warden") == "0-1 Grove Warden"


def test_match_key_casefolds_after_normalizing() -> None:
    # T-005: PDF says "Spirit-song", lists say "Spirit-Song".
    assert match_key("Lore of the Spirit\u2011song") == match_key("Lore of the Spirit-Song")
    assert match_key("  STRASSE ") == match_key("straße")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Daughters of Khaine", "daughters-of-khaine"),
        ("Belthanos, First Thorn of Kurnoth", "belthanos-first-thorn-of-kurnoth"),
        ("Morathi\u2011Khaine\u2019s Chosen", "morathi-khaines-chosen"),
        ("Scourge of Aqshy", "scourge-of-aqshy"),
        ("Kurnoth Hunters\nwith Greatswords", "kurnoth-hunters-with-greatswords"),
        ("Éowyn Glade", "eowyn-glade"),
        ("0-1 Grove Warden", "0-1-grove-warden"),
    ],
)
def test_slug(raw: str, expected: str) -> None:
    assert slug(raw) == expected


def test_slug_of_text_without_letters_or_digits_is_an_error() -> None:
    with pytest.raises(ValueError, match="empty slug"):
        slug(" -- ")
