"""CSV export of one recorded session (M5.7).

One UTF-8 file with a BOM holds frame rows and sensor rows. Missing values are
empty fields, never ``"None"`` and never an invented ``0``. Parent directories
are not created.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from pathlib import Path

from peeky.recording.database import FrameRow, SensorRow

# German column names: the file is what the user opens.
CSV_HEADER: tuple[str, ...] = (
    "art",
    "zeit_ms",
    "frametime_ms",
    "gpu_busy_ms",
    "cpu_auslastung_prozent",
    "cpu_temp_c",
    "gpu_name",
    "gpu_auslastung_prozent",
    "gpu_temp_c",
    "gpu_takt_mhz",
    "vram_belegt_gb",
    "vram_gesamt_gb",
    "ram_belegt_gb",
    "ram_gesamt_gb",
)


def export_session_csv(path: Path, frames: Sequence[FrameRow], sensors: Sequence[SensorRow]) -> int:
    """Write ``frames`` and ``sensors`` as one CSV. Return the number of data rows.

    Sorted by ``zeit_ms`` ascending; at the same time a frame row (``art`` "Bild")
    comes before a sensor row (``art`` "Sensor"). Frame rows fill the frametime
    columns and leave sensor columns empty; sensor rows do the opposite. Numbers
    use a decimal point via ``format(value, ".6g")``. ``zeit_ms`` is a decimal
    integer. ``gpu_name`` is written as-is.
    """
    rows: list[tuple[int, int, list[str]]] = [
        (frame.offset_ms, 0, _frame_fields(frame)) for frame in frames
    ]
    rows.extend((sensor.offset_ms, 1, _sensor_fields(sensor)) for sensor in sensors)
    rows.sort(key=lambda item: (item[0], item[1]))
    # newline="" keeps lineterminator="\n" from being rewritten as CRLF on Windows.
    # utf-8-sig writes the BOM.
    with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=",", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(CSV_HEADER)
        writer.writerows(fields for _offset, _kind, fields in rows)
    return len(rows)


def _frame_fields(frame: FrameRow) -> list[str]:
    return _row(
        "Bild",
        frame.offset_ms,
        {
            "frametime_ms": frame.frametime_ms,
            "gpu_busy_ms": frame.gpu_busy_ms,
        },
    )


def _sensor_fields(sensor: SensorRow) -> list[str]:
    return _row(
        "Sensor",
        sensor.offset_ms,
        {
            "cpu_auslastung_prozent": sensor.cpu_load_percent,
            "cpu_temp_c": sensor.cpu_temp_c,
            "gpu_name": sensor.gpu_name,
            "gpu_auslastung_prozent": sensor.gpu_load_percent,
            "gpu_temp_c": sensor.gpu_temp_c,
            "gpu_takt_mhz": sensor.gpu_clock_mhz,
            "vram_belegt_gb": sensor.vram_used_gb,
            "vram_gesamt_gb": sensor.vram_total_gb,
            "ram_belegt_gb": sensor.ram_used_gb,
            "ram_gesamt_gb": sensor.ram_total_gb,
        },
    )


def _row(art: str, offset_ms: int, values: dict[str, float | str | None]) -> list[str]:
    fields = dict.fromkeys(CSV_HEADER, "")
    fields["art"] = art
    fields["zeit_ms"] = format(offset_ms, "d")
    for key, value in values.items():
        fields[key] = _cell(value)
    return [fields[column] for column in CSV_HEADER]


def _cell(value: float | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return format(value, ".6g")
