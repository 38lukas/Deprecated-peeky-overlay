"""Form values of the settings dialog and their mapping to ``Settings`` (M4.6). No Qt.

The dialog shows a ``FormValues`` and turns the edited one back into ``Settings``. Fields
the dialog does not show (overlay on/off, click-through, refresh rate, ...) are taken from
the settings current at that moment, so a hotkey pressed while the dialog was open is not
undone by "OK".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from peeky.hotkeys.keys import HOTKEYS
from peeky.settings import Corner, Layout, MetricToggles, Settings

# German checkbox labels, in the order of ``MetricToggles``.
METRIC_LABELS: dict[str, str] = {
    "fps": "FPS",
    "graph": "Frametime-Graph",
    "low_1": "1%-Low",
    "low_01": "0,1%-Low",
    "stutter": "Stotterer",
    "bound": "CPU-/GPU-Limit",
    "pc_latency": "PC-Latenz",
    "gpu_name": "GPU-Name",
    "cpu": "CPU",
    "gpu": "GPU",
    "vram": "VRAM",
    "ram": "RAM",
}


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
    metrics: dict[str, bool] = field(default_factory=dict)
    layout: Layout = Layout.STANDARD
    corner: Corner = Corner.TOP_LEFT
    offset_px: int = 24
    opacity_percent: int = 85
    scale_percent: int = 100
    pinned_process: str = ""  # empty = pick the game automatically
    benchmark_seconds: int = 60
    reset_position: bool = False  # drop a dragged free position
    hints_enabled: bool = True
    hint_low: bool = True
    hint_temp: bool = True
    hint_throttle: bool = True
    hint_playtime: bool = False
    hint_vsync: bool = True
    hint_fullscreen: bool = True
    hint_presentmon: bool = True
    gpu_temp_limit_c: int = 83
    cpu_temp_limit_c: int = 90
    playtime_minutes: int = 120
    meme_mode: bool = False
    autostart: bool = False


def form_from_settings(settings: Settings) -> FormValues:
    return FormValues(
        metrics=settings.metrics.model_dump(),
        layout=settings.layout,
        corner=settings.corner,
        offset_px=settings.offset_px,
        opacity_percent=round(settings.opacity * 100),
        scale_percent=settings.scale_percent,
        pinned_process=settings.pinned_process or "",
        benchmark_seconds=settings.benchmark_seconds,
        hints_enabled=settings.hints_enabled,
        hint_low=settings.hint_low,
        hint_temp=settings.hint_temp,
        hint_throttle=settings.hint_throttle,
        hint_playtime=settings.hint_playtime,
        hint_vsync=settings.hint_vsync,
        hint_fullscreen=settings.hint_fullscreen,
        hint_presentmon=settings.hint_presentmon,
        gpu_temp_limit_c=settings.gpu_temp_limit_c,
        cpu_temp_limit_c=settings.cpu_temp_limit_c,
        playtime_minutes=settings.playtime_minutes,
        meme_mode=settings.meme_mode,
        autostart=settings.autostart,
    )


def settings_from_form(form: FormValues, current: Settings) -> Settings:
    """New settings: ``current`` with the form's values.

    Choosing another corner, or ``reset_position``, drops the free position so the corner
    takes effect. An empty or blank process name means "no pinned process" (``None``).
    Raises ``pydantic.ValidationError`` for values outside the model's ranges.
    """
    data = current.model_dump()
    data.update(
        metrics=MetricToggles(**{**current.metrics.model_dump(), **form.metrics}),
        layout=form.layout,
        corner=form.corner,
        offset_px=form.offset_px,
        opacity=form.opacity_percent / 100,
        scale_percent=form.scale_percent,
        pinned_process=form.pinned_process,
        benchmark_seconds=form.benchmark_seconds,
        hints_enabled=form.hints_enabled,
        hint_low=form.hint_low,
        hint_temp=form.hint_temp,
        hint_throttle=form.hint_throttle,
        hint_playtime=form.hint_playtime,
        hint_vsync=form.hint_vsync,
        hint_fullscreen=form.hint_fullscreen,
        hint_presentmon=form.hint_presentmon,
        gpu_temp_limit_c=form.gpu_temp_limit_c,
        cpu_temp_limit_c=form.cpu_temp_limit_c,
        playtime_minutes=form.playtime_minutes,
        meme_mode=form.meme_mode,
        autostart=form.autostart,
    )
    if form.reset_position or form.corner != current.corner:
        data["free_position"] = None
    return Settings.model_validate(data)


# Fields of "Allgemein" that are shown on the overlay at once, before OK (M8.7 style).
PREVIEW_FIELDS = ("metrics", "layout", "corner", "offset_px", "opacity", "scale_percent")


def _preview_values(form: FormValues, base: Settings) -> dict[str, object]:
    return {
        "metrics": MetricToggles(**{**base.metrics.model_dump(), **form.metrics}),
        "layout": form.layout,
        "corner": form.corner,
        "offset_px": form.offset_px,
        "opacity": form.opacity_percent / 100,
        "scale_percent": form.scale_percent,
    }


def _edited(name: str, form: FormValues, loaded: FormValues) -> bool:
    if name == "metrics":
        return {**loaded.metrics, **form.metrics} != loaded.metrics
    if name == "opacity":
        return form.opacity_percent != loaded.opacity_percent
    return getattr(form, name) != getattr(loaded, name)


def general_preview(
    shown: Settings,
    loaded: Settings,
    form: FormValues,
    before: dict[str, object],
) -> tuple[Settings, dict[str, object]]:
    """Provisional overlay settings for the "Allgemein" fields, and the values to restore.

    ``shown`` is what the overlay shows now (a game profile, a wheel scale, an earlier
    preview), ``loaded`` what the dialog loaded. Only a field that differs from
    ``loaded`` replaces the value in ``shown``; its value in ``shown`` is remembered in
    the returned ``before`` the first time. A field edited back to ``loaded`` gets its
    remembered value again, so a profile or a wheel scale stays. A new corner drops the
    dragged position on the copy, as "OK" would. ``before`` itself is not changed.
    """
    remembered = dict(before)
    loaded_form = form_from_settings(loaded)
    values = _preview_values(form, loaded)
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

    All five keys are active.
    """
    ordered = sorted(HOTKEYS, key=lambda hotkey: not hotkey.active)
    return [(hotkey.label, hotkey.description) for hotkey in ordered]
