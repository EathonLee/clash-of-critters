"""背景模式的探險：文字位置是比例，點擊依 scrcpy 畫面大小換成原生像素。"""

import numpy
import pytest

from explore import config
from explore.battle_log import BattleLog
from explore.bot import ExploreBot
from explore.screens import ScreenKind, classify
from screen.scrcpy_window import Frame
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


def reward_frame(width=1080, height=1920, *, button=True, critters=True):
    pixels = numpy.zeros((height, width, 3), dtype=numpy.uint8)
    if button:
        pixels[round(0.86 * height):round(0.92 * height), round(0.05 * width):round(0.95 * width)] = (42, 209, 131)
    if critters:
        for x, y in [(0.5, 0.14), (0.22, 0.34), (0.78, 0.34), (0.28, 0.61), (0.72, 0.61)]:
            top, bottom = round((y - 0.07) * height), round((y + 0.07) * height)
            left, right = round((x - 0.12) * width), round((x + 0.12) * width)
            pixels[top:bottom, left:right] = (225, 110, 120)
    return Frame(pixels)


REWARD_TEXT = frames.lines(("4,213", 0.19, 0.04), ("Derpy", 0.66, 0.57), ("Confirm", 0.50, 0.89))


@pytest.mark.parametrize("size", [(1080, 1920), (720, 1280)])
def test_five_critter_reward_taps_confirm_then_waits_for_lobby(clock, tmp_path, size):
    window = FakeBackgroundWindow([reward_frame(*size), object()], size=size)
    texts = [REWARD_TEXT, frames.LOBBY]
    bot = ExploreBot(window, 1, BattleLog(tmp_path / "battles.csv"), read_text=lambda _: texts.pop(0))
    bot.lobby_since = clock.time() - 10
    assert bot.step()
    assert bot.previous_kind is ScreenKind.REWARD
    assert bot.step()
    assert window.taps == [Point(round(size[0] * 0.5), round(size[1] * 0.89))]
    assert bot.runs_done == 0 and bot.bag_count == 0


def test_confirm_requires_critter_rewards_and_wide_green_button():
    assert classify(REWARD_TEXT).tap is None
    assert classify(REWARD_TEXT, reward_frame(critters=False)).tap is None
    assert classify(REWARD_TEXT, reward_frame(button=False)).tap is None
    assert classify(REWARD_TEXT + frames.lines(("Spend 500", 0.5, 0.6)), reward_frame()).tap is None
    assert classify([REWARD_TEXT[-1]], reward_frame()).tap is None


def test_unrecognized_confirm_blocks_background_lobby_and_treasure_taps():
    dialog = frames.lines(("Confirm", 0.5, 0.67), ("500", 0.5, 0.58))
    assert classify(dialog, reward_frame()).tap is None
    assert classify(frames.LOBBY + dialog, reward_frame()).tap is None


def reward_page(progress):
    return frames.lines(("4,269", 0.19, 0.04), (progress, 0.51, 0.854), ("Open Another", 0.50, 0.894))


def test_open_another_taps_once_per_page_then_confirms(clock, tmp_path):
    frame = reward_frame()
    texts = [
        reward_page("5/15"), [], reward_page("5 / 15"), reward_page("10/15"),
        REWARD_TEXT, REWARD_TEXT, frames.LOBBY,
    ]
    window = FakeBackgroundWindow([frame] * len(texts))
    bot = ExploreBot(window, 1, BattleLog(tmp_path / "battles.csv"), read_text=lambda _: texts.pop(0))
    for taps in (1, 1, 1, 2, 3, 3, 3):
        assert bot.step()
        assert len(window.taps) == taps
    assert window.taps == [Point(540, 1716), Point(540, 1716), Point(540, 1709)]
    assert bot.runs_done == 0 and bot.bag_count == 0


def test_stalled_reward_page_times_out_without_tapping_again(clock, tmp_path, capsys):
    frame = reward_frame()
    window = FakeBackgroundWindow([frame, frame])
    saved = []
    bot = ExploreBot(
        window, 1, BattleLog(tmp_path / "battles.csv"),
        read_text=lambda _: reward_page("5/10"),
        save_screenshot=lambda _, path: saved.append(path),
    )
    assert bot.step()
    clock.advance(config.STUCK_SECONDS)
    assert not bot.step()
    assert len(saved) == 1 and len(window.taps) == 1
    assert "扭蛋 5/10 畫面沒有變化" in capsys.readouterr().out


def test_open_another_needs_unfinished_progress_and_reward_layout():
    frame = reward_frame()
    page = reward_page("5/10")
    assert classify(page, frame).kind is ScreenKind.REWARD
    assert classify(page, reward_frame(critters=False)).tap is None
    assert classify(page, reward_frame(button=False)).tap is None
    assert classify(page + frames.lines(("Buy 10", 0.5, 0.6)), frame).tap is None
    for progress in ("", "0/10", "10/10", "15/10", "500"):
        assert classify(reward_page(progress) + frames.LOBBY, frame).tap is None
    misplaced = reward_page("") + frames.lines(("5/10", 0.1, 0.4))
    assert classify(misplaced, frame).tap is None
