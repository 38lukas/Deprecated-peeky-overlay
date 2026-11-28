"""Read and write theme files (M8.6).

A file is UTF-8 JSON::

    {"peeky_theme": 1, "name": "…", "style": {}}

``style`` is an ``OverlayStyle`` and nothing else. Invalid single fields are dropped and
reported; the rest is kept. Tests pass a directory. Only :func:`themes_dir` uses
``%APPDATA%\\Peeky\\themes``.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

from loguru import logger
from pydantic import ValidationError

from peeky.app.paths import app_data_dir
from peeky.settings.style import OverlayStyle
from peeky.settings.themes import ThemeError

_THEME_VERSION = 1
_FILENAME_PUNCTUATION = set('<>:"/\\|?*')


def themes_dir() -> Path:
    """``%APPDATA%\\Peeky\\themes``, created if needed."""
    path = app_data_dir() / "themes"
    path.mkdir(parents=True, exist_ok=True)
    return path


def export_theme(path: Path, name: str, style: OverlayStyle) -> None:
    """Write one theme file. Parents are created. Only version, name and style."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "peeky_theme": _THEME_VERSION,
        "name": name,
        "style": style.model_dump(mode="json"),
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def import_theme(path: Path) -> tuple[str, OverlayStyle, list[str]]:
    """Load ``(name, style, repairs)``. Structural problems raise ``ThemeError``.

    ``name`` is the JSON string when that value is a non-empty string, otherwise
    ``path.stem``. One invalid style field is dropped and listed in ``repairs``; unknown
    style keys are ignored and are not repairs.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ThemeError(f"cannot read theme {path}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ThemeError(f"theme {path.name} is not valid JSON") from exc
    if not isinstance(data, dict):
        raise ThemeError(f"theme {path.name} must be a JSON object")
    version = data.get("peeky_theme")
    if isinstance(version, bool) or not isinstance(version, int) or version != _THEME_VERSION:
        raise ThemeError(f"theme {path.name} must have peeky_theme {_THEME_VERSION}")
    raw_style = data.get("style")
    if not isinstance(raw_style, dict):
        raise ThemeError(f"theme {path.name} must contain a style object")
    style, repairs = _repair_style(raw_style)
    raw_name = data.get("name")
    name = raw_name if isinstance(raw_name, str) and raw_name != "" else path.stem
    return name, style, repairs


def sanitize_theme_filename(name: str) -> str:
    """Windows file stem: strip, drop reserved and control characters, then trailing dots.

    An empty result becomes ``Theme``.
    """
    stripped = name.strip()
    kept = [
        char
        for char in stripped
        if char not in _FILENAME_PUNCTUATION and unicodedata.category(char) != "Cc"
    ]
    cleaned = "".join(kept).rstrip(". ")
    return cleaned or "Theme"


def theme_file(directory: Path, name: str) -> Path:
    """``{sanitize(name)}.json``, or ``"{stem} (2).json"`` and so on. Never overwrites."""
    stem = sanitize_theme_filename(name)
    path = directory / f"{stem}.json"
    if not path.exists():
        return path
    number = 2
    while True:
        path = directory / f"{stem} ({number}).json"
        if not path.exists():
            return path
        number += 1


def save_user_theme(directory: Path, name: str, style: OverlayStyle) -> Path:
    """Pick a free file name, write the theme, and return that path."""
    path = theme_file(directory, name)
    export_theme(path, name, style)
    return path


def list_user_themes(directory: Path) -> tuple[tuple[str, OverlayStyle], ...]:
    """Every ``*.json`` that imports, sorted by name. A missing directory is empty.

    A file ``import_theme`` rejects is skipped and logged. Import itself still raises.
    """
    if not directory.is_dir():
        return ()
    loaded: list[tuple[str, OverlayStyle]] = []
    for path in directory.glob("*.json"):
        if not path.is_file():
            continue
        try:
            name, style, _repairs = import_theme(path)
        except ThemeError as exc:
            logger.error("Skipping broken theme file {}: {}", path, exc)
            continue
        loaded.append((name, style))
    loaded.sort(key=lambda item: item[0])
    return tuple(loaded)


def _repair_style(raw: dict[str, Any]) -> tuple[OverlayStyle, list[str]]:
    """Drop invalid fields one by one, the same way ``settings_from_data`` does."""
    copied = _deep_copy(raw)
    if not isinstance(copied, dict):
        raise ThemeError("theme style must be an object")
    data: dict[str, Any] = copied
    repairs: list[str] = []
    while True:
        try:
            return OverlayStyle.model_validate(data), repairs
        except ValidationError as exc:
            removed = False
            for error in exc.errors():
                field = _drop(data, error["loc"])
                if field:
                    removed = True
                    repairs.append(f"{field}: {error['msg']} (input: {error.get('input')!r})")
            if not removed:
                raise ThemeError("could not repair theme style") from exc


def _deep_copy(value: object) -> object:
    if isinstance(value, dict):
        return {key: _deep_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_deep_copy(item) for item in value]
    return value


def _drop(data: dict[str, Any], loc: tuple[int | str, ...]) -> str:
    """Remove the deepest existing key along ``loc``; return its dotted path, or ""."""
    container: object = data
    found: tuple[dict[Any, Any], int | str] | None = None
    parts: list[str] = []
    for key in loc:
        if not isinstance(container, dict) or key not in container:
            break
        found = (container, key)
        parts.append(str(key))
        container = container[key]
    if found is None:
        return ""
    parent, key = found
    del parent[key]
    return ".".join(parts)
