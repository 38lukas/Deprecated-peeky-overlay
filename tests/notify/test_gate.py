from peeky.notify.gate import COOLDOWN_S, VISIBLE_S, HintGate


def test_constants_match_the_plan() -> None:
    assert VISIBLE_S == 4
    assert COOLDOWN_S == 30


def test_bubble_stays_four_seconds_and_the_same_kind_waits_thirty() -> None:
    gate = HintGate()
    assert gate.consider(0, ["low"]) == "low"
    assert gate.consider(2, []) == "low"  # condition gone: the bubble still finishes
    assert gate.consider(3.9, ["temp"]) == "low"  # nothing else starts while it is up
    assert gate.consider(4, ["low"]) is None  # expired, and low is still cooling down
    assert gate.consider(4, ["temp"]) == "temp"
    assert gate.consider(8, ["low", "temp"]) is None
    assert gate.consider(29.9, ["low"]) is None
    assert gate.consider(30, ["low"]) == "low"  # 30 s after it appeared, not after it was noticed


def test_playtime_shows_once_per_target_not_every_thirty_seconds() -> None:
    gate = HintGate()
    assert gate.consider(0, ["playtime"], target="Game.exe") == "playtime"
    assert gate.consider(1, ["low"], target="Game.exe") == "playtime"
    assert gate.consider(4, ["playtime"], target="Game.exe") is None
    assert gate.consider(40, ["playtime"], target="Game.exe") is None
    assert gate.consider(40, ["playtime"], target="Other.exe") == "playtime"


def test_a_disabled_kind_is_taken_down() -> None:
    gate = HintGate()
    assert gate.consider(0, ["low"], enabled={"low", "temp"}) == "low"
    assert gate.consider(1, ["temp"], enabled={"temp"}) == "temp"
