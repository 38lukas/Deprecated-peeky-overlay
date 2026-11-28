"""Release version: one string in the package, the same value in pyproject.toml."""

import tomllib
from pathlib import Path

import peeky


def test_version_matches_pyproject() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with pyproject.open("rb") as file:
        version = tomllib.load(file)["project"]["version"]
    assert peeky.__version__ == version == "0.1.0"
