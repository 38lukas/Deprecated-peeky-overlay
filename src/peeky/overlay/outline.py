"""Outlined text from cached images (M8.9). Qt is allowed here.

Stroking a text path with round joins costs about 1 ms per line at
devicePixelRatio 2, far too much for 20 repaints a second. So the text effect
"Kontur" is drawn from images:

- ``glyph_layouts`` (LRU, 256): text + font → glyphs with the positions
  ``QTextLayout`` gives. ``QPainterPath.addText`` lays text out the same way.
- ``glyph_images`` (LRU, 1024): one glyph stroked (outline) or filled, per outline
  width, colour, devicePixelRatio and quarter-pixel offset, in device pixels.
- ``text_images`` (LRU, 256): a whole text, outline below and fill on top, put
  together from the glyph images. Drawing it is one blit at the exact device pixel.

A new value only composes glyph images that already exist, so it never strokes a
path again after the first frames. Against one stroke and fill of the whole line,
pixels where two glyph outlines overlap at an anti-aliased edge can differ by a
few levels. Without usable raw fonts (the "offscreen" test platform) or under a
rotating or scaling transform, ``draw_outlined`` returns ``False`` and the caller
strokes the whole path.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QRawFont,
    QTextLayout,
    QTransform,
)

from peeky.overlay.render_cache import OUTLINE_CACHE_SIZE, LruCache

GLYPH_CACHE_SIZE = 1024
_SUBPIXEL_STEPS = 4
_STROKE = 0
_FILL = 1

TextKey = tuple[str, str, tuple[tuple[str, int], ...]]
_RawKey = tuple[str, str, str, float, int, int]
# One glyph: raw font key, raw font, glyph index, x and y from the baseline origin.
_Glyph = tuple[_RawKey, QRawFont, int, float, float]
# (image without devicePixelRatio, left, top): image pixel (0, 0) lies at device
# ``origin pixel + (left, top)``.
_Placed = tuple[QImage, int, int]

# ``None``: no usable raw font; the caller strokes the whole path.
glyph_layouts: LruCache[TextKey, tuple[_Glyph, ...] | None] = LruCache(OUTLINE_CACHE_SIZE)
glyph_images: LruCache[tuple[object, ...], _Placed] = LruCache(GLYPH_CACHE_SIZE)
text_images: LruCache[tuple[object, ...], _Placed] = LruCache(OUTLINE_CACHE_SIZE)


def features(font: QFont) -> tuple[tuple[str, int], ...]:
    """OpenType features of ``font`` (``tnum``); ``QFont.key()`` may leave them out."""
    tags = getattr(font, "featureTags", None)
    if not callable(tags):
        return ()
    return tuple((tag.toString(), font.featureValue(tag)) for tag in tags())


def text_key(text: str, font: QFont) -> TextKey:
    return (text, font.key(), features(font))


def outline_pen(color: QColor, outline_px: int) -> QPen:
    pen = QPen(color, float(outline_px))
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def clear() -> None:
    """Drop every cached layout and image."""
    glyph_layouts.clear()
    glyph_images.clear()
    text_images.clear()


def _subpixel(value: float) -> tuple[int, float]:
    """Whole device pixel and a sub-pixel part rounded to a quarter pixel."""
    whole = math.floor(value)
    part = round((value - whole) * _SUBPIXEL_STEPS) / _SUBPIXEL_STEPS
    if part >= 1.0:
        return whole + 1, 0.0
    return whole, part


def _glyphs(text: str, font: QFont) -> tuple[_Glyph, ...] | None:
    key = text_key(text, font)
    if key in glyph_layouts:
        return glyph_layouts.get(key)
    layout = QTextLayout(text, font)
    layout.beginLayout()
    line = layout.createLine()
    layout.endLayout()
    ascent = line.ascent()
    found: list[_Glyph] = []
    for run in layout.glyphRuns():
        raw = run.rawFont()
        if not raw.isValid() or raw.pixelSize() <= 0:
            glyph_layouts.put(key, None)
            return None
        raw_key = (
            font.key(),
            raw.familyName(),
            raw.styleName(),
            raw.pixelSize(),
            raw.weight(),
            int(raw.style().value),
        )
        for index, position in zip(run.glyphIndexes(), run.positions(), strict=True):
            found.append((raw_key, raw, index, position.x(), position.y() - ascent))
    glyphs = tuple(found)
    glyph_layouts.put(key, glyphs)
    return glyphs


def _render(
    path: QPainterPath, kind: int, color: QColor, outline_px: int, dpr: float, fx: float, fy: float
) -> _Placed:
    """Stroke or fill ``path`` (at the origin) with the origin at device ``(fx, fy)``."""
    bounds = path.boundingRect()
    pad = (outline_px / 2 if kind == _STROKE else 0) + 2
    left = math.floor((bounds.left() - pad) * dpr)
    top = math.floor((bounds.top() - pad) * dpr)
    right = math.ceil((bounds.right() + pad) * dpr) + 1
    bottom = math.ceil((bounds.bottom() + pad) * dpr) + 1
    image = QImage(
        max(right - left, 1), max(bottom - top, 1), QImage.Format.Format_ARGB32_Premultiplied
    )
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(fx - left, fy - top)
        painter.scale(dpr, dpr)
        if kind == _STROKE:
            painter.strokePath(path, outline_pen(color, outline_px))
        else:
            painter.fillPath(path, color)
    finally:
        painter.end()
    return image, left, top


def _glyph_image(
    glyph: _Glyph, kind: int, color: QColor, outline_px: int, dpr: float, fx: float, fy: float
) -> _Placed:
    raw_key, raw, index, _gx, _gy = glyph
    key = (raw_key, index, kind, outline_px, color.rgba(), dpr, fx, fy)
    placed = glyph_images.get(key)
    if placed is None:
        placed = _render(raw.pathForGlyph(index), kind, color, outline_px, dpr, fx, fy)
        glyph_images.put(key, placed)
    return placed


def _compose(
    glyphs: tuple[_Glyph, ...],
    color: QColor,
    effect_color: QColor,
    outline_px: int,
    dpr: float,
    fox: float,
    foy: float,
) -> _Placed:
    """All glyph outlines, then all glyph fills, into one image."""
    pieces: list[tuple[int, int, QImage]] = []
    for kind, paint in ((_STROKE, effect_color), (_FILL, color)):
        for glyph in glyphs:
            ix, fx = _subpixel(fox + glyph[3] * dpr)
            iy, fy = _subpixel(foy + glyph[4] * dpr)
            image, left, top = _glyph_image(glyph, kind, paint, outline_px, dpr, fx, fy)
            pieces.append((ix + left, iy + top, image))
    if not pieces:
        return QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied), 0, 0
    left = min(x for x, _y, _image in pieces)
    top = min(y for _x, y, _image in pieces)
    right = max(x + image.width() for x, _y, image in pieces)
    bottom = max(y + image.height() for _x, y, image in pieces)
    canvas = QImage(right - left, bottom - top, QImage.Format.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    try:
        for x, y, image in pieces:
            painter.drawImage(x - left, y - top, image)
    finally:
        painter.end()
    return canvas, left, top


def draw_outlined(
    painter: QPainter,
    x: float,
    baseline: float,
    text: str,
    color: QColor,
    effect_color: QColor,
    outline_px: int,
) -> bool:
    """Outline and fill ``text`` from the image caches.

    Uses the painter's font. ``False`` when it cannot (no raw fonts, or a
    transform that is more than a translation); then nothing is painted.
    """
    world = painter.worldTransform()
    if world.type().value > QTransform.TransformationType.TxTranslate.value:
        return False
    dpr = painter.device().devicePixelRatioF()
    iox, fox = _subpixel((x + world.dx()) * dpr)
    ioy, foy = _subpixel((baseline + world.dy()) * dpr)
    font = painter.font()
    key = (text_key(text, font), outline_px, color.rgba(), effect_color.rgba(), dpr, fox, foy)
    placed = text_images.get(key)
    if placed is None:
        glyphs = _glyphs(text, font)
        if glyphs is None:
            return False
        placed = _compose(glyphs, color, effect_color, outline_px, dpr, fox, foy)
        placed[0].setDevicePixelRatio(dpr)
        text_images.put(key, placed)
    image, left, top = placed
    painter.save()
    painter.resetTransform()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    painter.drawImage(QPointF((iox + left) / dpr, (ioy + top) / dpr), image)
    painter.restore()
    return True
