"""Form values of the settings dialog and their mapping to ``Settings`` (M4.6). No Qt.

The dialog shows a ``FormValues`` and turns the edited one back into ``Settings``. Fields
the dialog does not show (overlay on/off, click-through, free position, ...) are taken from
the settings current at that moment, so a hotkey pressed while the dialog was open is not
undone by "OK".
"""

from __future__ import annotations

from dataclasses import dataclass

from peeky.hotkeys.keys import HOTKEYS
from peeky.settings import Corner, Layout, Settings


def field_bounds(name: str) -> tuple[float, float]:
    """``(min, max)`` of a numeric ``Settings`` field, read from its ``Field(ge=, le=)``.

    pydantic stores the bounds as metadata objects with a ``ge``/``le`` attribute; reading
    the attribute avoids importing ``annotated_types``, which is not a direct dependency.
    """
    low = high = None
    for item in Settings.model_fields[name].metadata:
        if getattr(item, "ge", None) is not None:
            low = item.ge
        if getattr(item, "le", None) is not None:
            high = item.le
    if low is None or high is None:
        raise ValueError(f"settings field {name!r} has no ge/le bounds")
    return low, high


def percent_bounds(name: str) -> tuple[int, int]:
    """Bounds of a 0..1 fraction field in whole percent (e.g. opacity 0.2..1.0 → 20..100)."""
    low, high = field_bounds(name)
    return round(low * 100), round(high * 100)


def int_bounds(name: str) -> tuple[int, int]:
    low, high = field_bounds(name)
    return int(low), int(high)


@dataclass(frozen=True, slots=True)
class FormValues:
    layout: Layout = Layout.STANDARD
    corner: Corner = Corner.TOP_LEFT
    opacity_percent: int = 85
    scale_percent: int = 100
    reset_position: bool = False  # drop a dragged free position


def form_from_settings(settings: Settings) -> FormValues:
    return FormValues(
        layout=settings.layout,
        corner=settings.corner,
        opacity_percent=round(settings.opacity * 100),
        scale_percent=settings.scale_percent,
    )


def settings_from_form(form: FormValues, current: Settings) -> Settings:
    """New settings: ``current`` with the form's values.

    Choosing another corner, or ``reset_position``, drops the free position so the corner
    takes effect.
    Raises ``pydantic.ValidationError`` for values outside the model's ranges.
    """
    data = current.model_dump()
    data.update(
        layout=form.layout,
        corner=form.corner,
        opacity=form.opacity_percent / 100,
        scale_percent=form.scale_percent,
    )
    if form.reset_position or form.corner != current.corner:
        data["free_position"] = None
    return Settings.model_validate(data)


# Fields of "Overlay" that are shown on the overlay at once, before OK .
PREVIEW_FIELDS = ("layout", "corner", "opacity", "scale_percent")


def _preview_values(form: FormValues) -> dict[str, object]:
    return {
        "layout": form.layout,
        "corner": form.corner,
        "opacity": form.opacity_percent / 100,
        "scale_percent": form.scale_percent,
    }


def _edited(name: str, form: FormValues, loaded: FormValues) -> bool:
    if name == "opacity":
        return form.opacity_percent != loaded.opacity_percent
    return getattr(form, name) != getattr(loaded, name)


def general_preview(
    shown: Settings,
    loaded: Settings,
    form: FormValues,
    before: dict[str, object],
) -> tuple[Settings, dict[str, object]]:
    """Provisional overlay settings for the "Overlay" fields, and the values to restore.

    ``shown`` is what the overlay shows now (a wheel scale, an earlier
    preview), ``loaded`` what the dialog loaded. Only a field that differs from
    ``loaded`` replaces the value in ``shown``; its value in ``shown`` is remembered in
    the returned ``before`` the first time. A field edited back to ``loaded`` gets its
    remembered value again, so a wheel scale stays. A new corner drops the
    dragged position on the copy, as "OK" would. ``before`` itself is not changed.
    """
    remembered = dict(before)
    loaded_form = form_from_settings(loaded)
    values = _preview_values(form)
    update: dict[str, object] = {}
    for name in PREVIEW_FIELDS:
        if _edited(name, form, loaded_form):
            remembered.setdefault(name, getattr(shown, name))
            update[name] = values[name]
        elif name in remembered:
            update[name] = remembered[name]
    if form.corner != loaded.corner:
        remembered.setdefault("free_position", shown.free_position)
        update["free_position"] = None
    elif "free_position" in remembered:
        update["free_position"] = remembered["free_position"]
    return shown.model_copy(update=update), remembered


def restore_general(shown: Settings, before: dict[str, object]) -> Settings:
    """``shown`` with the values ``general_preview`` remembered. Cancel uses this."""
    return shown.model_copy(update=before)


def hotkey_hints() -> list[tuple[str, str]]:
    """``(key combination, German description)`` for every hotkey, active ones first.

    All four keys are active.
    """
    ordered = sorted(HOTKEYS, key=lambda hotkey: not hotkey.active)
    return [(hotkey.label, hotkey.description) for hotkey in ordered]
