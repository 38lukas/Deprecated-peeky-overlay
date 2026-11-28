"""German labels for the appearance choices (M8.1). The dialog reads these later.

The enum types live in ``style`` so the model does not import this module.
"""

from __future__ import annotations

from peeky.settings.style import (
    BackgroundShape,
    ColorTarget,
    FontWeight,
    FpsPlacement,
    GraphStyle,
    LabelStyle,
    TextEffect,
    ValueAlign,
    WidthMode,
)

BACKGROUND_SHAPE_LABELS: dict[BackgroundShape, str] = {
    BackgroundShape.TILE: "Kachel",
    BackgroundShape.PER_ROW: "Je Zeile",
    BackgroundShape.NONE: "Keiner",
}

FONT_WEIGHT_LABELS: dict[FontWeight, str] = {
    FontWeight.NORMAL: "Normal",
    FontWeight.DEMIBOLD: "Halbfett",
    FontWeight.BOLD: "Fett",
}

TEXT_EFFECT_LABELS: dict[TextEffect, str] = {
    TextEffect.NONE: "Keiner",
    TextEffect.OUTLINE: "Kontur",
    TextEffect.SHADOW: "Schatten",
}

LABEL_STYLE_LABELS: dict[LabelStyle, str] = {
    LabelStyle.LONG: "Lang",
    LabelStyle.SHORT: "Kurz",
    LabelStyle.NONE: "Keine",
}

VALUE_ALIGN_LABELS: dict[ValueAlign, str] = {
    ValueAlign.LEFT: "Linksbündig",
    ValueAlign.RIGHT: "Rechtsbündig",
}

COLOR_TARGET_LABELS: dict[ColorTarget, str] = {
    ColorTarget.VALUE: "Nur der Wert",
    ColorTarget.VALUE_AND_LABEL: "Wert und Beschriftung",
    ColorTarget.ROW_BACKGROUND: "Zeilenhintergrund",
}

GRAPH_STYLE_LABELS: dict[GraphStyle, str] = {
    GraphStyle.LINE: "Linie",
    GraphStyle.BARS: "Balken",
    GraphStyle.FILLED: "Gefüllt",
}

WIDTH_MODE_LABELS: dict[WidthMode, str] = {
    WidthMode.AUTO: "Automatisch",
    WidthMode.FIXED: "Fest",
}

FPS_PLACEMENT_LABELS: dict[FpsPlacement, str] = {
    FpsPlacement.LARGE: "Groß oben",
    FpsPlacement.ROW: "Als normale Zeile",
}
