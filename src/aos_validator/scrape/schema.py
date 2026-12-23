"""CSV schemas for scraper output, row validation, and CSV read/write.

Shared by the faction-page scraper and (later) the Regiments of Renown scraper.
Files are UTF-8, comma-delimited, written with the csv module (names contain commas).
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from aos_validator.scrape.normalize import slug

Row = dict[str, str | int]

_DATA_VERSION = re.compile(r"^\d{4}-\d{2}$")


class SchemaError(ValueError):
    """Rows or a CSV file do not match their schema."""


@dataclass(frozen=True)
class CsvSchema:
    file_name: str
    columns: tuple[str, ...]
    int_columns: frozenset[str]
    required: frozenset[str]
    unique_key: str | None


def _schema(
    file_name: str, columns: str, ints: str, optional: str, unique_key: str | None
) -> CsvSchema:
    """Columns are space-separated, in output order; every non-optional column is required."""
    cols = tuple(columns.split())
    return CsvSchema(
        file_name=file_name,
        columns=cols,
        int_columns=frozenset(ints.split()),
        required=frozenset(cols) - frozenset(optional.split()),
        unique_key=unique_key,
    )


HEROES = _schema(
    "heroes.csv",
    "unit_id army name variant unit_size points regiment_options_raw notes page data_version",
    ints="unit_size points page",
    optional="variant notes",
    unique_key="unit_id",
)

UNITS = _schema(
    "units.csv",
    "unit_id army name variant unit_size points keywords notes page data_version",
    ints="unit_size points page",
    optional="variant keywords notes",
    unique_key="unit_id",
)

ENHANCEMENTS = _schema(
    "enhancements.csv",
    "enh_id army enhancement_type name points source page data_version",
    ints="points page",
    optional="",
    unique_key="enh_id",
)

PAGE_NOTES = _schema("page_notes.csv", "page army text", ints="page", optional="", unique_key=None)


def make_unit_id(army: str, name: str, variant: str) -> str:
    """unit_id = slug(army)--slug(name)[--variant]."""
    parts = [slug(army), slug(name)]
    if variant:
        parts.append(slug(variant))
    return "--".join(parts)


def make_enh_id(army: str, enhancement_type: str, name: str, source: str) -> str:
    """One slug per uniqueness field (army, type, name, source); see ADR 0002."""
    return "--".join(slug(part) for part in (army, enhancement_type, name, source))


def validate_rows(schema: CsvSchema, rows: Sequence[Row]) -> list[str]:
    """Return every problem found; an empty list means the rows are valid."""
    errors: list[str] = []
    seen: dict[str | int, int] = {}
    for index, row in enumerate(rows):
        where = f"{schema.file_name} row {index + 1}"
        if tuple(row.keys()) != schema.columns:
            errors.append(f"{where}: columns {list(row.keys())} != {list(schema.columns)}")
            continue
        for column in schema.columns:
            value = row[column]
            if column in schema.int_columns:
                if not isinstance(value, int) or isinstance(value, bool):
                    errors.append(f"{where}: {column} must be an integer, got {value!r}")
                elif value < 0:
                    errors.append(f"{where}: {column} must be >= 0, got {value}")
            elif not isinstance(value, str):
                errors.append(f"{where}: {column} must be text, got {value!r}")
            elif column in schema.required and not value.strip():
                errors.append(f"{where}: {column} is required")
        version = row.get("data_version")
        if isinstance(version, str) and version and not _DATA_VERSION.match(version):
            errors.append(f"{where}: data_version must look like YYYY-MM, got {version!r}")
        if schema.unique_key is not None:
            key = row[schema.unique_key]
            if key in seen:
                errors.append(
                    f"{where}: duplicate {schema.unique_key} {key!r} (first at row {seen[key]})"
                )
            else:
                seen[key] = index + 1
    return errors


def write_csv(schema: CsvSchema, rows: Iterable[Row], path: Path) -> None:
    """Validate, then write. Nothing is written when validation fails."""
    rows = list(rows)
    errors = validate_rows(schema, rows)
    if errors:
        raise SchemaError("\n".join(errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=schema.columns, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(schema: CsvSchema, path: Path) -> list[Row]:
    """Read a CSV written by write_csv, check its header, convert integer columns."""
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = tuple(reader.fieldnames or ())
        if header != schema.columns:
            raise SchemaError(f"{path.name}: header {list(header)} != {list(schema.columns)}")
        rows: list[Row] = []
        for raw in reader:
            row: Row = {}
            for column in schema.columns:
                text = raw[column]
                row[column] = int(text) if column in schema.int_columns else text
            rows.append(row)
    errors = validate_rows(schema, rows)
    if errors:
        raise SchemaError("\n".join(errors))
    return rows
