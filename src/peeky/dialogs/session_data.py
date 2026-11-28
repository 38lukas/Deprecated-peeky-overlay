"""Pure session-list and frametime-series helpers (M5.5). No Qt.

The dialog fills its table from ``session_line`` only, and draws
``condense_frames`` so a spike between the kept samples is not lost.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from peeky.metrics import Finding, Summary, format_session_time
from peeky.overlay.text import MISSING, fmt_fps
from peeky.recording.database import KIND_LABELS, FrameRow, SessionRecord
from peeky.recording.samples import duration_s

NO_FINDINGS = "Keine Auffälligkeiten."


@dataclass(frozen=True, slots=True)
class SeriesPoint:
    index: int
    offset_ms: int
    frametime_ms: float
    peak: bool


@dataclass(frozen=True, slots=True)
class SessionLine:
    session_id: int
    game: str
    kind: str
    when: str
    duration: str
    fps: str
    low: str


def session_line(record: SessionRecord, summary: Summary) -> SessionLine:
    """One table row. Duration prefers the wall clock once the session has ended."""
    return SessionLine(
        session_id=record.id,
        game=record.process_name,
        kind=KIND_LABELS[record.kind],
        when=record.started_at.astimezone().strftime("%d.%m.%Y %H:%M"),
        duration=_duration_text(record, summary),
        fps=fmt_fps(summary.avg_fps),
        low=fmt_fps(summary.one_percent_low),
    )


def series_title(line: SessionLine) -> str:
    """Graph heading: game and the same local date the table shows."""
    return f"{line.game} · {line.when}"


def csv_file_name(record: SessionRecord) -> str:
    """``Peeky-{process}-{YYYYMMDD-HHMM}.csv`` from ``started_at`` in local time."""
    stamp = record.started_at.astimezone().strftime("%Y%m%d-%H%M")
    return f"Peeky-{record.process_name}-{stamp}.csv"


def findings_text(game: str, found: Sequence[Finding], *, prefix_game: bool) -> str:
    """Finding lines, or ``NO_FINDINGS``. Two sessions prefix each block with the game."""
    body = NO_FINDINGS if not found else "\n".join(item.text for item in found)
    if prefix_game:
        return f"{game}\n{body}"
    return body


def condense_frames(frames: Sequence[FrameRow], max_points: int = 800) -> list[SeriesPoint]:
    """Keep every n-th frame and the peak of each section.

    ``max_points`` below 2 raises ``ValueError``. An empty ``frames`` returns
    ``[]``. Up to ``max_points`` frames are returned unchanged, each with
    ``peak=False``.

    Otherwise ``n = max(1, ceil(len(frames) / (max_points // 2)))`` and each
    slice ``frames[i:i + n]`` contributes its first frame and, when the highest
    frametime sits on a different frame, that frame too. The peak is stored
    once with ``peak=True``; ties keep the earliest frame. The result is ordered
    by frame index and has no duplicate indices, and it is at most ``max_points``
    long.
    """
    if max_points < 2:
        raise ValueError("max_points must be at least 2")
    count = len(frames)
    if count == 0:
        return []
    if count <= max_points:
        return [
            SeriesPoint(
                index=index,
                offset_ms=frame.offset_ms,
                frametime_ms=frame.frametime_ms,
                peak=False,
            )
            for index, frame in enumerate(frames)
        ]

    n = max(1, math.ceil(count / (max_points // 2)))
    chosen: dict[int, bool] = {}
    for start in range(0, count, n):
        end = min(start + n, count)
        peak_at = _peak_index(frames, start, end)
        chosen[start] = peak_at == start
        if peak_at != start:
            chosen[peak_at] = True
    return [
        SeriesPoint(
            index=index,
            offset_ms=frames[index].offset_ms,
            frametime_ms=frames[index].frametime_ms,
            peak=chosen[index],
        )
        for index in sorted(chosen)
    ]


def _duration_text(record: SessionRecord, summary: Summary) -> str:
    wall = duration_s(record)
    if wall is not None:
        return format_session_time(wall)
    if summary.duration_s is None:
        return MISSING
    return format_session_time(summary.duration_s)


def _peak_index(frames: Sequence[FrameRow], start: int, end: int) -> int:
    """Index of the highest frametime in ``frames[start:end]``. Ties keep ``start``."""
    best = start
    best_ft = frames[start].frametime_ms
    for index in range(start + 1, end):
        frametime = frames[index].frametime_ms
        if frametime > best_ft:
            best = index
            best_ft = frametime
    return best
