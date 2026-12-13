"""背景模式的探險：文字位置是比例，點擊依 scrcpy 畫面大小換成原生像素。"""

from explore import config
from explore.battle_log import BattleLog
from explore.bot import ExploreBot
from screen.window_rect import Point
from tests import explore_frames as frames
from tests.test_fish_background import FakeBackgroundWindow


def test_advance_tap_is_scaled_to_native_frame(clock, tmp_path):
    clock.advance(100)
    window = FakeBackgroundWindow([object(), object()])
    screens = [frames.ADVANCE_LAYER_1, frames.ADVANCE_LAYER_1]
    bot = ExploreBot(
        window, 1, BattleLog(tmp_path / "battles.csv"),
        read_text=lambda screenshot: screens.pop(0),
        save_screenshot=lambda screenshot, path: None,
    )
    bot.step()
    clock.advance(10)
    bot.step()
    # 「前進」在 (0.5, 0.87)，往上移到按鈕中心 0.84
    assert window.taps == [Point(540, round(0.84 * 1920))]


def test_neutral_tap_is_scaled_to_native_frame(clock, tmp_path):
    window = FakeBackgroundWindow([object()])
    bot = ExploreBot(
        window, 1, BattleLog(tmp_path / "battles.csv"),
        read_text=lambda screenshot: frames.lines(("恭喜獲得", 0.5, 0.3)),
        save_screenshot=lambda screenshot, path: None,
    )
    bot.step()
    x, y = config.NEUTRAL_TAP
    assert window.taps == [Point(round(x * 1080), round(y * 1920))]
