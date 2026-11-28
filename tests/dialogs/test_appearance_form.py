"""Appearance form mapping, bounds and theme reset (M8.7). No Qt widgets."""

import pytest

from peeky.dialogs import (
    APPEARANCE_GROUPS,
    AppearanceForm,
    appearance_from_settings,
    apply_appearance,
    reset_all,
    reset_group,
    settings_with_appearance,
    style_bounds,
    with_style_edit,
    with_theme,
)
from peeky.settings import (
    Corner,
    FreePosition,
    Layout,
    OverlayStyle,
    Settings,
    builtin_theme,
)


def test_round_trip_keeps_style_and_other_settings() -> None:
    style = OverlayStyle(background="#11223344", corner_radius_px=4)
    settings = Settings(
        style=style,
        theme_name="Eigenes",
        favorite_themes=("Eigenes", "Peeky"),
        layout=Layout.COMPACT,
        opacity=0.4,
        scale_percent=150,
        pinned_process="spiel.exe",
        corner=Corner.BOTTOM_RIGHT,
        offset_px=48,
        free_position=FreePosition(x=0.2, y=0.3),
    )
    restored = settings_with_appearance(settings, appearance_from_settings(settings))
    assert restored == settings
    assert restored.style.background == "#11223344"
    assert restored.style.corner_radius_px == 4
    assert restored.layout is Layout.COMPACT
    assert restored.opacity == 0.4
    assert restored.pinned_process == "spiel.exe"


def test_style_bounds_come_from_the_model() -> None:
    assert style_bounds("corner_radius_px") == (0, 24)
    assert style_bounds("padding_x_px") == (4, 32)
    assert style_bounds("graph_height_px") == (24, 120)
    with pytest.raises(ValueError):
        style_bounds("show_units")


def test_cancel_returns_saved_and_ok_writes_the_style() -> None:
    saved = Settings(layout=Layout.BAR, opacity=0.5, pinned_process="spiel.exe")
    edited = AppearanceForm(
        theme_name="Minimal",
        style=builtin_theme("Minimal"),
        favorite_themes=("Minimal",),
    )
    assert apply_appearance(saved, edited, accept=False) is saved
    accepted = apply_appearance(saved, edited, accept=True)
    assert accepted.style == edited.style
    assert accepted.layout is Layout.BAR
    assert accepted.opacity == 0.5
    assert accepted.pinned_process == "spiel.exe"


def test_reset_group_restores_the_font_and_keeps_the_background() -> None:
    theme = builtin_theme("Terminal")
    custom = theme.model_copy(update={"font_family": "Comic Sans MS", "background": "#11223344"})
    reset = reset_group(custom, "font", theme)
    assert reset.font_family == theme.font_family
    assert reset.background == "#11223344"
    assert reset_all(theme) == theme
    with pytest.raises(KeyError):
        reset_group(custom, "missing", theme)


def test_editing_minimal_marks_the_theme_changed() -> None:
    theme = builtin_theme("Minimal")
    form = AppearanceForm(
        theme_name="Minimal",
        style=theme,
        favorite_themes=("Peeky", "Minimal"),
    )
    edited = theme.model_copy(update={"corner_radius_px": 4})
    updated = with_style_edit(form, edited, theme)
    assert updated.theme_name == "Minimal (geändert)"
    assert updated.style == edited
    assert updated.favorite_themes == form.favorite_themes
    switched = with_theme(form, "Hell", builtin_theme("Hell"))
    assert switched.theme_name == "Hell"
    assert switched.favorite_themes == form.favorite_themes


def test_every_style_field_is_in_exactly_one_group() -> None:
    grouped = [name for names in APPEARANCE_GROUPS.values() for name in names]
    assert len(grouped) == len(set(grouped))
    assert set(grouped) == set(OverlayStyle.model_fields)
