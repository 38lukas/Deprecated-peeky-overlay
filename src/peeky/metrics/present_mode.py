"""Exclusive fullscreen from PresentMon's present mode (M9.4). Heuristic, pure.

PresentMon 2.4 writes ``Hardware: Legacy Flip`` and ``Hardware: Legacy Copy to front
buffer`` for presents that bypass the desktop compositor the old way, which in practice
means exclusive fullscreen: the overlay is not visible there. ``Hardware: Independent
Flip`` (borderless/flip model on top) and ``Composed: …`` are not. Matching is tolerant:
case, separators and the enum spelling (``Hardware_Legacy_Flip``,
``Hardware_Legacy_Copy_To_FrontBuffer``) do not matter; ``hardware`` and ``legacy`` must
both be words of the mode.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence

from peeky.metrics.frames import FrameSample

EXCLUSIVE_FULLSCREEN_HINT = (
    "Exklusives Vollbild – Overlay unsichtbar, im Spiel auf Randloses Fenster stellen"
)

MODE_FRAMES = 120

_WORD = re.compile(r"[a-z]+")


def is_exclusive_fullscreen_mode(present_mode: str | None) -> bool:
    """``True`` for the legacy hardware modes (likely exclusive fullscreen)."""
    if not present_mode:
        return False
    words = _WORD.findall(present_mode.lower())
    return bool(words) and words[0] == "hardware" and "legacy" in words


def current_present_mode(frames: Sequence[FrameSample]) -> str | None:
    """Most common present mode among the newest ``MODE_FRAMES`` frames; ``None`` if no
    frame reports one. A tie goes to the mode seen first in that window."""
    modes = [f.present_mode for f in frames[-MODE_FRAMES:] if f.present_mode]
    if not modes:
        return None
    return Counter(modes).most_common(1)[0][0]


def likely_exclusive_fullscreen(frames: Sequence[FrameSample]) -> bool | None:
    """Heuristic on recent frames: ``None`` if no present mode is known."""
    mode = current_present_mode(frames)
    return None if mode is None else is_exclusive_fullscreen_mode(mode)
