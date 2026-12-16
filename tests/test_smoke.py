import importlib

SUBPACKAGES = ["scrape", "regiment", "graph", "listparse", "validate", "api", "chatbot"]


def test_package_and_subpackages_import() -> None:
    for name in ["aos_validator", *(f"aos_validator.{sub}" for sub in SUBPACKAGES)]:
        importlib.import_module(name)
