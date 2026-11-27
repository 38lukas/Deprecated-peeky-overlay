"""Pure calculations: no Qt, no PresentMon, no pythonnet, no Windows calls.

- ``snapshot``: SensorSnapshot (M1.1)
- ``frames``: FrameSample (M2.1)
- ``ring``: RingBuffer, fixed capacity, thread-safe (M2.1)
- ``fps``: fps_last_second (M2.2), live_fps with the 1-s "no frames" rule (M2.7)
- ``lows``: low_fps, one_percent_low, point_one_percent_low (M3.1)
- ``stutter``: stutter_flags, stutter_count, StutterTracker for "per minute" (M3.2)
- ``bound``: BoundState, bound_state from GPU-Busy (M3.3)

Coming: session summary (M5), VSync detection (M8).
"""

from peeky.metrics.bound import BoundState, bound_state
from peeky.metrics.fps import fps_last_second, live_fps
from peeky.metrics.frames import FrameSample
from peeky.metrics.lows import low_fps, one_percent_low, point_one_percent_low
from peeky.metrics.ring import RingBuffer
from peeky.metrics.snapshot import SensorSnapshot
from peeky.metrics.stutter import StutterTracker, stutter_count, stutter_flags

__all__ = [
    "BoundState",
    "FrameSample",
    "RingBuffer",
    "SensorSnapshot",
    "StutterTracker",
    "bound_state",
    "fps_last_second",
    "live_fps",
    "low_fps",
    "one_percent_low",
    "point_one_percent_low",
    "stutter_count",
    "stutter_flags",
]
