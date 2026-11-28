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
        gpu_temp_limit_c=form.gpu_temp_limit_c,
        cpu_temp_limit_c=form.cpu_temp_limit_c,
        playtime_minutes=form.playtime_minutes,
        meme_mode=form.meme_mode,
        autostart=form.autostart,
    )
    if form.reset_position or form.corner != current.corner:
        data["free_position"] = None
    return Settings.model_validate(data)


def hotkey_hints() -> list[tuple[str, str]]:
    """``(key combination, German description)`` for every hotkey, active ones first.

    All five keys are active.
    """
    ordered = sorted(HOTKEYS, key=lambda hotkey: not hotkey.active)
    return [(hotkey.label, hotkey.description) for hotkey in ordered]
