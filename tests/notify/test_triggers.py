from peeky.notify.triggers import ThrottleTracker, low_triggered, temperature_hit


def test_low_needs_both_numbers_and_a_live_fps() -> None:
    assert low_triggered(40, 100, 80) is True
    assert low_triggered(50, 100, 80) is False  # exactly half does not fire
    assert low_triggered(49.9, 100, 80) is True
    assert low_triggered(40, 100, None) is False  # no frame for over a second
    assert low_triggered(None, 100, 80) is False
    assert low_triggered(40, None, 80) is False
    assert low_triggered(40, 100, float("nan")) is False
    assert low_triggered(float("nan"), 100, 80) is False


def test_temperature_is_inclusive_and_gpu_wins_when_both_are_hot() -> None:
    assert temperature_hit(83, 70, 83, 90) == ("gpu", 83)
    assert temperature_hit(82.9, 90, 83, 90) == ("cpu", 90)
    assert temperature_hit(90, 95, 83, 90) == ("gpu", 90)  # both: the text names the GPU
    assert temperature_hit(None, 90, 83, 90) == ("cpu", 90)
    assert temperature_hit(83, None, 83, 90) == ("gpu", 83)
    assert temperature_hit(None, None, 83, 90) is None
    assert temperature_hit(None, 89.9, 83, 90) is None
    assert temperature_hit(float("nan"), 100, 83, 90) == ("cpu", 100)


def test_throttling_needs_all_three_and_respects_the_boundaries() -> None:
    tracker = ThrottleTracker()
    tracker.set_target("Game.exe")
    # The reading that sets the maximum does not trigger, even if load and temp are high.
    assert tracker.triggered(99, 100, 2100, 83) is False
    assert tracker.max_mhz == 2100

    assert tracker.triggered(90, 83, 1000, 83) is False  # load of 90 does not count
    assert tracker.triggered(90.1, 82.9, 1000, 83) is False  # temperature under the limit
    assert tracker.triggered(90.1, 83, 1890, 83) is False  # exactly 90 % of 2100
    assert tracker.triggered(90.1, 83, 1889, 83) is True  # under 90 %, limit inclusive

    assert tracker.triggered(99, 90, None, 83) is False  # missing clock
    assert tracker.max_mhz == 2100
    assert tracker.triggered(None, 90, 1000, 83) is False
    assert tracker.triggered(99, None, 1000, 83) is False


def test_a_new_maximum_does_not_trigger_and_a_target_change_resets_it() -> None:
    tracker = ThrottleTracker()
    tracker.set_target("Game.exe")
    assert tracker.triggered(99, 100, 2000, 83) is False
    assert tracker.triggered(99, 100, 2500, 83) is False  # new maximum
    assert tracker.max_mhz == 2500
    assert tracker.triggered(99, 100, 2000, 83) is True  # 2000 < 90 % of 2500

    tracker.set_target("Other.exe")
    assert tracker.max_mhz is None
    assert tracker.triggered(99, 100, 1000, 83) is False  # sets the new maximum
    assert tracker.max_mhz == 1000

    tracker.set_target(None)
    assert tracker.max_mhz is None
    assert tracker.triggered(99, 100, 500, 83) is False
    assert tracker.max_mhz is None  # no target: the clock is not remembered

    tracker.set_target("Other.exe")
    assert tracker.triggered(99, 100, 800, 83) is False
    tracker.set_target("Other.exe")
    assert tracker.max_mhz == 800  # same name does not reset
