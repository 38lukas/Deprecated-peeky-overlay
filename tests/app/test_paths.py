import sys
from pathlib import Path

import pytest

from peeky.app.paths import app_data_dir, vendor_dir


def test_vendor_dir_in_project() -> None:
    assert vendor_dir() == Path(__file__).resolve().parents[2] / "vendor"
    assert (vendor_dir() / "README.md").is_file()


def test_vendor_dir_in_exe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert vendor_dir() == tmp_path / "vendor"


def test_app_data_dir_is_created(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert app_data_dir() == tmp_path / "Peeky"
    assert (tmp_path / "Peeky").is_dir()


def test_app_data_dir_without_appdata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APPDATA", raising=False)
    with pytest.raises(RuntimeError):
        app_data_dir()
