"""背景模式的釣魚：1080x1920 原生座標，取色和點擊都不換算。"""

import numpy
import pytest

from fish import config
from fish.bot import FishingBot, check_window
from fish.coordinates import scale_reference_point, tap_reference
from fish.profiles import BACKGROUND, DESKTOP
from fish.qte import QteTracker, Span, scan_qte_bar
from screen.scrcpy_window import Frame
from screen.window import PATCH_RADIUS
from screen.window_rect import Point
from tests.conftest import DARK, GREEN, PURPLE, RED, SKY, YELLOW


class FakeBackgroundWindow:
    def __init__(self, frames=(), size=(1080, 1920)):
        self.size = size
        self.frames = list(frames)
        self.taps = []

    def grab(self):
        return self.frames.pop(0)

    def tap(self, point):
        self.taps.append(point)

    def screen_position(self, point):
        return point.x, point.y

    def stop(self):
        pass


class FakeFrame:
    """1080x1920 的 scrcpy 畫面，顏色以 RGB 指定。"""

    def __init__(self, fill=SKY):
        self.bgr = numpy.empty((1920, 1080, 3), dtype=numpy.uint8)
        self.bgr[:, :] = fill[::-1]

    def patch(self, center, color):
        r = PATCH_RADIUS
        self.bgr[center.y - r:center.y + r + 1, center.x - r:center.x + r + 1] = color[::-1]
        return self

    def hspan(self, left, right, color):
        self.bgr[BACKGROUND.qte_bar_y, left:right + 1] = color[::-1]
        return self

    def frame(self):
        return Frame(self.bgr)


def test_background_profile_values_unchanged():
    """守住從 clash-of-crittersfishing 實機校準的數值；要改請連這裡一起改。"""
    assert BACKGROUND.reference == (1080, 1920)
    assert BACKGROUND.button == (500, 1590)
    assert BACKGROUND.button_color_sample == (450, 1490)
    assert BACKGROUND.bite_box == (302, 1199)
    assert BACKGROUND.top_sky == (50, 160)
    assert BACKGROUND.claim_sample == (697, 1728)
    assert BACKGROUND.claim_tap == (504, 1728)
    assert BACKGROUND.reward_dismiss == (500, 1638)
    assert (BACKGROUND.qte_bar_y, BACKGROUND.qte_bar_left, BACKGROUND.qte_bar_right) == (1310, 255, 778)
    assert (BACKGROUND.min_band_width, BACKGROUND.covered_tolerance, BACKGROUND.max_lead_pixels) == (28, 35, 35)
    assert BACKGROUND.lead_seconds == 0.06


def test_desktop_profile_matches_config():
    assert DESKTOP.reference == (465, 809)
    assert DESKTOP.button == config.BUTTON
    assert DESKTOP.min_band_width == config.MIN_BAND_WIDTH


def test_background_points_are_not_scaled():
    assert scale_reference_point(Point(500, 1590), (1080, 1920), BACKGROUND.reference) == Point(500, 1590)


def test_background_points_follow_a_different_emulator_resolution():
    # 模擬器若改成 720x1280，依比例換算
    assert scale_reference_point(Point(540, 1920), (720, 1280), BACKGROUND.reference) == Point(360, 1280)


def test_tap_reference_uses_window_size():
    window = FakeBackgroundWindow()
    tap_reference(window, BACKGROUND.button, BACKGROUND)
    assert window.taps == [Point(500, 1590)]


def make_bot(*frames):
    window = FakeBackgroundWindow([f.frame() for f in frames])
    return FishingBot(window, max_casts=1000, profile=BACKGROUND), window


def test_cast_reel_and_settlements_use_native_points(clock):
    bot, window = make_bot(
        FakeFrame().patch(BACKGROUND.button_color_sample, GREEN),
        FakeFrame().patch(BACKGROUND.bite_box, PURPLE),
        FakeFrame().patch(BACKGROUND.top_sky, DARK).patch(BACKGROUND.claim_sample, GREEN),
        FakeFrame().patch(BACKGROUND.top_sky, DARK),
    )
    for _ in range(4):
        assert bot.step() is True
    assert window.taps == [BACKGROUND.button, BACKGROUND.button, BACKGROUND.claim_tap, BACKGROUND.reward_dismiss]


def test_desktop_points_on_background_frame_would_miss(clock):
    # 防呆：桌面座標拿去 1080x1920 畫面找不到綠色按鈕
    bot, window = make_bot(FakeFrame().patch(BACKGROUND.button_color_sample, GREEN))
    bot.profile = DESKTOP
    bot.step()
    assert window.taps == []


def test_qte_scan_in_native_pixels():
    frame = FakeFrame().hspan(400, 440, YELLOW).hspan(500, 509, RED).frame()
    result = scan_qte_bar(frame, BACKGROUND)
    assert result.yellow_band == Span(400, 440)
    assert result.marker == Span(500, 509)


def test_qte_narrow_band_uses_background_threshold():
    # 20 像素在桌面算黃區（>=12），在背景要 >=28 才算
    frame = FakeFrame().hspan(400, 419, YELLOW).frame()
    assert scan_qte_bar(frame, BACKGROUND).yellow_band is None


def test_qte_hit_taps_native_button(clock, capsys):
    window = FakeBackgroundWindow()
    tracker = QteTracker(window, lambda message: None, BACKGROUND)
    tracker.handle(FakeFrame().hspan(400, 440, YELLOW).hspan(415, 420, RED).frame())
    assert window.taps == [BACKGROUND.button]


@pytest.mark.parametrize("delta, expected_lead", [(100, 35), (-100, -35)])
def test_background_prediction_clamps_to_background_limit(clock, delta, expected_lead):
    tracker = QteTracker(FakeBackgroundWindow(), lambda message: None, BACKGROUND)
    tracker.predict_marker_center(500)
    clock.advance(0.05)
    assert tracker.predict_marker_center(500 + delta) == 500 + delta + expected_lead


def test_check_window_prints_native_positions_without_tapping(capsys):
    window = FakeBackgroundWindow([FakeFrame().patch(BACKGROUND.button_color_sample, GREEN).frame()])
    check_window(window, BACKGROUND)
    out = capsys.readouterr().out
    assert "模式: 背景  截圖像素: 1080 x 1920" in out
    assert "偵測到綠色按鈕: True" in out
    assert "按鈕點擊座標: (500, 1590)" in out
    assert window.taps == []
