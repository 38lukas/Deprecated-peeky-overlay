"""Pure calculations: no Qt, no PresentMon, no pythonnet, no Windows calls.

- ``snapshot``: SensorSnapshot (M1.1)

Coming: frames and ring buffer, FPS (M2), lows, stutter, CPU/GPU limit (M3),
session summary (M5), blur recommendation (M8).
"""

from peeky.metrics.snapshot import SensorSnapshot

__all__ = ["SensorSnapshot"]
