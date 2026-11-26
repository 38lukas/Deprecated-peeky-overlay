"""Hardware sensors.

- ``system``: psutil and pywin32 (CPU load, RAM, foreground process)
- ``lhm``: LibreHardwareMonitor (CPU temperature, GPU values)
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

__all__ = [
    "ForegroundProcess",
    "LhmSensors",
    "LhmUnavailable",
    "LhmValues",
    "PsutilSensors",
    "SensorReading",
    "bytes_to_gb",
    "foreground_process",
    "pick_lhm_values",
    "vendor_dir",
]
