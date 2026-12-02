import pyautogui

from screen.window import PATCH_RADIUS, Window, average_color_of_patch, configure_pyautogui, pixel_at
from screen.window_rect import Point, WindowRect
from tests.conftest import FakeScreenshot


def test_patch_radius_unchanged():
    assert PATCH_RADIUS == 3


def test_pixel_at_reads_bgra_order():
    shot = FakeScreenshot(fill=(0, 0, 0), width=10, height=10).put(3, 2, (10, 20, 30))
    assert pixel_at(shot, 3, 2) == (10, 20, 30)
    assert pixel_at(shot, 2, 3) == (0, 0, 0)


def test_average_color_of_patch_averages_7x7_with_integer_division():
    shot = FakeScreenshot(fill=(0, 0, 0), width=20, height=20)
    shot.patch(Point(10, 10), (100, 50, 7))          # 7x7 = 49 個像素
    shot.put(10, 10, (0, 0, 0))                       # 挖掉中間一個
    expected = (100 * 48 // 49, 50 * 48 // 49, 7 * 48 // 49)
    assert average_color_of_patch(shot, Point(10, 10)) == expected


def test_average_color_ignores_pixels_outside_patch():
    shot = FakeScreenshot(fill=(0, 0, 0), width=20, height=20)
    shot.put(10 + 4, 10, (255, 255, 255))             # 半徑 3 之外
    assert average_color_of_patch(shot, Point(10, 10)) == (0, 0, 0)


class RecordingCapturer:
    def __init__(self):
        self.regions = []

    def grab(self, region):
        self.regions.append(region)
        return "shot"


def test_window_grab_uses_rect_as_region():
    capturer = RecordingCapturer()
    window = Window(WindowRect(516, 51, 981, 860), capturer)
    assert window.grab() == "shot"
    assert capturer.regions == [{"left": 516, "top": 51, "width": 465, "height": 809}]


def test_window_tap_offsets_by_rect(monkeypatch):
    clicks = []
    monkeypatch.setattr(pyautogui, "click", lambda x, y: clicks.append((x, y)))
    window = Window(WindowRect(516, 51, 981, 860), RecordingCapturer())
    window.tap(Point(215, 670))
    assert clicks == [(516 + 215, 51 + 670)]


def test_configure_pyautogui(monkeypatch):
    monkeypatch.setattr(pyautogui, "FAILSAFE", False)
    monkeypatch.setattr(pyautogui, "PAUSE", 0.1)
    configure_pyautogui()
    assert pyautogui.FAILSAFE is True
    assert pyautogui.PAUSE == 0
