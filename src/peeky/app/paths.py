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
