r"""Load and save ``%APPDATA%\Peeky\settings.json`` (M4.1).

Loading never fails: a missing file gives the defaults, broken JSON gives the defaults, and
invalid single values fall back to their defaults while the rest is kept. Every problem is
logged. Saving is atomic: a temp file in the same folder, then ``os.replace``.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from loguru import logger

from peeky.app.paths import app_data_dir
from peeky.settings.model import Settings, settings_from_data

SETTINGS_FILE = "settings.json"


def default_settings_path() -> Path:
    r"""``%APPDATA%\Peeky\settings.json``."""
    return app_data_dir() / SETTINGS_FILE


def load_settings(path: Path | None = None) -> Settings:
    """Read the settings file; on any problem log it and use defaults where needed."""
    path = path or default_settings_path()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.info("No settings file at {}, using defaults", path)
        return Settings()
    except (OSError, UnicodeDecodeError) as exc:
        logger.error("Cannot read settings file {}: {}; using defaults", path, exc)
        return Settings()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        logger.error("Settings file {} is not valid JSON ({}); using defaults", path, exc)
        return Settings()
    settings, problems = settings_from_data(data)
    for problem in problems:
        logger.error("Invalid setting in {}, using default: {}", path, problem)
    return settings


def save_settings(settings: Settings, path: Path | None = None) -> None:
    """Write the settings atomically as indented UTF-8 JSON. Raises ``OSError`` on failure."""
    path = path or default_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(settings.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


class SettingsStore:
    """Holds the current settings and saves every change. Used by dialog, hotkeys and tray.

    Not thread-safe: use it from the Qt main thread only.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or default_settings_path()
        self._settings = load_settings(self._path)

    @property
    def path(self) -> Path:
        return self._path

    @property
    def settings(self) -> Settings:
        return self._settings

    def update(self, **changes: Any) -> Settings:
        """Apply and save ``changes``; return the new settings.

        Raises ``ValueError`` for unknown field names and ``pydantic.ValidationError`` for
        invalid values; the current settings stay unchanged then. If saving fails the new
        settings are still used for this run and the error is logged.
        """
        unknown = set(changes) - set(Settings.model_fields)
        if unknown:
            raise ValueError(f"unknown settings: {', '.join(sorted(unknown))}")
        merged = {**self._settings.model_dump(), **changes}
        self._settings = Settings.model_validate(merged)
        try:
            save_settings(self._settings, self._path)
        except OSError as exc:
            logger.error("Cannot save settings to {}: {}", self._path, exc)
        return self._settings
