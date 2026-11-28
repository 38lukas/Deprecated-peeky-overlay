"""German hint sentences, or a random line from the meme list (M7.2). No Qt.

``rng`` is injected so a test can pin the choice. Meme mode off always returns the
one fixed sentence for that kind.
"""

from __future__ import annotations

import random

from peeky.metrics import EXCLUSIVE_FULLSCREEN_HINT, VSYNC_HINT

LOW_PLAIN = "Die 1%-Low liegt unter der Hälfte der FPS."
THROTTLE_PLAIN = "Der GPU-Takt fällt bei hoher Last und Temperatur."
VSYNC_PLAIN = VSYNC_HINT
FULLSCREEN_PLAIN = EXCLUSIVE_FULLSCREEN_HINT
PRESENTMON_PLAIN = "PresentMon läuft nicht mehr – keine FPS"

LOW_MEMES = (
    "fps fell off 💀",
    "1% lows are mid",
    "peeky saw that frame drop 👀",
)
TEMP_MEMES = (
    "GPU is cooking fr",
    "this gpu is a space heater",
)
THROTTLE_MEMES = ("gpu clocks fell off 💀",)
PLAYTIME_MEMES = (
    "touch grass?",
    "the outside still exists",
)
VSYNC_MEMES = (
    "vsync said no 🧢",
    "fps locked to your monitor lol",
)
FULLSCREEN_MEMES = (
    "peeky can't see in exclusive fullscreen 👻",
    "go borderless bestie",
)
PRESENTMON_MEMES = (
    "presentmon dipped 💀",
    "no presentmon, no fps",
)

_MEMES: dict[str, tuple[str, ...]] = {
    "low": LOW_MEMES,
    "temp": TEMP_MEMES,
    "throttle": THROTTLE_MEMES,
    "playtime": PLAYTIME_MEMES,
    "vsync": VSYNC_MEMES,
    "fullscreen": FULLSCREEN_MEMES,
    "presentmon": PRESENTMON_MEMES,
}

_PLAIN: dict[str, str] = {
    "low": LOW_PLAIN,
    "throttle": THROTTLE_PLAIN,
    "vsync": VSYNC_PLAIN,
    "fullscreen": FULLSCREEN_PLAIN,
    "presentmon": PRESENTMON_PLAIN,
}


def hint_text(
    kind: str,
    *,
    meme: bool,
    rng: random.Random,
    temp_c: float | None = None,
    temp_is_gpu: bool = True,
    playtime_minutes: int = 120,
) -> str:
    """One sentence for ``kind``. Meme mode picks from that kind's list."""
    if meme:
        return rng.choice(_MEMES[kind])
    if kind in _PLAIN:
        return _PLAIN[kind]
    if kind == "temp":
        return _temp_plain(temp_c, temp_is_gpu)
    if kind == "playtime":
        return _playtime_plain(playtime_minutes)
    raise ValueError(f"unknown hint kind {kind!r}")


def _temp_plain(temp_c: float | None, is_gpu: bool) -> str:
    who = "GPU" if is_gpu else "CPU"
    return f"Die {who} ist bei {_whole(temp_c)} °C."


def _playtime_plain(minutes: int) -> str:
    if minutes > 0 and minutes % 60 == 0:
        hours = minutes // 60
        if hours == 1:
            return "Du spielst seit 1 Stunde."
        return f"Du spielst seit {hours} Stunden."
    return f"Du spielst seit {minutes} Minuten."


def _whole(value: float | None) -> str:
    """German integer. ``None`` stays out of the sentence as "—" rather than 0."""
    if value is None:
        return "—"
    text = f"{value:.0f}"
    if float(text) == 0:
        return "0"
    return text
