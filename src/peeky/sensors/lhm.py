"""LibreHardwareMonitor via pythonnet (M1.3): CPU temperature and GPU values.

Every reader returns ``None`` for a value it cannot get, never an invented 0.

Thread rule: everything that touches .NET objects (``LhmSensors``) must run on the one
sensor thread (M1.4). The selection logic (``pick_lhm_values``) works on plain Python
records only.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

_MB_PER_GB = 1024.0

# CPU package temperature names, best first: AMD Ryzen, Intel, older AMD, fallback.
_CPU_TEMP_NAMES = (
    "Core (Tctl/Tdie)",
    "CPU Package",
    "Core (Tdie)",
    "Core (Tctl)",
    "CPU Cores",
    "Core Average",
)
# Prefer a discrete GPU when VRAM size ties (e.g. laptop iGPU + dGPU).
_GPU_TYPE_PRIORITY = {"GpuNvidia": 3, "GpuAmd": 2, "GpuIntel": 1}


@dataclass(frozen=True, slots=True)
class SensorReading:
    """One LHM sensor, copied out of .NET into plain Python."""

    hardware_type: str
    hardware_name: str
    sensor_type: str
    sensor_name: str
    value: float | None


@dataclass(frozen=True, slots=True)
class LhmValues:
    """The values Peeky takes from LibreHardwareMonitor. Field names match SensorSnapshot."""

    cpu_temp_c: float | None = None
    gpu_name: str | None = None
    gpu_load_percent: float | None = None
    gpu_temp_c: float | None = None
    gpu_clock_mhz: float | None = None
    vram_used_gb: float | None = None
    vram_total_gb: float | None = None


class LhmUnavailable(RuntimeError):
    """LibreHardwareMonitor or the .NET runtime could not be loaded."""


def vendor_dir() -> Path:
    """``vendor/`` next to the bundled files in the exe, else in the project root."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "vendor"
    return Path(__file__).resolve().parents[3] / "vendor"


def _find(
    readings: Iterable[SensorReading], sensor_type: str, names: Sequence[str]
) -> float | None:
    """First value (by ``names`` order) of a sensor with this type and name."""
    by_name = {r.sensor_name: r.value for r in readings if r.sensor_type == sensor_type}
    for name in names:
        value = by_name.get(name)
        if value is not None:
            return value
    return None


def _positive(value: float | None) -> float | None:
    """Temperatures of 0 or below mean "not readable" (e.g. CPU without PawnIO)."""
    return value if value is not None and value > 0 else None


def _mb_to_gb(value: float | None) -> float | None:
    return None if value is None else value / _MB_PER_GB


def pick_lhm_values(readings: Sequence[SensorReading]) -> LhmValues:
    """Choose Peeky's values from all LHM sensors, by sensor type and name."""
    cpu = [r for r in readings if r.hardware_type == "Cpu"]
    cpu_temp = _positive(_find(cpu, "Temperature", _CPU_TEMP_NAMES))

    gpus: dict[str, list[SensorReading]] = {}
    for r in readings:
        if r.hardware_type.startswith("Gpu"):
            gpus.setdefault(r.hardware_name, []).append(r)
    if not gpus:
        return LhmValues(cpu_temp_c=cpu_temp)

    def vram_total_mb(sensors: list[SensorReading]) -> float | None:
        return _find(sensors, "SmallData", ("GPU Memory Total", "D3D Dedicated Memory Total"))

    def rank(item: tuple[str, list[SensorReading]]) -> tuple[float, int]:
        _name, sensors = item
        return (vram_total_mb(sensors) or 0.0, _GPU_TYPE_PRIORITY.get(sensors[0].hardware_type, 0))

    gpu_name, gpu = max(gpus.items(), key=rank)

    gpu_temp = _positive(_find(gpu, "Temperature", ("GPU Core",)))
    if gpu_temp is None:
        # Some GPUs (e.g. AMD iGPUs) have no "GPU Core" temperature. Take the first other
        # GPU temperature, but not hot spot or memory, which run much hotter than the core.
        for r in gpu:
            if (
                r.sensor_type == "Temperature"
                and "Hot Spot" not in r.sensor_name
                and "Memory" not in r.sensor_name
            ):
                gpu_temp = _positive(r.value)
                if gpu_temp is not None:
                    break

    return LhmValues(
        cpu_temp_c=cpu_temp,
        gpu_name=gpu_name,
        gpu_load_percent=_find(gpu, "Load", ("GPU Core", "D3D 3D")),
        gpu_temp_c=gpu_temp,
        gpu_clock_mhz=_find(gpu, "Clock", ("GPU Core",)),
        vram_used_gb=_mb_to_gb(
            _find(gpu, "SmallData", ("GPU Memory Used", "D3D Dedicated Memory Used"))
        ),
        vram_total_gb=_mb_to_gb(vram_total_mb(gpu)),
    )


def _clean(value: Any) -> float | None:
    """.NET ``float?`` → Python float; null and NaN become ``None``."""
    if value is None:
        return None
    number = float(value)
    return None if math.isnan(number) else number


class LhmSensors:
    """LibreHardwareMonitor via pythonnet and the built-in .NET Framework.

    All methods must be called from the same thread (the sensor thread, M1.4).
    """

    def __init__(self, vendor: Path | None = None) -> None:
        self._vendor = vendor or vendor_dir()
        self._computer: Any = None
        self._logged_sensors = False

    def open(self) -> None:
        """Load the DLL and open CPU, GPU and memory. Raises ``LhmUnavailable`` on failure."""
        dll = self._vendor / "LibreHardwareMonitorLib.dll"
        if not dll.is_file():
            raise LhmUnavailable(f"{dll} not found; run scripts/fetch_vendor.ps1")
        try:
            import pythonnet

            if pythonnet.get_runtime_info() is None:
                pythonnet.load("netfx")
            if str(self._vendor) not in sys.path:
                sys.path.append(str(self._vendor))

            import clr

            clr.AddReference("LibreHardwareMonitorLib")
            from LibreHardwareMonitor.Hardware import Computer

            computer = Computer()
            computer.IsCpuEnabled = True
            computer.IsGpuEnabled = True
            computer.IsMemoryEnabled = True
            computer.Open()
        except Exception as exc:  # .NET exceptions do not share a Python base class
            raise LhmUnavailable(f"{type(exc).__name__}: {exc}") from exc
        self._computer = computer
        logger.info("LibreHardwareMonitor opened from {}", self._vendor)

    def read(self) -> LhmValues:
        """Update every hardware item once and pick Peeky's values."""
        if self._computer is None:
            return LhmValues()
        readings: list[SensorReading] = []
        for hardware in self._computer.Hardware:
            self._update(hardware)
            self._collect(hardware, readings)
        values = pick_lhm_values(readings)
        if not self._logged_sensors:
            self._logged_sensors = True
            for r in readings:
                logger.info(
                    "LHM sensor: [{}] {} / {} '{}' = {}",
                    r.hardware_type,
                    r.hardware_name,
                    r.sensor_type,
                    r.sensor_name,
                    r.value,
                )
            logger.info("LHM picked: {}", values)
        return values

    def close(self) -> None:
        """Close the LHM computer. Safe to call more than once."""
        computer, self._computer = self._computer, None
        if computer is None:
            return
        try:
            computer.Close()
        except Exception:  # noqa: BLE001
            logger.exception("LibreHardwareMonitor Close() failed")

    def _update(self, hardware: Any) -> None:
        hardware.Update()
        for sub in hardware.SubHardware:
            self._update(sub)

    def _collect(self, hardware: Any, out: list[SensorReading]) -> None:
        hardware_type = str(hardware.HardwareType)
        hardware_name = str(hardware.Name)
        for sensor in hardware.Sensors:
            out.append(
                SensorReading(
                    hardware_type=hardware_type,
                    hardware_name=hardware_name,
                    sensor_type=str(sensor.SensorType),
                    sensor_name=str(sensor.Name),
                    value=_clean(sensor.Value),
                )
            )
        for sub in hardware.SubHardware:
            self._collect(sub, out)
