"""Where Peeky keeps its files: user data under %APPDATA%, bundled tools in vendor/."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_data_dir() -> Path:
    """Return ``%APPDATA%\\Peeky``, creating it if needed."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise RuntimeError("APPDATA is not set; Peeky requires Windows.")
    path = Path(appdata) / "Peeky"
    path.mkdir(parents=True, exist_ok=True)
    return path


def vendor_dir() -> Path:
    """``vendor/`` next to the bundled files in the exe, else in the project root."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "vendor"
    # src/peeky/app/paths.py → parents[3] is the project root.
    return Path(__file__).resolve().parents[3] / "vendor"


_BUNDLE_SUFFIXES = {".exe", ".dll"}


def vendor_bundle(vendor: Path) -> list[tuple[Path, str]]:
    """Files to place in ``_MEIPASS/vendor``: every exe and dll, not the README.

    A missing directory is an empty list, so a spec run without vendor files still builds.
    """
    if not vendor.is_dir():
        return []
    files = [
        path
        for path in vendor.iterdir()
        if path.is_file() and path.suffix.lower() in _BUNDLE_SUFFIXES
    ]
    return [(path, "vendor") for path in sorted(files, key=lambda path: path.name.lower())]
