"""Pure calculations: no Qt, no PresentMon, no pythonnet, no Windows calls.

- ``snapshot``: SensorSnapshot (M1.1)
- ``frames``: FrameSample (M2.1)
- ``ring``: RingBuffer, fixed capacity, thread-safe (M2.1)
- ``fps``: fps_last_second (M2.2), live_fps with the 1-s "no frames" rule (M2.7),
  is_gap_frame (pause frames stay out of the ring), fps_last_minute (M7.1)
- ``lows``: low_fps, one_percent_low, point_one_percent_low, cap_to_fps (M3.1)
- ``stutter``: stutter_flags, stutter_count, StutterTracker for "per minute" (M3.2)
- ``bound``: BoundState, bound_state from GPU-Busy (M3.3)
- ``latency``: pc_latency_ms, median over the last second (M3.5)
- ``summary``: Summary, BoundShares, summarize over a whole session (M5.3)
- ``findings``: Finding, findings, format_session_time (M5.6)
- ``vsync``: VsyncState, VsyncReason, detect_vsync, fps_at_refresh, VSYNC_HINT (M9.3)
- ``present_mode``: is_exclusive_fullscreen_mode, current_present_mode,
  likely_exclusive_fullscreen, EXCLUSIVE_FULLSCREEN_HINT (M9.4)
- ``display_watch``: DisplayWatch evaluates both at most once per second, DisplayStatus
  for the display check (M9.3 to M9.5)
"""

from peeky.metrics.bound import BoundState, bound_state
from peeky.metrics.display_watch import DISPLAY_CHECK_S, DisplayStatus, DisplayWatch
from peeky.metrics.findings import Finding, findings, format_session_time
from peeky.metrics.fps import fps_last_minute, fps_last_second, is_gap_frame, live_fps
from peeky.metrics.frames import FrameSample
from peeky.metrics.latency import pc_latency_ms
from peeky.metrics.lows import cap_to_fps, low_fps, one_percent_low, point_one_percent_low
from peeky.metrics.present_mode import (
    EXCLUSIVE_FULLSCREEN_HINT,
    current_present_mode,
    is_exclusive_fullscreen_mode,
    likely_exclusive_fullscreen,
)
from peeky.metrics.ring import RingBuffer
from peeky.metrics.snapshot import SensorSnapshot
from peeky.metrics.stutter import StutterTracker, stutter_count, stutter_flags
from peeky.metrics.summary import BoundShares, Summary, summarize
from peeky.metrics.vsync import VSYNC_HINT, VsyncReason, VsyncState, detect_vsync, fps_at_refresh

__all__ = [
    "DISPLAY_CHECK_S",
    "EXCLUSIVE_FULLSCREEN_HINT",
    "VSYNC_HINT",
    "BoundShares",
    "BoundState",
    "DisplayStatus",
    "DisplayWatch",
    "Finding",
    "FrameSample",
    "RingBuffer",
    "SensorSnapshot",
    "StutterTracker",
    "Summary",
    "VsyncReason",
    "VsyncState",
    "bound_state",
    "cap_to_fps",
    "current_present_mode",
    "detect_vsync",
    "findings",
    "format_session_time",
    "fps_at_refresh",
    "fps_last_minute",
    "fps_last_second",
    "is_exclusive_fullscreen_mode",
    "is_gap_frame",
    "likely_exclusive_fullscreen",
    "live_fps",
    "low_fps",
    "one_percent_low",
    "pc_latency_ms",
    "point_one_percent_low",
    "stutter_count",
    "stutter_flags",
    "summarize",
]
