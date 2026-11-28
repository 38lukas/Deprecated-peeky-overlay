"""WCAG 2 contrast for overlay text (M8.7). No Qt.

Relative luminance follows the sRGB formula. A partly transparent background is
composited over black and over white; the worse ratio counts. Below 3:1 with
neither outline nor shadow, one German hint is returned.
"""

from __future__ import annotations

from peeky.settings import OverlayStyle, TextEffect, parse_color

_WARNING = "Text könnte auf hellen Szenen schwer lesbar sein"
_MIN_RATIO = 3.0


def _linear(channel: float) -> float:
    """sRGB channel (0..255) to linear light."""
    c = channel / 255
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _luminance(red: float, green: float, blue: float) -> float:
    return 0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue)


def _ratio(
    foreground: tuple[float, float, float],
    background: tuple[float, float, float],
) -> float:
    lighter = _luminance(*foreground)
    darker = _luminance(*background)
    if lighter < darker:
        lighter, darker = darker, lighter
    return (lighter + 0.05) / (darker + 0.05)


def contrast_ratio(foreground: tuple[int, int, int], background: tuple[int, int, int]) -> float:
    """(Llighter + 0.05) / (Ldarker + 0.05). White on black is 21, identical colours are 1."""
    return _ratio(foreground, background)


def _over(red: int, green: int, blue: int, alpha: int, base: int) -> tuple[float, float, float]:
    """Composite one colour over a solid ``base`` (0 or 255). ``a = alpha / 255``."""
    a = alpha / 255
    keep = 1.0 - a
    return (red * a + base * keep, green * a + base * keep, blue * a + base * keep)


def contrast_on_alpha(
    text: tuple[int, int, int, int],
    background: tuple[int, int, int, int],
) -> float:
    """Contrast of the text RGB against the background.

    Text alpha is ignored. An opaque background (alpha 255) is used as-is. A lower
    alpha is composited over pure black and over pure white; the smaller ratio is
    the worse case.
    """
    text_rgb = (text[0], text[1], text[2])
    red, green, blue, alpha = background
    if alpha == 255:
        return contrast_ratio(text_rgb, (red, green, blue))
    over_black = _over(red, green, blue, alpha, 0)
    over_white = _over(red, green, blue, alpha, 255)
    return min(_ratio(text_rgb, over_black), _ratio(text_rgb, over_white))


def readability_warning(style: OverlayStyle) -> str | None:
    """German hint when text on this background is below 3:1 and has no effect.

    An outline or a shadow suppresses the hint. Otherwise ``None``.
    """
    ratio = contrast_on_alpha(parse_color(style.text), parse_color(style.background))
    if ratio < _MIN_RATIO and style.text_effect == TextEffect.NONE:
        return _WARNING
    return None


def with_outline(style: OverlayStyle) -> OverlayStyle:
    """The same style with text_effect outline. Other fields stay."""
    return style.model_copy(update={"text_effect": TextEffect.OUTLINE})
