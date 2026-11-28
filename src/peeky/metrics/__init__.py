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

Coming: VSync detection (M8).
"""

from peeky.metrics.bound import BoundState, bound_state
from peeky.metrics.findings import Finding, findings, format_session_time
from peeky.metrics.fps import fps_last_minute, fps_last_second, is_gap_frame, live_fps
from peeky.metrics.frames import FrameSample
from peeky.metrics.latency import pc_latency_ms
from peeky.metrics.lows import cap_to_fps, low_fps, one_percent_low, point_one_percent_low
from peeky.metrics.ring import RingBuffer
from peeky.metrics.snapshot import SensorSnapshot
from peeky.metrics.stutter import StutterTracker, stutter_count, stutter_flags
from peeky.metrics.summary import BoundShares, Summary, summarize

__all__ = [
    "BoundShares",
    "BoundState",
    "Finding",
    "FrameSample",
    "RingBuffer",
    "SensorSnapshot",
    "StutterTracker",
    "Summary",
    "bound_state",
    "cap_to_fps",
    "findings",
    "format_session_time",
    "fps_last_minute",
    "fps_last_second",
    "is_gap_frame",
    "live_fps",
    "low_fps",
    "one_percent_low",
    "pc_latency_ms",
    "point_one_percent_low",
    "stutter_count",
    "stutter_flags",
    "summarize",
]
