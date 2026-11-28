"""Appearance-tab values and their mapping to ``Settings`` (M8.7). No Qt.

The dialog shows an ``AppearanceForm`` and writes it back on OK. Cancel keeps the
saved settings. Layout, position, opacity, scale and the process name stay.
"Zurücksetzen" copies one group of fields from a theme, or the whole theme.
"""

from __future__ import annotations

from dataclasses import dataclass

from peeky.settings import (
    ColorTarget,
    OverlayStyle,
    Settings,
    TextEffect,
    WidthMode,
    theme_display_name,
)

# Point sizes move in half points. The dialog's spin boxes and sliders use this step.
POINT_STEP = 0.5
POINT_FIELDS = ("process_pt", "fps_pt", "value_pt", "label_pt")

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


def edited_style(style: OverlayStyle, values: dict[str, object]) -> OverlayStyle:
    """``style`` with widget ``values`` applied and validated (``str`` -> enum, bounds)."""
    return OverlayStyle.model_validate({**style.model_dump(), **values})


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


def _fmt(value: float) -> str:
    """German number for a hint: no trailing ",0", decimal comma otherwise."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}".replace(".", ",")


def threshold_conflicts(
    style: OverlayStyle,
    gpu_bad_c: float,
    cpu_bad_c: float,
    *,
    refresh_hz: float = 60,
) -> tuple[str, ...]:
    """German hints for colour limits where yellow can never appear. Nothing is corrected.

    Mirrors ``overlay/thresholds.py``: the worse level includes its boundary. FPS and
    1%-low are higher-is-better, so yellow vanishes when red reaches the yellow limit.
    Stutters and temperatures are higher-is-worse, so yellow vanishes when its limit is
    at or above red. A pair is checked only when both of its limits are switched on.
    ``gpu_bad_c``/``cpu_bad_c`` are the red limits from "Hinweise". Relative FPS uses
    95 % of ``refresh_hz`` as the yellow limit.
    """
    hints: list[str] = []
    if style.fps_bad_enabled and style.fps_warn_enabled:
        warn = 0.95 * refresh_hz if style.fps_relative_to_hz else float(style.fps_warn)
        if style.fps_bad >= warn:
            hints.append(
                f"FPS: Gelb erscheint nie, weil Rot ({_fmt(style.fps_bad)}) nicht unter "
                f"Gelb ({_fmt(round(warn, 1))}) liegt."
            )
    low_on = style.low_bad_enabled and style.low_warn_enabled
    if low_on and style.low_bad_ratio >= style.low_warn_ratio:
        hints.append(
            f"1%-Low: Gelb erscheint nie, weil Rot ({_fmt(style.low_bad_ratio)}) nicht "
            f"unter Gelb ({_fmt(style.low_warn_ratio)}) liegt."
        )
    stutter_on = style.stutter_warn_enabled and style.stutter_bad_enabled
    if stutter_on and style.stutter_warn >= style.stutter_bad:
        hints.append(
            f"Stotterer: Gelb erscheint nie, weil Gelb ab {style.stutter_warn} nicht "
            f"unter Rot ab {style.stutter_bad} liegt."
        )
    if style.temp_warn_enabled and style.temp_bad_enabled:
        for name, warn_c, bad_c in (
            ("GPU", style.gpu_temp_warn_c, gpu_bad_c),
            ("CPU", style.cpu_temp_warn_c, cpu_bad_c),
        ):
            if warn_c >= bad_c:
                hints.append(
                    f"{name}-Temperatur: Gelb erscheint nie, weil Gelb ab {_fmt(warn_c)} °C "
                    f"nicht unter der roten Grenze {_fmt(bad_c)} °C (Hinweise) liegt."
                )
    return tuple(hints)


def inactive_fields(style: OverlayStyle) -> frozenset[str]:
    """Style fields whose widgets have no effect with ``style`` and are greyed out.

    ``width_px`` only counts for a fixed width, ``outline_px``/``shadow_px`` only for
    their effect, the effect colour only with an effect, the border colour only with
    a border wider than 0 px.
    """
    names: set[str] = set()
    if style.width_mode is not WidthMode.FIXED:
        names.add("width_px")
    if style.text_effect is not TextEffect.OUTLINE:
        names.add("outline_px")
    if style.text_effect is not TextEffect.SHADOW:
        names.add("shadow_px")
    if style.text_effect is TextEffect.NONE:
        names.add("effect")
    if style.border_px == 0:
        names.add("border")
    return frozenset(names)


def accent_note(style: OverlayStyle) -> str | None:
    """Why the "FPS-Zahl" colour is not visible now, or ``None`` when it is.

    The tile paints the FPS number in ``accent`` only while it has no level, which is
    the case when both FPS limits are off. Otherwise "Nur der Wert" and "Wert und
    Beschriftung" use the level colour and "Zeilenhintergrund" the text colour.
    """
    if not (style.fps_bad_enabled or style.fps_warn_enabled):
        return None
    if style.color_target is ColorTarget.ROW_BACKGROUND:
        now = "Jetzt hat die Zahl die Textfarbe, die Stufe färbt den Zeilenhintergrund."
    else:
        now = "Jetzt färbt die Stufe (Gut/Warnung/Kritisch) die Zahl."
    return f"Die Farbe „FPS-Zahl“ wirkt nur, wenn beide FPS-Farbschwellen aus sind. {now}"
