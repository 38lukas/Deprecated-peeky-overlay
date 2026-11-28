"""Refresh rate as a reference for the graph and colours (M9.1). Pure: no Windows calls.

``display.refresh`` reads the monitor's Hz; this module turns it into the reference
frametime. Without a known rate (``None``) Peeky keeps its old fixed reference of 60 Hz.
"""

from __future__ import annotations

import math

DEFAULT_REFRESH_HZ = 60.0


def reference_frametime_ms(hz: float | None) -> float:
    """Frametime of one refresh at ``hz``: 1000 / Hz. ``None``, ≤ 0, NaN or inf → 60 Hz."""
    if hz is None or not math.isfinite(hz) or hz <= 0:
        hz = DEFAULT_REFRESH_HZ
    return 1000.0 / hz
