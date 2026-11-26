"""Pure calculations: no Qt, no PresentMon, no pythonnet, no Windows calls.

- ``snapshot``: SensorSnapshot (M1.1)
- ``frames``: FrameSample (M2.1)
- ``ring``: RingBuffer, fixed capacity, thread-safe (M2.1)
- ``fps``: fps_last_second (M2.2), live_fps with the 1-s "no frames" rule (M2.7)

Coming: lows, stutter, CPU/GPU limit (M3), session summary (M5),
blur recommendation (M8).
"""

from peeky.metrics.fps import fps_last_second, live_fps
from peeky.metrics.frames import FrameSample
from peeky.metrics.ring import RingBuffer
from peeky.metrics.snapshot import SensorSnapshot

__all__ = ["FrameSample", "RingBuffer", "SensorSnapshot", "fps_last_second", "live_fps"]
