"""PresentMon CSV parsing by column name (M2.3).

PresentMon's column order and some names differ between versions and options, so the
parser looks columns up by name, with aliases. Pure apart from logging the header:
no process handling here (that is ``presentmon.py``, M2.5).
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass

from loguru import logger

from peeky.metrics import FrameSample

# Column names per field, preferred name first. Checked against the strings in
# PresentMon 2.4.1; confirm with the logged header of the first real run (M2 "Fertig, wenn").
_APPLICATION = ("Application",)
_PROCESS_ID = ("ProcessID",)
_SWAP_CHAIN = ("SwapChainAddress",)
_FRAMETIME = ("MsBetweenPresents", "msBetweenPresents", "FrameTime")
# Time of the present: seconds (2.x default, 1.x) or milliseconds.
_TIME_SECONDS = ("CPUStartTime", "CPUStartTimeInSeconds", "TimeInSeconds")
_TIME_MS = ("CPUStartTimeInMs", "TimeInMs")
_SYNC_INTERVAL = ("SyncInterval",)
_PRESENT_MODE = ("PresentMode",)
_GPU_BUSY = ("MsGPUBusy", "GPUBusy")
_PC_LATENCY = ("MsPCLatency", "PCLatency")

_MISSING_VALUES = frozenset({"", "NA", "N/A"})


class HeaderError(ValueError):
    """The header lacks a required column."""


@dataclass(frozen=True, slots=True)
class PresentRow:
    """One parsed CSV line: who presented, on which swap chain, and the frame."""

    application: str
    process_id: int
    swap_chain: str
    frame: FrameSample


def _find(index: dict[str, int], names: tuple[str, ...]) -> int | None:
    for name in names:
        if name in index:
            return index[name]
    return None


def _text(fields: list[str], column: int | None) -> str | None:
    if column is None:
        return None
    value = fields[column].strip()
    return None if value in _MISSING_VALUES else value


def _float(fields: list[str], column: int | None) -> float | None:
    text = _text(fields, column)
    if text is None:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _int(fields: list[str], column: int | None) -> int | None:
    text = _text(fields, column)
    if text is None:
        return None
    try:
        return int(text)
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class CsvLayout:
    """Column positions taken from one header line. Optional columns may be ``None``."""

    width: int
    application: int
    process_id: int
    swap_chain: int
    frametime: int
    time: int
    time_scale: float  # multiply the time column by this to get seconds
    sync_interval: int | None
    present_mode: int | None
    gpu_busy: int | None
    pc_latency: int | None

    @classmethod
    def from_header(cls, line: str) -> CsvLayout:
        """Build the layout from PresentMon's header line; raises ``HeaderError``."""
        names = [name.strip() for name in line.lstrip("﻿").strip().split(",")]
        index = {name: i for i, name in enumerate(names)}

        time_s = _find(index, _TIME_SECONDS)
        time_ms = _find(index, _TIME_MS)
        required = {
            "Application": _find(index, _APPLICATION),
            "ProcessID": _find(index, _PROCESS_ID),
            "SwapChainAddress": _find(index, _SWAP_CHAIN),
            "frametime (" + "/".join(_FRAMETIME) + ")": _find(index, _FRAMETIME),
            "time (" + "/".join(_TIME_SECONDS + _TIME_MS) + ")": (
                time_s if time_s is not None else time_ms
            ),
        }
        missing = [name for name, column in required.items() if column is None]
        if missing:
            raise HeaderError(f"PresentMon header lacks {', '.join(missing)}: {line.strip()}")

        layout = cls(
            width=len(names),
            application=index[_APPLICATION[0]],
            process_id=index[_PROCESS_ID[0]],
            swap_chain=index[_SWAP_CHAIN[0]],
            frametime=_find(index, _FRAMETIME),  # type: ignore[arg-type]  # checked above
            time=time_s if time_s is not None else time_ms,  # type: ignore[arg-type]
            time_scale=1.0 if time_s is not None else 0.001,
            sync_interval=_find(index, _SYNC_INTERVAL),
            present_mode=_find(index, _PRESENT_MODE),
            gpu_busy=_find(index, _GPU_BUSY),
            pc_latency=_find(index, _PC_LATENCY),
        )

        def name(column: int | None) -> str:
            return "—" if column is None else names[column]

        logger.info("PresentMon header: {}", line.strip())
        logger.info(
            "PresentMon columns: frametime={} time={} sync={} mode={} gpu_busy={} pc_latency={}",
            name(layout.frametime),
            name(layout.time),
            name(layout.sync_interval),
            name(layout.present_mode),
            name(layout.gpu_busy),
            name(layout.pc_latency),
        )
        return layout

    def split(self, line: str) -> list[str] | None:
        """Fields of one line, or ``None`` if the line does not match the header width."""
        fields = line.rstrip("\r\n").split(",")
        if len(fields) == self.width:
            return fields
        # An application name with a comma comes quoted; only then pay for the csv module.
        if '"' in line:
            fields = next(csv.reader([line.rstrip("\r\n")]))
            if len(fields) == self.width:
                return fields
        return None

    def parse(self, line: str) -> PresentRow | None:
        """Parse one data line. ``None`` for anything unusable: wrong width, ``NA`` or
        non-positive frametime, unreadable process ID or time, or a repeated header."""
        fields = self.split(line)
        if fields is None:
            return None
        frametime = _float(fields, self.frametime)
        if frametime is None or frametime <= 0:
            return None
        time = _float(fields, self.time)
        process_id = _int(fields, self.process_id)
        application = _text(fields, self.application)
        swap_chain = _text(fields, self.swap_chain)
        if time is None or process_id is None or application is None or swap_chain is None:
            return None
        return PresentRow(
            application=application,
            process_id=process_id,
            swap_chain=swap_chain,
            frame=FrameSample(
                timestamp_s=time * self.time_scale,
                frametime_ms=frametime,
                gpu_busy_ms=_float(fields, self.gpu_busy),
                sync_interval=_int(fields, self.sync_interval),
                present_mode=_text(fields, self.present_mode),
                pc_latency_ms=_float(fields, self.pc_latency),
            ),
        )
