import pytest

from fishing_bot.colors import is_dark, is_green, is_purple, is_red, is_yellow


@pytest.mark.parametrize(
    "predicate, color, expected",
    [
        (is_green, (50, 200, 60), True),
        (is_green, (50, 150, 60), False),     # green 要 > 150
        (is_green, (120, 160, 60), False),    # green 要比 red 多 50 以上
        (is_green, (50, 160, 120), False),    # green 要比 blue 多 50 以上
        (is_purple, (200, 50, 200), True),
        (is_purple, (200, 120, 200), False),  # green 要 < 120
        (is_purple, (150, 50, 200), False),   # red 要 > 150
        (is_yellow, (250, 200, 50), True),
        (is_yellow, (200, 200, 50), False),   # red 要 > 200
        (is_yellow, (250, 130, 50), False),   # green 要 > 130
        (is_yellow, (250, 200, 120), False),  # blue 要 < 120
        (is_yellow, (250, 170, 115), False),  # green 要比 blue 多 60 以上
        (is_red, (230, 30, 30), True),
        (is_red, (180, 30, 30), False),       # red 要 > 180
        (is_red, (230, 100, 30), False),      # green 要 < 100
        (is_dark, (40, 40, 40), True),
        (is_dark, (89, 89, 89), True),
        (is_dark, (90, 40, 40), False),       # 三色都要 < 90
    ],
)
def test_color_predicates(predicate, color, expected):
    assert predicate(*color) is expected
