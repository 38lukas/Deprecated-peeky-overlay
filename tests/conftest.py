r"""Shared fixtures. Tests never touch the real %APPDATA%\Peeky."""

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_appdata(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    # Its own folder: tests that list ``tmp_path`` must not see it.
    appdata = tmp_path_factory.mktemp("appdata")
    monkeypatch.setenv("APPDATA", str(appdata))
    return appdata
