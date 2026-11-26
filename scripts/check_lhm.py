"""Load test for LibreHardwareMonitorLib via pythonnet and the built-in .NET Framework (M0.13).

Run from an administrator console:

    uv run python scripts/check_lhm.py

Success criterion for M0.13: the output contains the GPU name and a GPU load sensor.
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VENDOR_DIR = REPO_ROOT / "vendor"


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def print_hardware(hardware, indent: str = "") -> None:
    print(f"{indent}[{hardware.HardwareType}] {hardware.Name}")
    for sensor in hardware.Sensors:
        if sensor.Value is None:
            continue
        print(f"{indent}    {sensor.SensorType!s:<12} {sensor.Name:<40} {float(sensor.Value):.2f}")
    for sub in hardware.SubHardware:
        print_hardware(sub, indent + "    ")


def update_hardware(hardware) -> None:
    hardware.Update()
    for sub in hardware.SubHardware:
        update_hardware(sub)


def main() -> int:
    # Keep umlauts intact when output is piped or redirected (default would be cp1252).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not is_admin():
        print(
            "WARNUNG: Keine Administratorrechte. LibreHardwareMonitor liefert dann nur "
            "wenige oder keine Sensoren. Konsole als Administrator öffnen.\n"
        )

    print(f"vendor: {VENDOR_DIR}")
    try:
        import pythonnet

        pythonnet.load("netfx")
        sys.path.append(str(VENDOR_DIR))

        import clr

        clr.AddReference("LibreHardwareMonitorLib")
        from LibreHardwareMonitor.Hardware import Computer

        computer = Computer()
        computer.IsCpuEnabled = True
        computer.IsGpuEnabled = True
        computer.IsMemoryEnabled = True
    except Exception as exc:  # noqa: BLE001 - report every load failure, incl. .NET exceptions
        print(f"FEHLER beim Laden: {type(exc).__module__}.{type(exc).__name__}: {exc}")
        return 1

    print("Assembly geladen, Computer erzeugt.")
    try:
        computer.Open()
        for hardware in computer.Hardware:
            update_hardware(hardware)
        for hardware in computer.Hardware:
            print_hardware(hardware)
    except Exception as exc:  # noqa: BLE001
        print(f"FEHLER beim Auslesen: {type(exc).__module__}.{type(exc).__name__}: {exc}")
        return 2
    finally:
        try:
            computer.Close()
        except Exception as exc:  # noqa: BLE001 - must not hide the read error above
            print(f"WARNUNG beim Schließen: {type(exc).__name__}: {exc}")

    print(
        "\nM0.13 gilt als erfüllt, wenn oben ein GPU-Eintrag mit Namen und ein "
        "Load-Sensor (z. B. 'GPU Core') erscheinen."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
