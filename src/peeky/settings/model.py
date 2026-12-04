"""The settings model: every user choice with its default and allowed range (M4.1).

Pure pydantic, no Qt. Unknown keys are ignored so older and newer files still load.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Corner(StrEnum):
    """Screen corner the overlay tile sticks to."""

    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"


class Layout(StrEnum):
    """Overlay layouts (M4.4)."""

    COMPACT = "compact"
    STANDARD = "standard"


CORNER_LABELS: dict[Corner, str] = {
    Corner.TOP_LEFT: "Oben links",
    Corner.TOP_RIGHT: "Oben rechts",
    Corner.BOTTOM_LEFT: "Unten links",
    Corner.BOTTOM_RIGHT: "Unten rechts",
}

LAYOUT_LABELS: dict[Layout, str] = {
    Layout.COMPACT: "Kompakt",
    Layout.STANDARD: "Standard",
}


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class FreePosition(_Model):
    """Where the tile was dragged to, as a fraction of the monitor's available area.

    ``x`` and ``y`` locate the tile's top-left corner: 0.0 is the left/top edge, 1.0 the
    right/bottom edge. Fractions survive resolution and DPI changes. The monitor itself is
    not stored: the overlay follows the target game's monitor (M4.5), and the fraction is
    applied there. The window code clamps the tile so it stays fully visible.
    """

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)


class Settings(_Model):
    """All persistent settings. Immutable: change them through ``SettingsStore.update``."""

    overlay_visible: bool = True
    click_through: bool = True
    corner: Corner = Corner.TOP_LEFT
    free_position: FreePosition | None = None
    opacity: float = Field(default=0.85, ge=0.2, le=1.0)
    scale_percent: int = Field(default=100, ge=75, le=200)
    layout: Layout = Layout.STANDARD


def settings_from_data(data: object) -> tuple[Settings, list[str]]:
    """Validate loaded JSON data, replacing only the invalid fields with their defaults.

    Returns the settings and one message per dropped value (empty if all was valid). A
    non-object top level gives the defaults. Invalid nested values (e.g. ``free_position.x``)
    fall back one by one; if a nested object cannot be repaired, the whole field does.
    """
    if not isinstance(data, dict):
        return Settings(), [f"expected a JSON object, got {type(data).__name__}"]
    data = _deep_copy(data)
    problems: list[str] = []
    while True:
        try:
            return Settings.model_validate(data), problems
        except ValidationError as exc:
            removed = False
            for error in exc.errors():
                path = _drop(data, error["loc"])
                if path:
                    removed = True
                    problems.append(f"{path}: {error['msg']} (input: {error.get('input')!r})")
            if not removed:
                problems.append(f"could not repair settings: {exc}")
                return Settings(), problems


def _deep_copy(value: object) -> object:
    if isinstance(value, dict):
        return {key: _deep_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_deep_copy(item) for item in value]
    return value


def _drop(data: dict, loc: tuple[int | str, ...]) -> str:
    """Remove the deepest existing key along ``loc``; return its dotted path, or ""."""
    container: object = data
    found: tuple[dict, str] | None = None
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
