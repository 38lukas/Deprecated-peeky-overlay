from peeky.metrics import DisplayWatch, FrameSample, VsyncReason


def frames(count: int, ms: float, sync: int | None = None, mode: str | None = None):
    t, out = 0.0, []
    for _ in range(count):
        t += ms / 1000
        out.append(FrameSample(t, ms, sync_interval=sync, present_mode=mode))
    return out


class Source:
    def __init__(self, data: list[FrameSample]) -> None:
        self.data = data
        self.reads = 0

    def __call__(self) -> list[FrameSample]:
        self.reads += 1
        return self.data


def test_reads_the_ring_at_most_once_per_second() -> None:
    watch = DisplayWatch()
    source = Source(frames(200, 7.0, sync=1))
    watch.update(10.0, "Game.exe", source, 144)
    for i in range(19):
        watch.update(10.0 + i * 0.05, "Game.exe", source, 144)
    assert source.reads == 1
    watch.update(11.0, "Game.exe", source, 144)
    assert source.reads == 2
    assert watch.vsync is not None and watch.vsync.reason is VsyncReason.SYNC_INTERVAL


def test_no_target_reads_nothing_and_a_new_target_evaluates_now() -> None:
    watch = DisplayWatch()
    source = Source(frames(200, 7.0, mode="Hardware: Legacy Flip"))
    assert watch.update(1.0, None, source, 144) is None
    assert source.reads == 0
    assert watch.update(1.0, "A.exe", source, 144) is True  # guess flipped to exclusive
    assert watch.exclusive is True
    assert watch.update(1.1, "B.exe", source, 144) is True  # new target: forgets, reads now
    assert source.reads == 2


def test_returns_the_guess_only_when_it_changes() -> None:
    watch = DisplayWatch()
    source = Source(frames(200, 7.0, mode="Composed: Flip"))
    assert watch.update(0.0, "Game.exe", source, 144) is False
    assert watch.update(1.0, "Game.exe", source, 144) is None
    source.data = frames(200, 7.0, mode="Hardware: Legacy Copy to front buffer")
    assert watch.update(2.0, "Game.exe", source, 144) is True
    assert watch.present_mode == "Hardware: Legacy Copy to front buffer"
    source.data = frames(200, 7.0)  # no present mode: keeps the last guess
    assert watch.update(3.0, "Game.exe", source, 144) is None
    assert watch.exclusive is True
