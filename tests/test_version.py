from importlib.metadata import version

import aos_validator


def test_version_matches_installed_metadata() -> None:
    assert aos_validator.__version__ == version("aos_validator")
