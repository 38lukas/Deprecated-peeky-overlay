"""Psst hints (M7).

- ``triggers``: 1%-low, temperature and GPU throttling (M7.1); VSync, exclusive
  fullscreen and lost PresentMon arrive as flags on ``HintSample`` (M9.3, M9.4)
- ``gate``: one bubble for 4 s, 30 s cooldown per kind, playtime once per target (M7.1)
- ``texts``: fixed German sentences or a random meme line (M7.2)
- ``playtime``: clock that runs only while a target is set (M7.4)
- ``session``: one refresh tick tying the pieces together
"""

from peeky.notify.gate import COOLDOWN_S, VISIBLE_S, HintGate
from peeky.notify.playtime import PlaytimeClock
from peeky.notify.session import PRIORITY, HintSample, HintSession, HintView
from peeky.notify.texts import (
    FULLSCREEN_MEMES,
    FULLSCREEN_PLAIN,
    LOW_MEMES,
    LOW_PLAIN,
    PLAYTIME_MEMES,
    PRESENTMON_MEMES,
    PRESENTMON_PLAIN,
    TEMP_MEMES,
    THROTTLE_MEMES,
    THROTTLE_PLAIN,
    VSYNC_MEMES,
    VSYNC_PLAIN,
    hint_text,
)
from peeky.notify.triggers import ThrottleTracker, low_triggered, temperature_hit

__all__ = [
    "COOLDOWN_S",
    "FULLSCREEN_MEMES",
    "FULLSCREEN_PLAIN",
    "LOW_MEMES",
    "LOW_PLAIN",
    "PLAYTIME_MEMES",
    "PRESENTMON_MEMES",
    "PRESENTMON_PLAIN",
    "PRIORITY",
    "TEMP_MEMES",
    "THROTTLE_MEMES",
    "THROTTLE_PLAIN",
    "VISIBLE_S",
    "VSYNC_MEMES",
    "VSYNC_PLAIN",
    "HintGate",
    "HintSample",
    "HintSession",
    "HintView",
    "PlaytimeClock",
    "ThrottleTracker",
    "hint_text",
    "low_triggered",
    "temperature_hit",
]
