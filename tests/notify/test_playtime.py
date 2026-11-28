from peeky.notify.session import HintSample, HintSession
from peeky.settings import Settings


def _game(name: str = "Game.exe") -> HintSample:
    return HintSample(target=name)


def test_playtime_hints_once_when_the_limit_is_reached() -> None:
    settings = Settings(hint_playtime=True, playtime_minutes=15)
    session = HintSession()
    game = _game()
    assert session.update(0, game, settings).text is None
    assert session.update(15 * 60 - 0.1, game, settings).text is None
    view = session.update(15 * 60, game, settings)
    assert view.text == "Du spielst seit 15 Minuten."
    assert session.update(15 * 60 + 3, game, settings).text == view.text
    assert session.update(15 * 60 + 4, game, settings).text is None
    # Still over the limit, same target: not again.
    assert session.update(15 * 60 + 100, game, settings).text is None


def test_playtime_clock_resets_when_the_target_changes() -> None:
    settings = Settings(hint_playtime=True, playtime_minutes=15)
    session = HintSession()
    game = _game()
    session.update(0, game, settings)
    session.update(14 * 60, game, settings)
    session.update(14 * 60, HintSample(target=None), settings)
    session.update(14 * 60, game, settings)  # clock starts over
    assert session.update(14 * 60 + 10, game, settings).text is None
    text = session.update(14 * 60 + 15 * 60, game, settings).text
    assert text == "Du spielst seit 15 Minuten."


def test_playtime_stays_quiet_when_its_switch_or_the_master_is_off() -> None:
    game = _game()
    for settings in (
        Settings(hint_playtime=False, playtime_minutes=15),
        Settings(hints_enabled=False, hint_playtime=True, playtime_minutes=15),
    ):
        session = HintSession()
        session.update(0, game, settings)
        assert session.update(15 * 60, game, settings).text is None


def test_two_hours_uses_the_hour_sentence() -> None:
    settings = Settings(hint_playtime=True, playtime_minutes=120)
    session = HintSession()
    game = _game()
    session.update(0, game, settings)
    assert session.update(120 * 60, game, settings).text == "Du spielst seit 2 Stunden."


def test_both_hot_names_the_gpu_and_the_master_switch_hides_the_bubble() -> None:
    session = HintSession()
    sample = HintSample(gpu_temp_c=90, cpu_temp_c=100)
    view = session.update(0, sample, Settings())
    assert view.text == "Die GPU ist bei 90 °C."
    assert session.update(1, sample, Settings(hints_enabled=False)).text is None
    # Cooldown started when the bubble appeared, so it does not come straight back.
    assert session.update(2, sample, Settings()).text is None
    assert session.update(30, sample, Settings()).text == "Die GPU ist bei 90 °C."
