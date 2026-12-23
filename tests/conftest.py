"""Shared test configuration.

Markers:
  real_pdf("<file>.pdf")  needs a sample PDF in tests/fixtures/real/ (gitignored, local only)
  full_pdf                needs the full Battle Profiles PDF (gitignored, local only)

Marked tests are skipped with a clear reason when the PDF is absent (always the case in CI).
Unmarked tests must never read a real PDF.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

REAL_FIXTURES = Path(__file__).parent / "fixtures" / "real"
SYNTHETIC_FIXTURES = Path(__file__).parent / "fixtures" / "synthetic"
DEFAULT_FULL_PDF = REAL_FIXTURES / "full_data.pdf"


def full_pdf_path() -> Path:
    """The full PDF: $AOS_FULL_PDF if set, else tests/fixtures/real/full_data.pdf."""
    override = os.environ.get("AOS_FULL_PDF")
    return Path(override) if override else DEFAULT_FULL_PDF


def real_pdf_path(name: str) -> Path:
    return REAL_FIXTURES / name


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "real_pdf(name): needs tests/fixtures/real/<name> (gitignored, local only); "
        "skipped when absent",
    )
    config.addinivalue_line(
        "markers",
        "full_pdf: needs the full Battle Profiles PDF ($AOS_FULL_PDF or "
        "tests/fixtures/real/full_data.pdf); skipped when absent",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    for item in items:
        for marker in item.iter_markers(name="real_pdf"):
            if len(marker.args) != 1 or not isinstance(marker.args[0], str):
                raise pytest.UsageError(
                    f'{item.nodeid}: use @pytest.mark.real_pdf("<file>.pdf") with one file name'
                )
            path = real_pdf_path(marker.args[0])
            if not path.is_file():
                item.add_marker(
                    pytest.mark.skip(reason=f"real PDF not found: {path} (gitignored, local only)")
                )
        if item.get_closest_marker("full_pdf") is not None:
            path = full_pdf_path()
            if not path.is_file():
                item.add_marker(
                    pytest.mark.skip(
                        reason=f"full Battle Profiles PDF not found: {path} "
                        "(gitignored, local only; set AOS_FULL_PDF to override)"
                    )
                )
