"""Rows of the display check (M9.5): status and German text per line. Pure, no Qt.

``DisplayFacts`` bundles the overlay's ``DisplayStatus`` with what the controller knows
about the window (window mode, borderless by Peeky, "Randlos automatisch").
``check_rows`` turns it into ``CheckRow`` lines with ``ok`` / ``warn`` / ``unknown``.
Missing values are "—", never 0.

``fix_advice`` lists what "Alles Fixbare fixen" cannot change from outside: VSync and
exclusive fullscreen are settings inside the game or the driver, Peeky only explains them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from peeky.metrics import DisplayStatus, VsyncReason

MISSING = "—"


class CheckLevel(StrEnum):
    OK = "ok"
    WARN = "warn"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class CheckRow:
    label: str
    text: str
    level: CheckLevel


@dataclass(frozen=True, slots=True)
class DisplayFacts:
    status: DisplayStatus
    windowed: bool | None = None  # window mode with frame or title bar; None = no window
    borderless_by_peeky: bool = False
    auto_borderless: bool = False


VSYNC_ADVICE = "VSync im Spiel oder im Grafiktreiber ausschalten."
FULLSCREEN_ADVICE = "Im Spiel „Randloses Fenster“ (Borderless) statt Vollbild wählen."

_REASONS = {
    VsyncReason.SYNC_INTERVAL: "Sync-Intervall > 0",
    VsyncReason.FPS_AT_REFRESH: "FPS dauerhaft gleich den Hz",
}


def hz_text(hz: float | None) -> str:
    """``144 Hz``, ``59,9 Hz``; ``—`` when unknown."""
    if hz is None or not math.isfinite(hz) or hz <= 0:
        return MISSING
    if abs(hz - round(hz)) < 0.05:
        return f"{round(hz)} Hz"
    return f"{hz:.1f} Hz".replace(".", ",")


def _fps_text(fps: float | None) -> str:
    if fps is None or not math.isfinite(fps):
        return MISSING
    return f"{fps:.0f}"


def _game_row(status: DisplayStatus) -> CheckRow:
    if status.target is None:
        return CheckRow("Spiel", MISSING, CheckLevel.UNKNOWN)
    return CheckRow("Spiel", status.target, CheckLevel.OK)


def _presentmon_row(status: DisplayStatus) -> CheckRow:
    if status.presentmon_lost:
        return CheckRow("PresentMon", "Läuft nicht mehr – keine FPS", CheckLevel.WARN)
    return CheckRow("PresentMon", "Läuft", CheckLevel.OK)


def _monitor_row(status: DisplayStatus) -> CheckRow:
    name = status.monitor or MISSING
    hz = hz_text(status.refresh_hz)
    level = CheckLevel.OK if hz != MISSING else CheckLevel.UNKNOWN
    return CheckRow("Monitor", f"{name} · {hz}", level)


def _mode_row(facts: DisplayFacts) -> CheckRow:
    status = facts.status
    mode = f" (Present-Modus: {status.present_mode})" if status.present_mode else ""
    if status.exclusive:
        return CheckRow(
            "Fenstermodus",
            f"Exklusives Vollbild vermutet{mode} – Overlay unsichtbar",
            CheckLevel.WARN,
        )
    if facts.borderless_by_peeky:
        auto = ", automatisch" if facts.auto_borderless else ""
        return CheckRow("Fenstermodus", f"Randlos (durch Peeky{auto}){mode}", CheckLevel.OK)
    if facts.windowed is True:
        return CheckRow(
            "Fenstermodus", f"Fenster mit Rahmen{mode} – „Randlos machen“ hilft", CheckLevel.WARN
        )
    if facts.windowed is False:
        return CheckRow("Fenstermodus", f"Randloses Fenster{mode}", CheckLevel.OK)
    return CheckRow("Fenstermodus", MISSING, CheckLevel.UNKNOWN)


def _vsync_row(status: DisplayStatus) -> CheckRow:
    vsync = status.vsync
    if vsync is None:
        return CheckRow("VSync", MISSING, CheckLevel.UNKNOWN)
    if vsync.on:
        limit = hz_text(status.refresh_hz)
        cap = f"FPS auf {limit} begrenzt" if limit != MISSING else "FPS auf die Hz begrenzt"
        return CheckRow("VSync", f"An – {cap} ({_REASONS[vsync.reason]})", CheckLevel.WARN)
    if vsync.reason is VsyncReason.NO_DATA:
        return CheckRow("VSync", "Unbekannt – zu wenige Bilder", CheckLevel.UNKNOWN)
    return CheckRow("VSync", "Aus", CheckLevel.OK)


def _fps_row(status: DisplayStatus) -> CheckRow:
    text = _fps_text(status.fps)
    return CheckRow("FPS", text, CheckLevel.OK if text != MISSING else CheckLevel.UNKNOWN)


def check_rows(facts: DisplayFacts) -> list[CheckRow]:
    """Spiel, PresentMon, Monitor + Hz, Fenstermodus, VSync, FPS, in this order."""
    status = facts.status
    return [
        _game_row(status),
        _presentmon_row(status),
        _monitor_row(status),
        _mode_row(facts),
        _vsync_row(status),
        _fps_row(status),
    ]


def fix_advice(facts: DisplayFacts) -> list[str]:
    """What only the user can change, as German sentences (empty when nothing)."""
    advice: list[str] = []
    if facts.status.exclusive:
        advice.append(FULLSCREEN_ADVICE)
    vsync = facts.status.vsync
    if vsync is not None and vsync.on:
        advice.append(VSYNC_ADVICE)
    return advice


def can_fix_borderless(facts: DisplayFacts) -> bool:
    """``True`` when "Randlos machen" would do something: a framed window, not exclusive."""
    return facts.windowed is True and not facts.borderless_by_peeky and not facts.status.exclusive
