"""PDF-independent page layout: what the parsers consume.

pdf_extract.py builds these from pdfplumber; tests build them from committed synthetic JSON,
so every parsing rule can run in CI without a copyrighted PDF.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TextLine:
    """One line of text outside every table."""

    text: str
    top: float
    bottom: float


@dataclass(frozen=True)
class TableBlock:
    """A ruled table: raw cell text by row (header row first).

    stray holds text that lies inside the table's box but in no cell; it is always unclaimed.
    """

    top: float
    bottom: float
    rows: tuple[tuple[str, ...], ...]
    stray: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageLayout:
    index: int  # 0-based position in the PDF file (the printed page number is in the footer)
    height: float
    lines: tuple[TextLine, ...]
    tables: tuple[TableBlock, ...]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PageLayout:
        return cls(
            index=int(data["index"]),
            height=float(data["height"]),
            lines=tuple(
                TextLine(str(ln["text"]), float(ln["top"]), float(ln["bottom"]))
                for ln in data["lines"]
            ),
            tables=tuple(
                TableBlock(
                    top=float(t["top"]),
                    bottom=float(t["bottom"]),
                    rows=tuple(tuple(str(c) for c in row) for row in t["rows"]),
                    stray=tuple(str(s) for s in t.get("stray", ())),
                )
                for t in data["tables"]
            ),
        )


def layouts_from_json(path: Path) -> list[PageLayout]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    return [PageLayout.from_dict(page) for page in data["pages"]]
