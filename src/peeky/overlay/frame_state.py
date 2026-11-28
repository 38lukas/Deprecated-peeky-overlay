"""Frame values for the overlay, one update per 20-Hz tick (M3.1–M3.5). No Qt.

``FrameState.update`` reads the ring once per tick, the whole ring (10 000 frames).
FPS, the 1%-low, the graph, the limit, latency and the stutter tracker use only the
newest ``FPS_FRAMES`` (2000) of that read. The minute average for the 1%-low hint uses
the whole read, so a fast stretch at the end cannot hide a slower minute that is still
in the ring. The 0,1%-low is recomputed every ``LOWS_INTERVAL_S`` (2× per second) and
cached: picking the slowest of 10 000 frames 20× per second would be wasted work. The
1%-low (1000 frames) is cheap and computed every tick, so it never lags behind the FPS.

Shown lows are capped to the current FPS (``metrics.cap_to_fps``). When the capture's
``generation`` changes (ring cleared: new target, new swap chain, PresentMon restart),
the stutter tracker resets and the lows are recomputed right away.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from peeky.capture.router import CaptureStatus
from peeky.metrics import (
    FrameSample,
    StutterTracker,
    bound_state,
    cap_to_fps,
    fps_last_minute,
    live_fps,
    one_percent_low,
    pc_latency_ms,
    point_one_percent_low,
    stutter_flags,
)
from peeky.metrics.lows import POINT_ONE_PERCENT_WINDOW
from peeky.metrics.stutter import HISTORY_FRAMES
from peeky.overlay.text import FrameStats

# Frametimes shown in the graph by default (``Settings.graph_frames``, 60–1000).
GRAPH_FRAMES = 240
# Frames read on a normal tick; covers one second up to 2000 FPS.
FPS_FRAMES = 2000
# The 0,1%-low is recomputed about this often (10 ticks at the default 20 Hz).
LOWS_INTERVAL_S = 0.5
DEFAULT_REFRESH_HZ = 20


def lows_every_ticks(refresh_hz: int) -> int:
    """Ticks between two 0,1%-low recomputations at ``refresh_hz``."""
    return max(1, round(refresh_hz * LOWS_INTERVAL_S))


class FrameReader(Protocol):
    """The part of ``RingBuffer`` the frame state reads."""

    def latest(self, n: int | None = None) -> list[FrameSample]: ...


@dataclass(frozen=True, slots=True)
class FrameUpdate:
    """Result of one tick."""

    fps: float | None  # ``None`` = no frames for over 1 s ("—")
    stats: FrameStats
    graph_frametimes: tuple[float, ...]  # newest ``graph_frames``, empty while not live
    graph_stutters: tuple[bool, ...]  # one flag per graph frametime
    new_frames: bool  # graph content changed since the previous tick
    minute_fps: float | None  # average over up to 60 s of the ring (M7.1)


class FrameState:
    """Frame-derived overlay state. Single-threaded: only the UI timer calls it."""

    def __init__(
        self, graph_frames: int = GRAPH_FRAMES, refresh_hz: int = DEFAULT_REFRESH_HZ
    ) -> None:
        self._graph_frames = graph_frames
        self._lows_every = lows_every_ticks(refresh_hz)
        self._tick = 0
        self._generation: int | None = None
        self._target: str | None = None
        self._point_one_low: float | None = None
        self._stutters = StutterTracker()
        self._last_frame_ts: float | None = None
        self._graph: tuple[tuple[float, ...], tuple[bool, ...]] = ((), ())

    @property
    def graph_frames(self) -> int:
        return self._graph_frames

    def configure(self, graph_frames: int, refresh_hz: int) -> None:
        """Change graph length and tick rate; the graph is rebuilt on the next update."""
        if graph_frames != self._graph_frames:
            self._graph_frames = graph_frames
            self._last_frame_ts = None
            self._graph = ((), ())
        self._lows_every = lows_every_ticks(refresh_hz)

    def update(self, status: CaptureStatus, ring: FrameReader, now: float) -> FrameUpdate:
        if status.generation != self._generation or status.target_name != self._target:
            self._generation = status.generation
            self._target = status.target_name
            self._stutters.reset()
            self._tick = 0  # recompute the 0,1%-low right away
        lows_due = self._tick % self._lows_every == 0
        self._tick += 1

        # One read of the whole ring. The minute average needs frames older than the
        # newest 2000; above ~33 FPS those 2000 are less than a minute.
        frames = ring.latest(POINT_ONE_PERCENT_WINDOW)
        frametimes = [f.frametime_ms for f in frames]
        if lows_due:
            self._point_one_low = point_one_percent_low(frametimes)
        recent = frames[-FPS_FRAMES:]
        recent_ft = frametimes[-FPS_FRAMES:]
        self._stutters.update(recent)
        fps = live_fps(recent_ft, status.last_frame_at, now)
        stats = FrameStats(
            one_percent_low=cap_to_fps(one_percent_low(recent_ft), fps),
            point_one_percent_low=cap_to_fps(self._point_one_low, fps),
            stutters_per_minute=self._stutters.per_minute(),
            bound=bound_state(recent_ft, [f.gpu_busy_ms for f in recent]),
            pc_latency_ms=pc_latency_ms([f.pc_latency_ms for f in recent], recent_ft),
        )
        new_frames = self._update_graph(frames, frametimes, live=fps is not None)
        return FrameUpdate(
            fps, stats, self._graph[0], self._graph[1], new_frames, fps_last_minute(frames)
        )

    def _update_graph(self, frames: list[FrameSample], frametimes: list[float], live: bool) -> bool:
        """Keep the newest frames for the graph; empty while no frames arrive."""
        newest = frames[-1].timestamp_s if frames and live else None
        changed = newest != self._last_frame_ts
        self._last_frame_ts = newest
        if not changed:
            return False
        if newest is None:
            self._graph = ((), ())
            return True
        # Extra history in front so the first shown frames have a full stutter median.
        n = self._graph_frames
        window = frametimes[-(n + HISTORY_FRAMES) :]
        self._graph = (tuple(window[-n:]), tuple(stutter_flags(window)[-n:]))
        return True
