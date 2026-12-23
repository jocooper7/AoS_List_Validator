"""Text normalization, matching keys and slugs (shared by all scrapers and parsers).

Rules (CLAUDE.md "Normalization rules", plus traps T-011 and T-012 in docs/known-traps.md):
- U+2010, U+2011, U+2013 become "-"; U+2019 becomes "'".
- Control characters (e.g. U+0007 that pdfplumber returns in some cells) become spaces.
- A line break directly after a hyphen is removed ("Thorn-\\nWardens" -> "Thorn-Wardens").
- Whitespace is collapsed and stripped. Display case is kept.
"""

from __future__ import annotations

import re
import unicodedata

_CHAR_MAP = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2013": "-", "\u2019": "'"})
_HYPHEN_WRAP = re.compile(r"-[ \t]*\n\s*")
_WHITESPACE = re.compile(r"\s+")
_NON_SLUG = re.compile(r"[^a-z0-9]+")


def _is_control(ch: str) -> bool:
    return unicodedata.category(ch) == "Cc" and ch not in "\n\r\t"


def normalize_text(text: str) -> str:
    text = text.translate(_CHAR_MAP)
    text = "".join(" " if _is_control(ch) else ch for ch in text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_WRAP.sub("-", text)
    return _WHITESPACE.sub(" ", text).strip()


def match_key(text: str) -> str:
    """Case-insensitive key for matching names across sources."""
    return normalize_text(text).casefold()


def slug(text: str) -> str:
    """ASCII slug: lowercase, apostrophes dropped, other non-alphanumerics become "-"."""
    text = normalize_text(text).replace("'", "")
    ascii_text = (
        unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    )
    result = _NON_SLUG.sub("-", ascii_text).strip("-")
    if not result:
        raise ValueError(f"empty slug for {text!r}")
    return result
