"""Psst hints (M7).

- ``triggers``: 1%-low, temperature and GPU throttling (M7.1)
- ``gate``: one bubble for 4 s, 30 s cooldown per kind, playtime once per target (M7.1)
- ``texts``: fixed German sentences or a random meme line (M7.2)
- ``playtime``: clock that runs only while a target is set (M7.4)
- ``session``: one refresh tick tying the pieces together
"""

from peeky.notify.gate import COOLDOWN_S, VISIBLE_S, HintGate
from peeky.notify.playtime import PlaytimeClock
from peeky.notify.session import HintSample, HintSession, HintView
from peeky.notify.texts import (
    LOW_MEMES,
    LOW_PLAIN,
    PLAYTIME_MEMES,
    TEMP_MEMES,
    THROTTLE_MEMES,
    THROTTLE_PLAIN,
    hint_text,
)
from peeky.notify.triggers import ThrottleTracker, low_triggered, temperature_hit

__all__ = [
    "COOLDOWN_S",
    "LOW_MEMES",
    "LOW_PLAIN",
    "PLAYTIME_MEMES",
    "TEMP_MEMES",
    "THROTTLE_MEMES",
    "THROTTLE_PLAIN",
    "VISIBLE_S",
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
