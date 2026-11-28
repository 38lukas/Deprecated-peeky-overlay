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


def test_edited_style_turns_combo_strings_into_enums() -> None:
    from peeky.dialogs.appearance_form import edited_style
    from peeky.settings.style import BackgroundShape, WidthMode

    style = edited_style(OverlayStyle(), {"width_mode": "fixed", "background_shape": "tile"})
    assert style.width_mode is WidthMode.FIXED
    assert style.background_shape is BackgroundShape.TILE


def test_settings_revalidate_a_style_built_without_validation() -> None:
    from peeky.settings.style import WidthMode

    raw = OverlayStyle().model_copy(update={"width_mode": "fixed"})
    settings = Settings.model_validate({**Settings().model_dump(), "style": raw})
    assert settings.style.width_mode is WidthMode.FIXED


def test_point_size_half_steps_survive_the_model() -> None:
    from peeky.dialogs.appearance_form import POINT_FIELDS, edited_style

    style = edited_style(OverlayStyle(), dict.fromkeys(POINT_FIELDS, 10.5))
    assert all(getattr(style, name) == 10.5 for name in POINT_FIELDS)


def test_default_thresholds_have_no_conflict() -> None:
    from peeky.dialogs.appearance_form import threshold_conflicts

    assert threshold_conflicts(OverlayStyle(), 83, 90) == ()


def test_threshold_conflicts_name_each_pair_in_german() -> None:
    from peeky.dialogs.appearance_form import threshold_conflicts

    style = OverlayStyle(
        fps_bad=60,
        fps_warn=60,
        low_bad_ratio=0.8,
        low_warn_ratio=0.75,
        stutter_warn=10,
        stutter_bad=10,
        gpu_temp_warn_c=85,
        cpu_temp_warn_c=95,
    )
    hints = threshold_conflicts(style, 83, 90)
    assert len(hints) == 5
    assert hints[0].startswith("FPS: Gelb erscheint nie, weil Rot (60)")
    assert hints[1].startswith("1%-Low: Gelb erscheint nie")
    assert "0,8" in hints[1]
    assert hints[2].startswith("Stotterer: Gelb erscheint nie")
    assert hints[3].startswith("GPU-Temperatur: Gelb erscheint nie")
    assert "83 °C" in hints[3]
    assert hints[4].startswith("CPU-Temperatur: Gelb erscheint nie")
    # A warn limit below red is fine again; the red limit comes from "Hinweise".
    assert threshold_conflicts(style.model_copy(update={"gpu_temp_warn_c": 80}), 83, 96)[3:] == ()


def test_threshold_conflicts_skip_disabled_pairs_and_use_relative_fps() -> None:
    from peeky.dialogs.appearance_form import threshold_conflicts

    off = OverlayStyle(fps_bad=90, fps_warn=60, fps_warn_enabled=False, temp_bad_enabled=False)
    assert threshold_conflicts(off, 50, 50) == ()
    relative = OverlayStyle(fps_bad=58, fps_warn=200, fps_relative_to_hz=True)
    hints = threshold_conflicts(relative, 83, 90)
    assert len(hints) == 1
    assert "Gelb (57)" in hints[0]
    assert threshold_conflicts(relative, 83, 90, refresh_hz=144) == ()


def test_inactive_fields_follow_mode_effect_and_border() -> None:
    from peeky.dialogs.appearance_form import inactive_fields
    from peeky.settings import TextEffect, WidthMode

    plain = OverlayStyle(width_mode=WidthMode.AUTO, text_effect=TextEffect.NONE, border_px=0)
    assert inactive_fields(plain) == {"width_px", "outline_px", "shadow_px", "effect", "border"}
    outline = OverlayStyle(width_mode=WidthMode.FIXED, text_effect=TextEffect.OUTLINE, border_px=2)
    assert inactive_fields(outline) == {"shadow_px"}
    shadow = outline.model_copy(update={"text_effect": TextEffect.SHADOW})
    assert inactive_fields(shadow) == {"outline_px"}


def test_accent_note_only_while_fps_levels_paint_the_number() -> None:
    from peeky.dialogs.appearance_form import accent_note
    from peeky.settings import ColorTarget

    assert accent_note(OverlayStyle(fps_bad_enabled=False, fps_warn_enabled=False)) is None
    note = accent_note(OverlayStyle())
    assert note is not None
    assert "beide FPS-Farbschwellen aus" in note
    assert "Stufe" in note
    row = accent_note(OverlayStyle(color_target=ColorTarget.ROW_BACKGROUND))
    assert row is not None
    assert "Textfarbe" in row
