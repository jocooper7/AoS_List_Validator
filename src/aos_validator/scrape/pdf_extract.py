"""pdfplumber -> PageLayout (see ADR 0002).

Tables come from pdfplumber's ruled-table detection (cell grid from the row fills and rules),
so wrapped names and multi-line cells stay in their cell. Text outside every table is read as
lines from word coordinates. Words inside a table's box but in no cell are kept as stray text
so the parser can report them as unclaimed. Only text is read; font style is ignored.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pdfplumber
from pdfplumber.page import Page

from aos_validator.scrape.layout import PageLayout, TableBlock, TextLine

BBox = tuple[float, float, float, float]  # x0, top, x1, bottom


def _center_in(obj: dict[str, Any], box: BBox) -> bool:
    x = (float(obj["x0"]) + float(obj["x1"])) / 2
    y = (float(obj["top"]) + float(obj["bottom"])) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _in_any(obj: dict[str, Any], boxes: Sequence[BBox]) -> bool:
    return any(_center_in(obj, box) for box in boxes)


def extract_layout(page: Page, index: int) -> PageLayout:
    found = page.find_tables()
    table_boxes: list[BBox] = [t.bbox for t in found]
    words = page.extract_words()
    tables: list[TableBlock] = []
    for table in found:
        cells: list[BBox] = list(table.cells)
        stray = tuple(
            w["text"] for w in words if _center_in(w, table.bbox) and not _in_any(w, cells)
        )
        rows = tuple(tuple(cell or "" for cell in row) for row in table.extract())
        tables.append(TableBlock(top=table.bbox[1], bottom=table.bbox[3], rows=rows, stray=stray))

    def outside_tables(obj: dict[str, Any]) -> bool:
        return obj.get("object_type") != "char" or not _in_any(obj, table_boxes)

    lines = tuple(
        TextLine(text=ln["text"], top=float(ln["top"]), bottom=float(ln["bottom"]))
        for ln in page.filter(outside_tables).extract_text_lines()
    )
    return PageLayout(index=index, height=float(page.height), lines=lines, tables=tuple(tables))


def read_layouts(pdf_path: Path) -> Iterator[PageLayout]:
    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            yield extract_layout(page, index)
