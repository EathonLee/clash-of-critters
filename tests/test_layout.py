import pytest

from fish import config
from fish.layout import Layout
from fish.qte import scan_qte_bar
from screen.game_area import GameArea, find_game_area
from screen.window_rect import Point
from tests.conftest import RED, YELLOW, FakeScreenshot


def test_reference_window_gives_config_values_unchanged():
    area = find_game_area(FakeScreenshot().with_chrome())
    assert Layout.for_game_area(area) == Layout.reference()


def test_larger_window_scales_from_game_top_left():
    # 實測：699 x 1219 的視窗，遊戲畫面 669 寬、上面 20 是標題列，按鈕在 (331, 1007) 附近
    layout = Layout.for_game_area(GameArea(left=0, top=20, right=669, bottom=1219))
    assert layout.button == Point(331, 1007)
    assert layout.qte_bar_y == 20 + round((config.QTE_BAR_Y - config.REFERENCE_GAME_TOP) * 669 / 435)
    assert layout.min_band_width == 18
    assert layout.covered_tolerance == 23
    assert layout.max_lead_pixels == pytest.approx(config.MAX_LEAD_PIXELS * 669 / 435)


def test_game_area_offset_moves_every_point():
    base = Layout.for_game_area(GameArea(left=0, top=28, right=435, bottom=809))
    moved = Layout.for_game_area(GameArea(left=7, top=33, right=442, bottom=814))
    assert moved.button == Point(base.button.x + 7, base.button.y + 5)
    assert moved.qte_bar_left == base.qte_bar_left + 7
    assert moved.min_band_width == base.min_band_width


def test_smaller_window_keeps_lengths_at_least_one_pixel():
    layout = Layout.for_game_area(GameArea(left=0, top=2, right=20, bottom=40))
    assert layout.min_band_width >= 1 and layout.covered_tolerance >= 1


def test_scan_qte_bar_reads_the_scaled_row_and_width_threshold():
    layout = Layout.for_game_area(GameArea(left=0, top=20, right=669, bottom=1219))
    shot = FakeScreenshot(width=699, height=1219)
    shot.hspan(300, 300 + layout.min_band_width - 1, layout.qte_bar_y, YELLOW)
    shot.hspan(400, 410, layout.qte_bar_y, RED)
    frame = scan_qte_bar(shot, layout)
    assert (frame.yellow_band.left, frame.yellow_band.right) == (300, 300 + layout.min_band_width - 1)
    assert (frame.marker.left, frame.marker.right) == (400, 410)

    too_narrow = FakeScreenshot(width=699, height=1219)
    too_narrow.hspan(300, 300 + layout.min_band_width - 2, layout.qte_bar_y, YELLOW)
    assert scan_qte_bar(too_narrow, layout).yellow_band is None
