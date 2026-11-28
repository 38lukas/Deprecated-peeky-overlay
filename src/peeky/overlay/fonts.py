"""Fonts and text effects for the tile (M8.3). Qt is allowed here.

``choose_family`` is pure: it does not ask Qt which fonts are installed. The tile
passes ``QFontDatabase.families()``. A missing family is logged once, not once
per frame.

Outline paths (text + font + outline width) are kept in an LRU with 256 entries
(M8.9) for the fallback that strokes the whole path. The fast way for "Kontur"
draws cached images, see ``outline.py``.
"""

from __future__ import annotations

from collections.abc import Sequence

from loguru import logger
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath

from peeky.overlay.outline import draw_outlined, features, outline_pen
from peeky.overlay.render_cache import OUTLINE_CACHE_SIZE, LruCache
from peeky.settings import FontWeight, TextEffect

FALLBACK_FAMILY = "Segoe UI"

FONT_WEIGHTS: dict[FontWeight, QFont.Weight] = {
    FontWeight.NORMAL: QFont.Weight.Normal,
    FontWeight.DEMIBOLD: QFont.Weight.DemiBold,
    FontWeight.BOLD: QFont.Weight.Bold,
}

_logged_missing: set[str] = set()

_OutlineKey = tuple[str, str, tuple[tuple[str, int], ...], int]
outline_paths: LruCache[_OutlineKey, QPainterPath] = LruCache(OUTLINE_CACHE_SIZE)


def choose_family(requested: str, installed: Sequence[str]) -> str:
    """Return ``requested`` when it is installed, otherwise ``Segoe UI``.

    Matching ignores case. The returned text is the requested spelling, not the
    spelling from ``installed``.
    """
    folded = requested.casefold()
    for name in installed:
        if name.casefold() == folded:
            return requested
    return FALLBACK_FAMILY


def resolved_family(requested: str, installed: Sequence[str]) -> str:
    """``choose_family`` plus one warning per missing requested family."""
    chosen = choose_family(requested, installed)
    missing = chosen == FALLBACK_FAMILY and requested.casefold() != FALLBACK_FAMILY.casefold()
    if missing and requested not in _logged_missing:
        _logged_missing.add(requested)
        logger.warning("Schrift „{}“ ist nicht installiert. Peeky nutzt Segoe UI.", requested)
    return chosen


def make_font(family: str, points: float, weight: QFont.Weight) -> QFont:
    """One face. ``family`` is already chosen; this does not fall back again."""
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

    Returns whether the feature was applied. The tile stores that on
    ``TileStyle.tabular_ok`` for the appearance dialog. A string tag is tried
    first; if that binding rejects it, the same call goes through ``QFont.Tag``.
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


def _outline_key(text: str, font: QFont, outline_px: int) -> _OutlineKey:
    return (text, font.key(), features(font), outline_px)


def outline_path(text: str, font: QFont, outline_px: int) -> QPainterPath:
    """The glyph path of ``text`` at the origin (baseline at y = 0), from the LRU."""
    key = _outline_key(text, font, outline_px)
    path = outline_paths.get(key)
    if path is None:
        path = QPainterPath()
        path.addText(QPointF(0.0, 0.0), font, text)
        outline_paths.put(key, path)
    return path


def effect_padding(effect: TextEffect, outline_px: int, shadow_px: int) -> int:
    """Extra padding so a stroke or shadow is not clipped. ``none`` adds nothing."""
    if effect == TextEffect.OUTLINE:
        return outline_px
    if effect == TextEffect.SHADOW:
        return shadow_px
    return 0


def draw_text(
    painter: QPainter,
    x: float,
    baseline: float,
    text: str,
    color: QColor,
    effect: TextEffect,
    effect_color: QColor,
    outline_px: int,
    shadow_px: int,
) -> None:
    """Draw ``text`` with the painter's current font.

    Outline (``outline_px`` is already scaled) comes from the image caches in
    ``outline.py``; where they cannot help, it strokes and fills the text path. Shadow draws the same text ``shadow_px`` to the right and down, then the
    real text. ``none`` is ``drawText``.
    """
    if not text:
        return
    if effect == TextEffect.OUTLINE and outline_px > 0:
        if draw_outlined(painter, x, baseline, text, color, effect_color, outline_px):
            return
        path = outline_path(text, painter.font(), outline_px).translated(float(x), float(baseline))
        painter.save()
        painter.strokePath(path, outline_pen(effect_color, outline_px))
        painter.fillPath(path, color)
        painter.restore()
        return
    if effect == TextEffect.SHADOW and shadow_px > 0:
        painter.save()
        painter.setPen(effect_color)
        painter.drawText(int(x + shadow_px), int(baseline + shadow_px), text)
        painter.setPen(color)
        painter.drawText(int(x), int(baseline), text)
        painter.restore()
        return
    painter.setPen(color)
    painter.drawText(int(x), int(baseline), text)
