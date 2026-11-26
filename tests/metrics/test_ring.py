import threading

import pytest

from peeky.metrics import RingBuffer


def test_keeps_order_oldest_first() -> None:
    ring: RingBuffer[int] = RingBuffer(5)
    ring.extend([1, 2, 3])
    assert ring.latest() == [1, 2, 3]
    assert len(ring) == 3


def test_full_buffer_overwrites_oldest() -> None:
    ring: RingBuffer[int] = RingBuffer(3)
    ring.extend([1, 2, 3])
    ring.append(4)
    assert ring.latest() == [2, 3, 4]
    assert len(ring) == 3


def test_wraparound_many_times() -> None:
    ring: RingBuffer[int] = RingBuffer(4)
    ring.extend(range(103))
    assert ring.latest() == [99, 100, 101, 102]
    assert ring.latest(2) == [101, 102]


@pytest.mark.parametrize(("n", "expected"), [(0, []), (-1, []), (2, [2, 3]), (10, [1, 2, 3])])
def test_latest_n_is_clamped(n: int, expected: list[int]) -> None:
    ring: RingBuffer[int] = RingBuffer(5)
    ring.extend([1, 2, 3])
    assert ring.latest(n) == expected


def test_empty_buffer() -> None:
    ring: RingBuffer[int] = RingBuffer(3)
    assert ring.latest() == []
    assert len(ring) == 0


def test_latest_is_a_copy() -> None:
    ring: RingBuffer[int] = RingBuffer(3)
    ring.extend([1, 2])
    snapshot = ring.latest()
    ring.append(3)
    assert snapshot == [1, 2]


def test_clear() -> None:
    ring: RingBuffer[int] = RingBuffer(3)
    ring.extend([1, 2, 3, 4])
    ring.clear()
    assert ring.latest() == []
    ring.append(9)
    assert ring.latest() == [9]


def test_capacity_must_be_positive() -> None:
    with pytest.raises(ValueError):
        RingBuffer(0)
    assert RingBuffer(10_000).capacity == 10_000


def test_concurrent_writer_and_reader_see_consistent_windows() -> None:
    ring: RingBuffer[int] = RingBuffer(1000)
    done = threading.Event()

    def writer() -> None:
        for i in range(200_000):
            ring.append(i)
        done.set()

    thread = threading.Thread(target=writer)
    thread.start()
    while not done.is_set():
        window = ring.latest(500)
        if not window:
            continue
        # Whatever moment we read, the window is a gap-free run of consecutive numbers.
        assert window == list(range(window[0], window[0] + len(window)))
    thread.join()
    assert ring.latest(3) == [199_997, 199_998, 199_999]
