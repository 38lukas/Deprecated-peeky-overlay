"""Overlay look as data (M8.1). No Qt.

``OverlayStyle()`` is the built-in theme "Peeky" and matches the M4 tile: same colours,
same padding, same type sizes. ``settings.json`` without ``style`` loads that default.
Colours are stored as ``#RRGGBBAA`` in uppercase. Invalid values fall back one by one
through ``settings_from_data``; unknown keys are ignored.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

_HEX_COLOR = re.compile(r"^#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")

COLOR_FIELDS: tuple[str, ...] = (
    "background",
    "border",
    "text",
    "label",
    "accent",
    "good",
    "warn",
    "bad",
    "graph_reference",
    "graph_fill",
    "effect",
)

# Canonical row order for the Standard layout. The process name is not an id: it stays
# first in every layout.
METRIC_IDS: tuple[str, ...] = (
    "fps",
    "graph",
    "low_1",
    "low_01",
    "stutter",
    "bound",
    "pc_latency",
    "gpu_name",
    "cpu",
    "gpu",
    "vram",
    "ram",
)

_METRIC_ID_SET = frozenset(METRIC_IDS)
_DEFAULT_FONT = "Segoe UI"


class BackgroundShape(StrEnum):
    """Shape drawn behind the overlay text."""

    TILE = "tile"
    PER_ROW = "per_row"
    NONE = "none"


class FontWeight(StrEnum):
    """Weight of the FPS number, values and the GPU title. Labels stay regular."""

    NORMAL = "normal"
    DEMIBOLD = "demibold"
    BOLD = "bold"


class TextEffect(StrEnum):
    """Outline or shadow behind text. ``effect`` is the colour."""

    NONE = "none"
    OUTLINE = "outline"
    SHADOW = "shadow"


class LabelStyle(StrEnum):
    """How much of a row caption is shown."""

    LONG = "long"
    SHORT = "short"
    NONE = "none"


class ValueAlign(StrEnum):
    """Horizontal alignment of the value column."""

    LEFT = "left"
    RIGHT = "right"


class ColorTarget(StrEnum):
    """Where a good/warn/bad colour is painted. "—" stays in the label colour."""

    VALUE = "value"
    VALUE_AND_LABEL = "value_and_label"
    ROW_BACKGROUND = "row_background"


class GraphStyle(StrEnum):
    """How the frametime graph is drawn."""

    LINE = "line"
    BARS = "bars"
    FILLED = "filled"


class WidthMode(StrEnum):
    """Fixed width uses ``width_px``. Auto measurement arrives in M8.5."""

    AUTO = "auto"
    FIXED = "fixed"


class FpsPlacement(StrEnum):
    """Large FPS above the rows, or one row among the others."""

    LARGE = "large"
    ROW = "row"


def parse_color(text: str) -> tuple[int, int, int, int]:
    """Parse ``#RGB``, ``#RRGGBB`` or ``#RRGGBBAA`` into ``(r, g, b, a)``.

    ``#RGB`` expands each nibble (``#ABC`` → ``#AABBCC``) and alpha 255. A missing
    alpha is 255. Any other text raises ``ValueError``.
    """
    if not isinstance(text, str):
        raise ValueError(  # noqa: TRY004 - repair and callers expect ValueError
            f"color must be text, got {type(text).__name__}"
        )
    match = _HEX_COLOR.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid color {text!r}; expected #RGB, #RRGGBB or #RRGGBBAA")
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(channel * 2 for channel in digits) + "FF"
    elif len(digits) == 6:
        digits += "FF"
    red, green, blue, alpha = (int(digits[index : index + 2], 16) for index in (0, 2, 4, 6))
    return red, green, blue, alpha


def color_to_hex(r: int, g: int, b: int, a: int) -> str:
    """Format one colour as ``#RRGGBBAA`` in uppercase."""
    channels = (r, g, b, a)
    if any(isinstance(channel, bool) or not isinstance(channel, int) for channel in channels):
        raise ValueError(f"color channels must be integers, got {channels!r}")
    if any(not (0 <= channel <= 255) for channel in channels):
        raise ValueError(f"color channels must be 0..255, got {channels!r}")
    return f"#{r:02X}{g:02X}{b:02X}{a:02X}"


def normalize_metric_order(ids: object) -> tuple[str, ...]:
    """Drop unknown ids, keep the first occurrence, append missing ids in canonical order.

    ``ids`` must be a list or a tuple. Any other value, including a string, raises
    ``ValueError`` so repair replaces the whole field.
    """
    if isinstance(ids, str) or not isinstance(ids, (list, tuple)):
        raise ValueError(  # noqa: TRY004 - repair replaces the field only on ValueError
            "metric order must be a list of metric ids"
        )
    seen: set[str] = set()
    ordered: list[str] = []
    for item in ids:
        if isinstance(item, str) and item in _METRIC_ID_SET and item not in seen:
            seen.add(item)
            ordered.append(item)
    ordered.extend(metric_id for metric_id in METRIC_IDS if metric_id not in seen)
    return tuple(ordered)


def _stored_color(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(  # noqa: TRY004 - repair drops the field only on ValueError
            f"color must be text, got {type(value).__name__}"
        )
    return color_to_hex(*parse_color(value))


class OverlayStyle(BaseModel):
    """Full overlay look. The defaults are the theme "Peeky" (the M4 tile).

    Frozen. Pixel fields are logical pixels at 100 % scale; painting scales them later.
    Red GPU and CPU limits stay on ``Settings`` and are not repeated here.
    """

    # A style handed in as an instance is checked again, so a ``str`` from a combo box
    # becomes its enum before it reaches the tile (the tile compares enums with ``is``).
    model_config = ConfigDict(extra="ignore", frozen=True, revalidate_instances="always")

    background: str = "#14161CDC"
    border: str = "#00000000"
    text: str = "#F0F2F5FF"
    label: str = "#969CA8FF"
    accent: str = "#F0F2F5FF"
    good: str = "#78C8A0FF"
    warn: str = "#EBC85AFF"
    bad: str = "#F05050FF"
    graph_reference: str = "#C8CDD75A"
    graph_fill: str = "#FFFFFF0E"
    effect: str = "#000000FF"

    background_shape: BackgroundShape = BackgroundShape.TILE
    corner_radius_px: int = Field(default=10, ge=0, le=24)
    border_px: int = Field(default=0, ge=0, le=4)
    padding_x_px: int = Field(default=16, ge=4, le=32)
    padding_y_px: int = Field(default=12, ge=4, le=32)
    row_gap_px: int = Field(default=2, ge=0, le=16)
    section_gap_px: int = Field(default=8, ge=0, le=32)

    font_family: str = _DEFAULT_FONT
    font_weight: FontWeight = Field(
        default=FontWeight.DEMIBOLD,
        description=(
            "Weight of the FPS number, values and the GPU title only. Labels and the "
            "process name stay regular, which matches M4."
        ),
    )
    process_pt: float = Field(default=10.0, ge=6, le=72)
    fps_pt: float = Field(default=26.0, ge=6, le=96)
    value_pt: float = Field(default=11.0, ge=6, le=72)
    label_pt: float = Field(default=11.0, ge=6, le=72)
    text_effect: TextEffect = TextEffect.NONE
    outline_px: int = Field(default=1, ge=1, le=4)
    shadow_px: int = Field(default=1, ge=1, le=3)
    label_style: LabelStyle = LabelStyle.LONG
    show_units: bool = True
    value_align: ValueAlign = ValueAlign.LEFT
    tabular_figures: bool = Field(
        default=True,
        description="Prefer tabular figures (QFont feature tnum) when the font provides them.",
    )

    fps_bad: int = Field(default=30, ge=1, le=240)
    fps_warn: int = Field(default=60, ge=1, le=500)
    fps_bad_enabled: bool = True
    fps_warn_enabled: bool = True
    fps_relative_to_hz: bool = False
    low_bad_ratio: float = Field(default=0.50, ge=0.05, le=1.0)
    low_warn_ratio: float = Field(default=0.75, ge=0.05, le=1.0)
    low_bad_enabled: bool = True
    low_warn_enabled: bool = True
    gpu_temp_warn_c: int = Field(default=80, ge=40, le=110)
    cpu_temp_warn_c: int = Field(default=85, ge=40, le=110)
    temp_warn_enabled: bool = True
    temp_bad_enabled: bool = True
    stutter_warn: int = Field(default=3, ge=0, le=100)
    stutter_bad: int = Field(default=10, ge=1, le=200)
    stutter_warn_enabled: bool = True
    stutter_bad_enabled: bool = True
    color_target: ColorTarget = ColorTarget.VALUE

    width_mode: WidthMode = WidthMode.FIXED
    width_px: int = Field(default=280, ge=120, le=800)
    fps_placement: FpsPlacement = FpsPlacement.LARGE
    graph_height_px: int = Field(default=52, ge=24, le=120)
    graph_style: GraphStyle = GraphStyle.LINE
    show_graph_reference: bool = True
    show_stutter_marks: bool = True
    metric_order: tuple[str, ...] = METRIC_IDS

    @field_validator(*COLOR_FIELDS, mode="before")
    @classmethod
    def _normalize_color(cls, value: object) -> str:
        return _stored_color(value)

    @field_validator("font_family", mode="before")
    @classmethod
    def _blank_font_is_segoe(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or _DEFAULT_FONT
        return value

    @field_validator("metric_order", mode="before")
    @classmethod
    def _normalize_metric_order(cls, value: object) -> tuple[str, ...]:
        return normalize_metric_order(value)
