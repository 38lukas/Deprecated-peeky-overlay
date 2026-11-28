"""VSync, exclusive fullscreen and lost PresentMon as hint kinds (M9.3, M9.4, M7.1)."""

import random

import pytest

from peeky.notify import (
    FULLSCREEN_MEMES,
    FULLSCREEN_PLAIN,
    PRESENTMON_MEMES,
    PRESENTMON_PLAIN,
    PRIORITY,
    VSYNC_MEMES,
    VSYNC_PLAIN,
    HintSample,
    HintSession,
    hint_text,
)
from peeky.settings import Settings

KINDS = {
    "vsync": ("vsync", VSYNC_PLAIN, VSYNC_MEMES, "hint_vsync"),
    "fullscreen": ("exclusive_fullscreen", FULLSCREEN_PLAIN, FULLSCREEN_MEMES, "hint_fullscreen"),
    "presentmon": ("presentmon_lost", PRESENTMON_PLAIN, PRESENTMON_MEMES, "hint_presentmon"),
}


def _sample(field: str) -> HintSample:
    return HintSample(target="Game.exe", live_fps=144.0, **{field: True})


def test_plain_texts() -> None:
    assert VSYNC_PLAIN == "VSync ist an – FPS sind auf die Hz begrenzt"
    assert FULLSCREEN_PLAIN.startswith("Exklusives Vollbild")
    assert PRESENTMON_PLAIN == "PresentMon läuft nicht mehr – keine FPS"


def test_switches_default_on() -> None:
    settings = Settings()
    assert settings.hint_vsync and settings.hint_fullscreen and settings.hint_presentmon


@pytest.mark.parametrize("kind", list(KINDS))
def test_lasting_state_shows_once_until_it_ends(kind: str) -> None:
    field, plain, _memes, _switch = KINDS[kind]
    session = HintSession()
    settings = Settings()
    sample = _sample(field)
    off = HintSample(target="Game.exe", live_fps=144.0)
    assert session.update(0.0, sample, settings).text == plain
    assert session.update(3.9, sample, settings).text == plain
    assert session.update(4.0, sample, settings).text is None
    assert session.update(120.0, sample, settings).text is None
    session.update(121.0, off, settings)
    assert session.update(160.0, sample, settings).text == plain


@pytest.mark.parametrize("kind", list(KINDS))
def test_lasting_state_shows_again_for_a_new_target(kind: str) -> None:
    field, plain, _memes, _switch = KINDS[kind]
    session = HintSession()
    settings = Settings()
    assert session.update(0.0, _sample(field), settings).text == plain
    other = HintSample(target="Other.exe", live_fps=144.0, **{field: True})
    assert session.update(40.0, other, settings).text == plain


@pytest.mark.parametrize("kind", list(KINDS))
def test_own_switch_and_master_switch(kind: str) -> None:
    field, _plain, _memes, switch = KINDS[kind]
    for settings in (Settings(**{switch: False}), Settings(hints_enabled=False)):
        assert HintSession().update(0.0, _sample(field), settings).text is None


@pytest.mark.parametrize("kind", list(KINDS))
def test_meme_mode_picks_from_the_kind_list(kind: str) -> None:
    field, _plain, memes, _switch = KINDS[kind]
    session = HintSession(rng=random.Random(1))
    assert session.update(0.0, _sample(field), Settings(meme_mode=True)).text in memes
    for _ in range(10):
        assert hint_text(kind, meme=True, rng=random.Random()) in memes


def test_priority_after_the_acute_kinds_before_playtime() -> None:
    assert PRIORITY == (
        "low",
        "temp",
        "throttle",
        "presentmon",
        "fullscreen",
        "vsync",
        "playtime",
    )
    session = HintSession()
    hot = HintSample(
        target="Game.exe", live_fps=144.0, gpu_temp_c=95.0, vsync=True, exclusive_fullscreen=True
    )
    settings = Settings()
    assert session.update(0.0, hot, settings).text == "Die GPU ist bei 95 °C."
    # Temperature cools down for 30 s; next free slot goes to fullscreen, then VSync.
    assert session.update(4.0, hot, settings).text == FULLSCREEN_PLAIN
    assert session.update(8.0, hot, settings).text == VSYNC_PLAIN


def test_vsync_and_fullscreen_show_once_each() -> None:
    session = HintSession()
    both = HintSample(target="Game.exe", live_fps=60.0, vsync=True, exclusive_fullscreen=True)
    settings = Settings()
    assert session.update(0.0, both, settings).text == FULLSCREEN_PLAIN
    assert session.update(4.0, both, settings).text == VSYNC_PLAIN
    assert session.update(8.0, both, settings).text is None
    assert session.update(60.0, both, settings).text is None
