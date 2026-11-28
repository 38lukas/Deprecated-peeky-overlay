import sys
from pathlib import Path

import pytest

from peeky.app.paths import app_data_dir, vendor_bundle, vendor_dir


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


def test_vendor_bundle_keeps_exe_and_dll(tmp_path: Path) -> None:
    exe = tmp_path / "PresentMon.exe"
    dll = tmp_path / "LibreHardwareMonitorLib.dll"
    readme = tmp_path / "README.md"
    exe.write_bytes(b"MZ")
    dll.write_bytes(b"MZ")
    readme.write_text("not shipped", encoding="utf-8")

    bundled = vendor_bundle(tmp_path)

    assert bundled == [(dll, "vendor"), (exe, "vendor")]


def test_vendor_bundle_missing_folder_is_empty(tmp_path: Path) -> None:
    missing = tmp_path / "vendor"
    assert not missing.exists()
    assert vendor_bundle(missing) == []


def test_app_data_dir_without_appdata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APPDATA", raising=False)
    with pytest.raises(RuntimeError):
        app_data_dir()
