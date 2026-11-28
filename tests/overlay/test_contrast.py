"""WCAG contrast for overlay colours (M8.7). No Qt."""

import pytest

from peeky.overlay import contrast_on_alpha, contrast_ratio, readability_warning, with_outline
from peeky.settings import OverlayStyle, TextEffect, parse_color

_WARNING = "Text könnte auf hellen Szenen schwer lesbar sein"


def test_white_on_black_is_21_and_identical_colours_are_1() -> None:
    assert contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21)
    assert contrast_ratio((40, 80, 120), (40, 80, 120)) == 1


def test_half_transparent_background_uses_the_worse_composite() -> None:
    text = (0, 0, 0)
    on_black = contrast_ratio(text, (128, 128, 128))
    on_white = contrast_ratio(text, (255, 255, 255))
    worse = contrast_on_alpha((0, 0, 0, 255), (255, 255, 255, 128))
    assert worse == pytest.approx(min(on_black, on_white))
    assert worse < max(on_black, on_white)


def test_peeky_default_has_no_readability_warning() -> None:
    style = OverlayStyle()
    assert style.text_effect is TextEffect.NONE
    ratio = contrast_on_alpha(parse_color(style.text), parse_color(style.background))
    assert ratio >= 3
    assert readability_warning(style) is None


def test_transparent_white_text_warns_until_outline() -> None:
    style = OverlayStyle(text="#FFFFFFFF", background="#00000000", text_effect=TextEffect.NONE)
    assert readability_warning(style) == _WARNING
    outlined = with_outline(style)
    assert outlined == style.model_copy(update={"text_effect": TextEffect.OUTLINE})
    assert readability_warning(outlined) is None
    shadowed = style.model_copy(update={"text_effect": TextEffect.SHADOW})
    assert readability_warning(shadowed) is None
