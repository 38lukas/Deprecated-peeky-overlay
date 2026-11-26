"""Hardware sensors.

- ``system``: psutil and pywin32 (CPU load, RAM, foreground process)
- ``lhm``: LibreHardwareMonitor (CPU temperature, GPU values)
- ``thread``: sensor thread that combines both into a ``SensorSnapshot``
"""

from peeky.sensors.lhm import (
    LhmSensors,
    LhmUnavailable,
    LhmValues,
    SensorReading,
    pick_lhm_values,
    vendor_dir,
)
from peeky.sensors.system import (
    ForegroundProcess,
    PsutilSensors,
    bytes_to_gb,
    foreground_process,
)
from peeky.sensors.thread import SensorThread

__all__ = [
    "ForegroundProcess",
    "LhmSensors",
    "LhmUnavailable",
    "LhmValues",
    "PsutilSensors",
    "SensorReading",
    "SensorThread",
    "bytes_to_gb",
    "foreground_process",
    "pick_lhm_values",
    "vendor_dir",
]
