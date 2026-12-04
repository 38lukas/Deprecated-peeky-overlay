"""The fixed tile font (M8.3). Qt is allowed here.

The tile uses Segoe UI with tabular figures, so numbers do not jitter.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtGui import QFont

FONT_FAMILY = "Segoe UI"


def make_font(family: str, points: float, weight: QFont.Weight) -> QFont:
    """One face of ``family`` at ``points`` and ``weight``."""
    font = QFont(family)
    font.setPointSizeF(points)
    font.setWeight(weight)
    return font


def _enable_tnum(font: QFont) -> None:
    """``setFeature("tnum", 1)``. This PySide build wants a ``QFont.Tag``."""
    try:
        font.setFeature("tnum", 1)
    except (TypeError, ValueError):
        font.setFeature(QFont.Tag("tnum"), 1)


def enable_tabular(fonts: Sequence[QFont]) -> bool:
    """Turn on tabular figures when ``QFont.setFeature`` exists. Never raises.

    Returns whether the feature was applied. A string tag is tried first; if that
    binding rejects it, the same call goes through ``QFont.Tag``.
    """
    if not fonts:
        return False
    setter = getattr(fonts[0], "setFeature", None)
    if not callable(setter):
        return False
    try:
        for font in fonts:
            _enable_tnum(font)
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return False
    return True
