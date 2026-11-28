"""The settings model: every user choice with its default and allowed range (M4.1).

Pure pydantic, no Qt. Unknown keys are ignored so older and newer files still load.
``style`` (M8.1) is the overlay look; a file without it loads the theme "Peeky".
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from peeky.settings.style import OverlayStyle


class Corner(StrEnum):
    """Screen corner the overlay tile sticks to."""

    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"


class Layout(StrEnum):
    """Overlay layouts (M4.4)."""

    FPS_ONLY = "fps_only"
    COMPACT = "compact"
    STANDARD = "standard"
    BENCHMARK = "benchmark"
    BAR = "bar"


CORNER_LABELS: dict[Corner, str] = {
    Corner.TOP_LEFT: "Oben links",
    Corner.TOP_RIGHT: "Oben rechts",
    Corner.BOTTOM_LEFT: "Unten links",
    Corner.BOTTOM_RIGHT: "Unten rechts",
}

LAYOUT_LABELS: dict[Layout, str] = {
    Layout.FPS_ONLY: "Nur FPS",
    Layout.COMPACT: "Kompakt",
    Layout.STANDARD: "Standard",
    Layout.BENCHMARK: "Benchmark",
    Layout.BAR: "Leiste",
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


class GameProfile(_Model):
    """Per-process overlay choices (M7.3, M8.8, M9.2). No position or opacity.

    Stored on ``Settings.profiles`` under the process name. Lookup ignores case.
    ``theme`` is a theme name (built-in or user theme); ``None`` keeps the general look.
    ``borderless_auto`` makes the game's window borderless when it becomes the target
    (only in window mode); it is not an overlay setting and has no ``Settings`` field.

    Layout, corner and the hint switches are optional: ``None`` keeps the general value.
    A profile saved from the tray sets all of them; one made only for "Randlos
    automatisch" sets none, so it does not pin layout, corner or position. Older files
    with full profiles load unchanged.
    """

    layout: Layout | None = None
    corner: Corner | None = None
    hints_enabled: bool | None = None
    hint_low: bool | None = None
    hint_temp: bool | None = None
    hint_throttle: bool | None = None
    hint_playtime: bool | None = None
    hint_vsync: bool | None = None
    hint_fullscreen: bool | None = None
    hint_presentmon: bool | None = None
    theme: str | None = None
    borderless_auto: bool = False

    @field_validator("theme", mode="before")
    @classmethod
    def _blank_theme_is_none(cls, value: object) -> object:
        """An empty theme name means "general look"."""
        if isinstance(value, str):
            return value.strip() or None
        return value


class MetricToggles(_Model):
    """One checkbox per value in the settings dialog (M4.6)."""

    fps: bool = True
    graph: bool = True
    low_1: bool = True
    low_01: bool = True
    stutter: bool = True
    bound: bool = True
    pc_latency: bool = True
    gpu_name: bool = True
    cpu: bool = True
    gpu: bool = True
    vram: bool = True
    ram: bool = True


_DEFAULT_FAVORITE_THEMES = ("Peeky", "Minimal")


class Settings(_Model):
    """All persistent settings. Immutable: change them through ``SettingsStore.update``.

    ``style`` is the overlay look. ``OverlayStyle()`` is the theme "Peeky" (the M4 tile).
    ``theme_name`` is the display name only. ``favorite_themes`` is what a later hotkey
    cycles through.
    """

    overlay_visible: bool = True
    click_through: bool = True
    corner: Corner = Corner.TOP_LEFT
    offset_px: int = Field(default=24, ge=0, le=500)
    free_position: FreePosition | None = None
    opacity: float = Field(default=0.85, ge=0.2, le=1.0)
    scale_percent: int = Field(default=100, ge=75, le=200)
    layout: Layout = Layout.STANDARD
    metrics: MetricToggles = MetricToggles()
    graph_frames: int = Field(default=240, ge=60, le=1000)
    sensor_interval_ms: int = Field(default=1000, ge=250, le=10_000)
    refresh_hz: int = Field(default=20, ge=5, le=60)
    pinned_process: str | None = None
    meme_mode: bool = False
    hints_enabled: bool = True
    hint_low: bool = True
    hint_temp: bool = True
    hint_throttle: bool = True
    hint_playtime: bool = False
    hint_vsync: bool = True  # M9.3
    hint_fullscreen: bool = True  # M9.4: likely exclusive fullscreen
    hint_presentmon: bool = True  # PresentMon gave up: no FPS
    # Same limits as the red temperature step (M8.4). Hints and that colour share them.
    gpu_temp_limit_c: int = Field(default=83, ge=50, le=110)
    cpu_temp_limit_c: int = Field(default=90, ge=50, le=110)
    playtime_minutes: int = Field(default=120, ge=15, le=720)
    autostart: bool = False
    profiles: dict[str, GameProfile] = Field(default_factory=dict)
    benchmark_seconds: int = Field(default=60, ge=10, le=600)
    first_run_done: bool = False
    style: OverlayStyle = OverlayStyle()
    theme_name: str = "Peeky"
    favorite_themes: tuple[str, ...] = _DEFAULT_FAVORITE_THEMES

    @field_validator("pinned_process", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        """An empty process name field means "no pinned process"."""
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("theme_name", mode="before")
    @classmethod
    def _blank_theme_is_peeky(cls, value: object) -> object:
        """An empty display name means the built-in theme "Peeky"."""
        if isinstance(value, str):
            return value.strip() or "Peeky"
        return value

    @field_validator("favorite_themes", mode="before")
    @classmethod
    def _clean_favorite_themes(cls, value: object) -> object:
        """Drop blank names. If nothing remains, use Peeky and Minimal."""
        if isinstance(value, str) or not isinstance(value, (list, tuple)):
            raise ValueError(  # noqa: TRY004 - repair drops the field only on ValueError
                "favorite themes must be a list of names"
            )
        names: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError(  # noqa: TRY004 - repair drops the field only on ValueError
                    "favorite theme names must be text"
                )
            name = item.strip()
            if name:
                names.append(name)
        return tuple(names) if names else _DEFAULT_FAVORITE_THEMES


def settings_from_data(data: object) -> tuple[Settings, list[str]]:
    """Validate loaded JSON data, replacing only the invalid fields with their defaults.

    Returns the settings and one message per dropped value (empty if all was valid). A
    non-object top level gives the defaults. Invalid nested values (e.g. ``metrics.fps``)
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
