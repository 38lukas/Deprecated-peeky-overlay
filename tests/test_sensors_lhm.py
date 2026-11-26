import sys
from pathlib import Path

import pytest

from peeky.sensors import (
    LhmSensors,
    LhmUnavailable,
    LhmValues,
    SensorReading,
    pick_lhm_values,
    vendor_dir,
)


def cpu(sensor_type: str, name: str, value: float | None) -> SensorReading:
    return SensorReading("Cpu", "AMD Ryzen 7 PRO 8840HS", sensor_type, name, value)


def gpu(
    sensor_type: str,
    name: str,
    value: float | None,
    hw: str = "AMD Radeon 780M Graphics",
    hw_type: str = "GpuAmd",
) -> SensorReading:
    return SensorReading(hw_type, hw, sensor_type, name, value)


# Shortened from a real LHM 0.9.6 run on a Ryzen 7 PRO 8840HS without admin rights.
RYZEN_780M = [
    cpu("Load", "CPU Total", 17.72),
    cpu("Clock", "Cores (Average)", 0.0),
    cpu("Temperature", "Core (Tctl/Tdie)", 0.0),
    SensorReading("Memory", "Total Memory", "Data", "Memory Used", 21.85),
    gpu("SmallData", "GPU Memory Total", 4096.0),
    gpu("SmallData", "D3D Dedicated Memory Used", 2108.66),
    gpu("Load", "D3D 3D", 6.88),
    gpu("SmallData", "GPU Memory Used", 2108.0),
    gpu("Clock", "GPU Core", 800.0),
    gpu("Temperature", "GPU VR SoC", 58.0),
    gpu("Load", "GPU Core", 6.0),
]


def test_real_ryzen_780m_readings() -> None:
    values = pick_lhm_values(RYZEN_780M)
    assert values == LhmValues(
        cpu_temp_c=None,  # 0 °C without PawnIO counts as missing
        gpu_name="AMD Radeon 780M Graphics",
        gpu_load_percent=6.0,
        gpu_temp_c=58.0,  # no "GPU Core" temperature, falls back to "GPU VR SoC"
        gpu_clock_mhz=800.0,
        vram_used_gb=2108.0 / 1024,
        vram_total_gb=4.0,
    )


def test_intel_cpu_package_temperature() -> None:
    readings = [
        SensorReading("Cpu", "Intel Core i7", "Temperature", "Core Max", 80.0),
        SensorReading("Cpu", "Intel Core i7", "Temperature", "CPU Package", 71.0),
    ]
    assert pick_lhm_values(readings).cpu_temp_c == 71.0


def test_no_gpu_gives_none_for_gpu_fields() -> None:
    values = pick_lhm_values([cpu("Temperature", "Core (Tctl/Tdie)", 65.5)])
    assert values == LhmValues(cpu_temp_c=65.5)


def test_laptop_prefers_discrete_gpu() -> None:
    readings = [
        gpu("SmallData", "GPU Memory Total", 512.0, hw="Intel UHD", hw_type="GpuIntel"),
        gpu("Load", "GPU Core", 3.0, hw="Intel UHD", hw_type="GpuIntel"),
        gpu("SmallData", "GPU Memory Total", 8192.0, hw="RTX 4070", hw_type="GpuNvidia"),
        gpu("Load", "GPU Core", 97.0, hw="RTX 4070", hw_type="GpuNvidia"),
        gpu("Temperature", "GPU Hot Spot", 88.0, hw="RTX 4070", hw_type="GpuNvidia"),
        gpu("Temperature", "GPU Core", 74.0, hw="RTX 4070", hw_type="GpuNvidia"),
    ]
    values = pick_lhm_values(readings)
    assert values.gpu_name == "RTX 4070"
    assert values.gpu_load_percent == 97.0
    assert values.gpu_temp_c == 74.0
    assert values.vram_total_gb == 8.0


def test_equal_vram_prefers_nvidia_over_amd_igpu() -> None:
    readings = [
        gpu("SmallData", "GPU Memory Total", 4096.0),
        gpu("SmallData", "GPU Memory Total", 4096.0, hw="RTX 3050", hw_type="GpuNvidia"),
    ]
    assert pick_lhm_values(readings).gpu_name == "RTX 3050"


def test_gpu_temperature_ignores_hot_spot_and_memory() -> None:
    readings = [
        gpu("Temperature", "GPU Hot Spot", 95.0),
        gpu("Temperature", "GPU Memory Junction", 90.0),
    ]
    assert pick_lhm_values(readings).gpu_temp_c is None


def test_missing_values_fall_back_to_d3d_sensors() -> None:
    readings = [
        gpu("Load", "GPU Core", None),
        gpu("Load", "D3D 3D", 12.0),
        gpu("SmallData", "D3D Dedicated Memory Used", 1024.0),
        gpu("SmallData", "D3D Dedicated Memory Total", 2048.0),
    ]
    values = pick_lhm_values(readings)
    assert values.gpu_load_percent == 12.0
    assert values.vram_used_gb == 1.0
    assert values.vram_total_gb == 2.0
    assert values.gpu_clock_mhz is None


def test_vendor_dir_in_project() -> None:
    assert vendor_dir() == Path(__file__).resolve().parents[1] / "vendor"


def test_vendor_dir_in_exe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert vendor_dir() == tmp_path / "vendor"


def test_missing_dll_raises_and_read_stays_empty(tmp_path: Path) -> None:
    sensors = LhmSensors(vendor=tmp_path)
    with pytest.raises(LhmUnavailable, match="not found"):
        sensors.open()
    assert sensors.read() == LhmValues()
    sensors.close()  # must not raise


@pytest.mark.skipif(
    not (vendor_dir() / "LibreHardwareMonitorLib.dll").is_file(),
    reason="vendor DLLs missing; run scripts/fetch_vendor.ps1",
)
def test_real_lhm_finds_a_gpu() -> None:
    sensors = LhmSensors()
    sensors.open()
    try:
        values = sensors.read()
    finally:
        sensors.close()
    assert values.gpu_name
