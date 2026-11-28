import random

import pytest

from peeky.notify.texts import (
    LOW_MEMES,
    LOW_PLAIN,
    PLAYTIME_MEMES,
    TEMP_MEMES,
    THROTTLE_MEMES,
    THROTTLE_PLAIN,
    hint_text,
)


class _Exploding(random.Random):
    def choice(self, seq: object) -> str:
        raise AssertionError("meme mode is off")


def test_meme_off_is_the_fixed_german_sentence() -> None:
    rng = _Exploding()
    assert hint_text("low", meme=False, rng=rng) == LOW_PLAIN
    assert hint_text("low", meme=False, rng=rng) == "Die 1%-Low liegt unter der Hälfte der FPS."
    assert hint_text("throttle", meme=False, rng=rng) == THROTTLE_PLAIN
    assert (
        hint_text("temp", meme=False, rng=rng, temp_c=83.2, temp_is_gpu=True)
        == "Die GPU ist bei 83 °C."
    )
    assert (
        hint_text("temp", meme=False, rng=rng, temp_c=90.6, temp_is_gpu=False)
        == "Die CPU ist bei 91 °C."
    )
    assert hint_text("temp", meme=False, rng=rng, temp_c=None, temp_is_gpu=True) == (
        "Die GPU ist bei — °C."
    )


@pytest.mark.parametrize(
    ("minutes", "sentence"),
    [
        (60, "Du spielst seit 1 Stunde."),
        (120, "Du spielst seit 2 Stunden."),
        (180, "Du spielst seit 3 Stunden."),
        (15, "Du spielst seit 15 Minuten."),
        (90, "Du spielst seit 90 Minuten."),
    ],
)
def test_playtime_plain_uses_hours_only_when_whole(minutes: int, sentence: str) -> None:
    assert hint_text("playtime", meme=False, rng=_Exploding(), playtime_minutes=minutes) == sentence


def test_example_sentences_are_in_the_lists() -> None:
    assert "fps fell off 💀" in LOW_MEMES
    assert "1% lows are mid" in LOW_MEMES
    assert "peeky saw that frame drop 👀" in LOW_MEMES
    assert "GPU is cooking fr" in TEMP_MEMES
    assert "touch grass?" in PLAYTIME_MEMES
    assert THROTTLE_MEMES  # one line, same tone, fixed in the list


def test_meme_on_picks_only_from_that_kinds_list() -> None:
    rng = random.Random(0)
    lists = {
        "low": LOW_MEMES,
        "temp": TEMP_MEMES,
        "throttle": THROTTLE_MEMES,
        "playtime": PLAYTIME_MEMES,
    }
    for kind, lines in lists.items():
        for _ in range(20):
            assert hint_text(kind, meme=True, rng=rng) in lines
