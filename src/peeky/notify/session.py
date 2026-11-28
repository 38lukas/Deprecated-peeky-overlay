"""One tick of the hint bubble: triggers, gate, playtime clock and the sentence.

No Qt. The overlay calls ``update`` from its 20 Hz refresh and nowhere else.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from peeky.notify.gate import HintGate
from peeky.notify.playtime import PlaytimeClock
from peeky.notify.texts import hint_text
from peeky.notify.triggers import ThrottleTracker, low_triggered, temperature_hit
from peeky.settings import Settings

# First match wins when several conditions are true and nothing is showing.
# Acute problems first (frame drops, heat, throttling), then states that last and
# would fire again anyway after 30 s: PresentMon lost (no FPS at all), exclusive
# fullscreen (overlay invisible), VSync (only a cap). Playtime is last: it shows once
# per stint and simply waits for a free slot.
# The fullscreen bubble is shown like any other: when the guess is right the overlay
# is invisible and the bubble costs nothing; when the heuristic is wrong (or the game
# switches to a window) the user can read it. The log line comes from the overlay.
PRIORITY = ("low", "temp", "throttle", "presentmon", "fullscreen", "vsync", "playtime")


@dataclass(frozen=True, slots=True)
class HintSample:
    """What one refresh knows. Missing sensors are ``None`` and do not fire."""

    target: str | None = None
    live_fps: float | None = None
    one_percent_low: float | None = None
    minute_fps: float | None = None
    gpu_temp_c: float | None = None
    cpu_temp_c: float | None = None
    gpu_load_percent: float | None = None
    gpu_clock_mhz: float | None = None
    # M9.3 / M9.4 / M7.1: decided by the overlay at most once per second.
    vsync: bool = False
    exclusive_fullscreen: bool = False
    presentmon_lost: bool = False


@dataclass(frozen=True, slots=True)
class HintView:
    """Bubble text after this tick, and whether it differs from the previous tick."""

    text: str | None
    changed: bool


class HintSession:
    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()
        self._gate = HintGate()
        self._throttle = ThrottleTracker()
        self._playtime = PlaytimeClock()
        self._text: str | None = None

    def update(self, now: float, sample: HintSample, settings: Settings) -> HintView:
        self._throttle.set_target(sample.target)
        self._playtime.set_target(sample.target, now)
        enabled = _enabled(settings)
        ready = self._ready(now, sample, settings, enabled)
        before = self._gate.opened_at
        kind = self._gate.consider(now, ready, target=sample.target, enabled=enabled)
        if kind == "playtime" and self._gate.opened_at != before:
            self._playtime.mark_shown()
        if kind is None:
            text = None
        elif self._gate.opened_at != before:
            text = self._render(kind, sample, settings)
        else:
            text = self._text
        changed = text != self._text
        self._text = text
        return HintView(text, changed)

    def _ready(
        self, now: float, sample: HintSample, settings: Settings, enabled: frozenset[str]
    ) -> list[str]:
        # The clock tracks the maximum even while the switch is off, so enabling it
        # later still compares against the highest clock of this target.
        throttling = self._throttle.triggered(
            sample.gpu_load_percent,
            sample.gpu_temp_c,
            sample.gpu_clock_mhz,
            settings.gpu_temp_limit_c,
        )
        hot = (
            temperature_hit(
                sample.gpu_temp_c,
                sample.cpu_temp_c,
                settings.gpu_temp_limit_c,
                settings.cpu_temp_limit_c,
            )
            is not None
        )
        wanted = {
            "low": low_triggered(sample.one_percent_low, sample.minute_fps, sample.live_fps),
            "temp": hot,
            "throttle": throttling,
            "playtime": self._playtime.due(now, settings.playtime_minutes, "playtime" in enabled),
            "vsync": sample.vsync,
            "fullscreen": sample.exclusive_fullscreen,
            "presentmon": sample.presentmon_lost,
        }
        return [kind for kind in PRIORITY if kind in enabled and wanted[kind]]

    def _render(self, kind: str, sample: HintSample, settings: Settings) -> str:
        temp_c: float | None = None
        temp_is_gpu = True
        if kind == "temp":
            hit = temperature_hit(
                sample.gpu_temp_c,
                sample.cpu_temp_c,
                settings.gpu_temp_limit_c,
                settings.cpu_temp_limit_c,
            )
            if hit is None:
                return ""
            temp_is_gpu = hit[0] == "gpu"
            temp_c = hit[1]
        return hint_text(
            kind,
            meme=settings.meme_mode,
            rng=self._rng,
            temp_c=temp_c,
            temp_is_gpu=temp_is_gpu,
            playtime_minutes=settings.playtime_minutes,
        )


def _enabled(settings: Settings) -> frozenset[str]:
    if not settings.hints_enabled:
        return frozenset()
    flags = {
        "low": settings.hint_low,
        "temp": settings.hint_temp,
        "throttle": settings.hint_throttle,
        "playtime": settings.hint_playtime,
        "vsync": settings.hint_vsync,
        "fullscreen": settings.hint_fullscreen,
        "presentmon": settings.hint_presentmon,
    }
    return frozenset(kind for kind, on in flags.items() if on)
