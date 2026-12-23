"""The real_pdf / full_pdf markers skip, with a clear reason, when their PDF is absent."""

from pathlib import Path

import pytest

REPO_CONFTEST = Path(__file__).parent / "conftest.py"


def _copy_conftest(pytester: pytest.Pytester) -> None:
    pytester.makeconftest(REPO_CONFTEST.read_text(encoding="utf-8"))


def test_real_pdf_marker_skips_when_file_absent(pytester: pytest.Pytester) -> None:
    _copy_conftest(pytester)
    pytester.makepyfile(
        """
        import pytest

        @pytest.mark.real_pdf("Does_Not_Exist.pdf")
        def test_needs_pdf():
            raise AssertionError("must not run")
        """
    )
    result = pytester.runpytest("-rs", "--strict-markers")
    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(["*real PDF not found*Does_Not_Exist.pdf*gitignored*"])


def test_full_pdf_marker_skips_when_file_absent(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    _copy_conftest(pytester)
    monkeypatch.setenv("AOS_FULL_PDF", str(pytester.path / "missing_full.pdf"))
    pytester.makepyfile(
        """
        import pytest

        @pytest.mark.full_pdf
        def test_needs_full_pdf():
            raise AssertionError("must not run")
        """
    )
    result = pytester.runpytest("-rs", "--strict-markers")
    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(["*full Battle Profiles PDF not found*missing_full.pdf*"])


def test_real_pdf_marker_requires_a_file_name(pytester: pytest.Pytester) -> None:
    _copy_conftest(pytester)
    pytester.makepyfile(
        """
        import pytest

        @pytest.mark.real_pdf
        def test_bad_marker():
            pass
        """
    )
    result = pytester.runpytest("--strict-markers")
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*real_pdf*one file name*"])


def test_unmarked_test_runs_normally(pytester: pytest.Pytester) -> None:
    _copy_conftest(pytester)
    pytester.makepyfile("def test_plain():\n    assert True\n")
    result = pytester.runpytest("--strict-markers")
    result.assert_outcomes(passed=1)
