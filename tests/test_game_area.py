import pytest

from screen.game_area import GameArea, find_game_area
from tests.conftest import CHROME, FakeScreenshot


def test_finds_game_between_title_bar_and_sidebar():
    shot = FakeScreenshot(width=699, height=1219)
    shot.rect(0, 0, 699, 20, CHROME).rect(669, 0, 699, 1219, CHROME)
    assert find_game_area(shot) == GameArea(left=0, top=20, right=669, bottom=1219)


def test_title_bar_icons_and_sidebar_icons_do_not_move_the_edges():
    shot = FakeScreenshot(width=699, height=1219)
    shot.rect(0, 0, 699, 20, CHROME).rect(669, 0, 699, 1219, CHROME)
    shot.rect(10, 5, 200, 15, (238, 238, 238))       # 標題列上的字
    shot.rect(675, 100, 690, 400, (238, 238, 238))   # 工具列上的圖示
    assert find_game_area(shot) == GameArea(left=0, top=20, right=669, bottom=1219)


def test_dark_game_pixels_are_not_mistaken_for_chrome():
    shot = FakeScreenshot(width=699, height=1219)
    shot.rect(0, 0, 699, 20, CHROME).rect(669, 0, 699, 1219, CHROME)
    shot.rect(0, 1135, 669, 1219, (27, 27, 37))      # 遊戲底部的深色列
    assert find_game_area(shot).bottom == 1219


def test_whole_screenshot_is_game_when_there_is_no_chrome():
    area = find_game_area(FakeScreenshot(width=300, height=500))
    assert area == GameArea(left=0, top=0, right=300, bottom=500)
    assert (area.width, area.height) == (300, 500)


def test_raises_when_screenshot_is_all_chrome():
    with pytest.raises(ValueError):
        find_game_area(FakeScreenshot(fill=CHROME, width=300, height=500))
