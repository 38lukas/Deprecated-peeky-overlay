"""Row captions the tile measures for its label columns. No Qt."""

from __future__ import annotations

# Long captions by row key, as ``overlay.text`` writes them.
LONG_LABELS: dict[str, str] = {
    "low_1": "1%-Low",
    "low_01": "0,1%-Low",
    "stutter": "Stotterer",
    "bound": "Limit",
    "pc_latency": "PC-Latenz",
    "cpu": "CPU",
    "gpu": "GPU",
    "vram": "VRAM",
    "ram": "RAM",
    "gpu_temp": "GPU-Temp",
}

# The frame column holds the frame values and "Kompakt" GPU-Temp; the sensor column the
# sensor rows.
FRAME_LABEL_KEYS = ("low_1", "low_01", "stutter", "bound", "pc_latency", "gpu_temp")
SENSOR_LABEL_KEYS = ("cpu", "gpu", "vram", "ram")
