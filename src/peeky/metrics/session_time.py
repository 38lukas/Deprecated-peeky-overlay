"""Session offset as text. Pure: no Qt, no sqlite, no Windows."""

from __future__ import annotations

import math


def format_session_time(offset_s: float) -> str:
    """Session offset truncated to whole seconds (not rounded).

    Negative or non-finite values become ``"00:00"``. Under one hour the form is
    ``MM:SS`` with both parts zero-padded to 2 (``"23:14"``, ``"00:05"``). From one
    hour on the form is ``H:MM:SS`` (``"1:02:03"``); the hour is not padded.
    """
    if not math.isfinite(offset_s) or offset_s < 0:
        return "00:00"
    whole = int(offset_s)
    minutes, seconds = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"
