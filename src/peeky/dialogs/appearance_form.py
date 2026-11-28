"""Appearance-tab values and their mapping to ``Settings`` (M8.7). No Qt.

The dialog shows an ``AppearanceForm`` and writes it back on OK. Cancel keeps the
saved settings. Layout, position, opacity, scale and the process name stay.
"Zurücksetzen" copies one group of fields from a theme, or the whole theme.
"""

from __future__ import annotations

from dataclasses import dataclass

from peeky.settings import OverlayStyle, Settings, theme_display_name

# Every OverlayStyle field is in exactly one group. "Zurücksetzen" restores that group.
APPEARANCE_GROUPS: dict[str, tuple[str, ...]] = {
    "background": (
        "background",
        "background_shape",
        "corner_radius_px",
        "border",
        "border_px",
        "padding_x_px",
        "padding_y_px",
        "row_gap_px",
        "section_gap_px",
    ),
    "font": (
        "font_family",
        "font_weight",
        "process_pt",
        "fps_pt",
        "value_pt",
        "label_pt",
        "text_effect",
        "outline_px",
        "shadow_px",
        "effect",
        "label_style",
        "show_units",
        "value_align",
        "tabular_figures",
    ),
    "colors": ("text", "label", "accent", "good", "warn", "bad"),
    "thresholds": (
        "fps_bad",
        "fps_warn",
        "fps_bad_enabled",
        "fps_warn_enabled",
        "fps_relative_to_hz",
        "low_bad_ratio",
        "low_warn_ratio",
        "low_bad_enabled",
        "low_warn_enabled",
        "gpu_temp_warn_c",
        "cpu_temp_warn_c",
        "temp_warn_enabled",
        "temp_bad_enabled",
        "stutter_warn",
        "stutter_bad",
        "stutter_warn_enabled",
        "stutter_bad_enabled",
        "color_target",
    ),
    "order": ("metric_order", "width_mode", "width_px", "fps_placement"),
    "graph": (
        "graph_height_px",
        "graph_style",
        "show_graph_reference",
        "show_stutter_marks",
        "graph_reference",
        "graph_fill",
    ),
}


def style_bounds(name: str) -> tuple[float, float]:
    """``(min, max)`` of a numeric ``OverlayStyle`` field, read from its ``Field(ge=, le=)``.

    pydantic stores the bounds as metadata objects with a ``ge``/``le`` attribute; reading
    the attribute avoids importing ``annotated_types``, which is not a direct dependency.
    """
    low = high = None
    for item in OverlayStyle.model_fields[name].metadata:
        if getattr(item, "ge", None) is not None:
            low = item.ge
        if getattr(item, "le", None) is not None:
            high = item.le
    if low is None or high is None:
        raise ValueError(f"style field {name!r} has no ge/le bounds")
    return low, high


@dataclass(frozen=True, slots=True)
class AppearanceForm:
    theme_name: str
    style: OverlayStyle
    favorite_themes: tuple[str, ...]


def appearance_from_settings(settings: Settings) -> AppearanceForm:
    """The appearance fields of ``settings``. Other settings are not on the form."""
    return AppearanceForm(
        theme_name=settings.theme_name,
        style=settings.style,
        favorite_themes=settings.favorite_themes,
    )


def settings_with_appearance(current: Settings, form: AppearanceForm) -> Settings:
    """``current`` with only ``style``, ``theme_name`` and ``favorite_themes`` replaced."""
    return current.model_copy(
        update={
            "style": form.style,
            "theme_name": form.theme_name,
            "favorite_themes": form.favorite_themes,
        }
    )


def apply_appearance(saved: Settings, form: AppearanceForm, *, accept: bool) -> Settings:
    """OK (``accept=True``) writes the form onto ``saved``. Cancel returns ``saved`` unchanged."""
    if accept:
        return settings_with_appearance(saved, form)
    return saved


def reset_group(style: OverlayStyle, group: str, theme: OverlayStyle) -> OverlayStyle:
    """Copy one group's fields from ``theme``. An unknown group raises ``KeyError``."""
    names = APPEARANCE_GROUPS[group]
    return style.model_copy(update={name: getattr(theme, name) for name in names})


def reset_all(theme: OverlayStyle) -> OverlayStyle:
    """The theme itself."""
    return theme


def with_theme(form: AppearanceForm, name: str, style: OverlayStyle) -> AppearanceForm:
    """Replace style and set theme_name to ``name`` (no "(geändert)"). Favorites stay."""
    return AppearanceForm(theme_name=name, style=style, favorite_themes=form.favorite_themes)


def with_style_edit(
    form: AppearanceForm,
    style: OverlayStyle,
    reference: OverlayStyle | None,
) -> AppearanceForm:
    """Replace style. ``theme_name`` becomes the display name against ``reference``."""
    return AppearanceForm(
        theme_name=theme_display_name(form.theme_name, style, reference),
        style=style,
        favorite_themes=form.favorite_themes,
    )
