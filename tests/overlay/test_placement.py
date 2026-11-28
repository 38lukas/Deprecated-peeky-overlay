import pytest

from peeky.display import PixelRect
from peeky.overlay.placement import fit_tile_size, free_position_from, tile_position
from peeky.settings import Corner, FreePosition

SCREEN = PixelRect(0, 0, 1920, 1080)
TILE = (280, 300)


@pytest.mark.parametrize(
    ("corner", "expected"),
    [
        (Corner.TOP_LEFT, (24, 24)),
        (Corner.TOP_RIGHT, (1920 - 280 - 24, 24)),
        (Corner.BOTTOM_LEFT, (24, 1080 - 300 - 24)),
        (Corner.BOTTOM_RIGHT, (1920 - 280 - 24, 1080 - 300 - 24)),
    ],
)
def test_corners(corner: Corner, expected: tuple[int, int]) -> None:
    assert tile_position(SCREEN, TILE, corner, 24) == expected


def test_second_monitor_offsets_by_its_origin() -> None:
    right = PixelRect(1920, -200, 2560, 1440)
    assert tile_position(right, TILE, Corner.TOP_LEFT, 10) == (1930, -190)
    assert tile_position(right, TILE, Corner.BOTTOM_RIGHT, 0) == (1920 + 2560 - 280, 940)


def test_huge_offset_is_clamped_to_screen() -> None:
    assert tile_position(SCREEN, TILE, Corner.TOP_LEFT, 5000) == (1640, 780)
    assert tile_position(SCREEN, TILE, Corner.BOTTOM_RIGHT, 5000) == (0, 0)


def test_tile_larger_than_screen_sticks_to_origin() -> None:
    assert tile_position(PixelRect(100, 50, 200, 200), TILE, Corner.BOTTOM_RIGHT, 0) == (100, 50)


def test_wide_bar_is_clamped_inside_the_screen() -> None:
    """A bar wider than the screen keeps the top-left on the screen. No new rule."""
    screen = PixelRect(10, 20, 1920, 1080)
    bar = (4000, 36)
    x, y = tile_position(screen, bar, Corner.TOP_RIGHT, 80)
    assert (x, y) == (screen.x, screen.y + 80)
    assert y + bar[1] <= screen.y + screen.h
    bottom = tile_position(screen, bar, Corner.BOTTOM_RIGHT, 0)
    assert bottom == (screen.x, screen.y + screen.h - bar[1])


def test_free_position_overrides_corner() -> None:
    free = FreePosition(x=0.5, y=1.0)
    assert tile_position(SCREEN, TILE, Corner.TOP_LEFT, 24, free) == (820, 780)
    assert tile_position(SCREEN, TILE, Corner.BOTTOM_RIGHT, 24, FreePosition(x=0, y=0)) == (0, 0)


def test_free_position_from_drag() -> None:
    assert free_position_from(SCREEN, TILE, 820, 390) == FreePosition(x=0.5, y=0.5)
    assert free_position_from(SCREEN, TILE, 1640, 780) == FreePosition(x=1.0, y=1.0)


def test_free_position_from_clamps_off_screen() -> None:
    assert free_position_from(SCREEN, TILE, -100, 5000) == FreePosition(x=0.0, y=1.0)


def test_free_position_from_tile_larger_than_screen() -> None:
    assert free_position_from(PixelRect(0, 0, 100, 100), TILE, 0, 0) == FreePosition(x=0, y=0)


@pytest.mark.parametrize("point", [(0, 0), (123, 456), (1640, 780), (777, 1)])
def test_round_trip(point: tuple[int, int]) -> None:
    screen = PixelRect(-1280, 100, 1920, 1080)
    x, y = screen.x + point[0], screen.y + point[1]
    free = free_position_from(screen, TILE, x, y)
    back = tile_position(screen, TILE, Corner.BOTTOM_RIGHT, 24, free)
    assert abs(back[0] - x) <= 1 and abs(back[1] - y) <= 1


def test_right_edge_stays_right_edge_after_resize() -> None:
    free = free_position_from(SCREEN, TILE, 1640, 100)
    assert tile_position(SCREEN, (560, 300), Corner.TOP_LEFT, 0, free)[0] == 1920 - 560


def test_fitted_wide_bar_stays_fully_on_the_screen() -> None:
    screen = PixelRect(1920, 0, 1920, 1080)
    bar = fit_tile_size(screen, (3200, 40))
    assert bar == (1920, 40)
    for corner in Corner:
        x, y = tile_position(screen, bar, corner, 80)
        assert screen.x <= x and x + bar[0] <= screen.x + screen.w
        assert screen.y <= y and y + bar[1] <= screen.y + screen.h


def test_fit_keeps_a_tile_that_already_fits() -> None:
    assert fit_tile_size(PixelRect(0, 0, 1920, 1080), (280, 300)) == (280, 300)
