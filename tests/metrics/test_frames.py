import dataclasses

import pytest

from peeky.metrics import FrameSample, RingBuffer


def test_optional_columns_default_to_none() -> None:
    frame = FrameSample(timestamp_s=12.5, frametime_ms=16.667)
    assert frame.gpu_busy_ms is None
    assert frame.sync_interval is None
    assert frame.present_mode is None
    assert frame.pc_latency_ms is None


def test_frame_is_frozen() -> None:
    frame = FrameSample(timestamp_s=0.0, frametime_ms=8.3)
    with pytest.raises(dataclasses.FrozenInstanceError):
        frame.frametime_ms = 1.0  # type: ignore[misc]


def test_frames_in_ring_buffer() -> None:
    ring: RingBuffer[FrameSample] = RingBuffer(2)
    for i in range(3):
        ring.append(FrameSample(timestamp_s=i * 0.01, frametime_ms=10.0 + i, gpu_busy_ms=9.0))
    assert [f.frametime_ms for f in ring.latest()] == [11.0, 12.0]
