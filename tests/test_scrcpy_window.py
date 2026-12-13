"""背景模式的視窗：不連真的模擬器，用假的 scrcpy client 測。"""

from types import SimpleNamespace

import numpy
import pytest

from screen import scrcpy_window
from screen.scrcpy_window import Frame, ScrcpyWindow
from screen.window import average_color_of_patch, pixel_at
from screen.window_rect import Point

FAKE_SCRCPY = SimpleNamespace(ACTION_DOWN=0, ACTION_UP=1)


class FakeControl:
    def __init__(self):
        self.touches = []

    def touch(self, x, y, action):
        self.touches.append((x, y, action))


class FakeClient:
    def __init__(self):
        self.alive = True
        self.control = FakeControl()
        self.stopped = False

    def stop(self):
        self.alive = False
        self.stopped = True


def connected_window(frame=None):
    """已連上、收到一幀的 ScrcpyWindow。"""
    window = ScrcpyWindow()
    window._client = FakeClient()
    window._scrcpy = FAKE_SCRCPY
    window._receive_frame(frame if frame is not None else numpy.zeros((1920, 1080, 3), dtype=numpy.uint8))
    return window


# ---------- Frame ----------
def test_frame_looks_like_mss_screenshot_in_bgra():
    bgr = numpy.zeros((4, 3, 3), dtype=numpy.uint8)
    bgr[2, 1] = (30, 20, 10)            # B, G, R
    frame = Frame(bgr)
    assert (frame.width, frame.height) == (3, 4)
    assert len(frame.raw) == 4 * 3 * 4
    start = (2 * 3 + 1) * 4
    assert tuple(frame.raw[start:start + 4]) == (30, 20, 10, 255)
    assert pixel_at(frame, 1, 2) == (10, 20, 30)   # 小圖不縮放，回傳 RGB


def test_frame_converts_only_once():
    frame = Frame(numpy.zeros((2, 2, 3), dtype=numpy.uint8))
    assert frame.raw is frame.raw


def test_native_reference_reads_native_pixels_without_scaling():
    bgr = numpy.zeros((1920, 1080, 3), dtype=numpy.uint8)
    bgr[1480:1500, 440:460] = (30, 220, 60)
    frame = Frame(bgr)
    assert average_color_of_patch(frame, Point(450, 1490), (1080, 1920)) == (60, 220, 30)


def test_pixel_at_clamps_to_last_pixel():
    bgr = numpy.zeros((1920, 1080, 3), dtype=numpy.uint8)
    bgr[1919, 1079] = (1, 2, 3)
    assert pixel_at(Frame(bgr), 1080, 1920, (1080, 1920)) == (3, 2, 1)


# ---------- ScrcpyWindow ----------
def test_grab_returns_latest_frame_and_size():
    window = connected_window()
    newer = numpy.full((1920, 1080, 3), 7, dtype=numpy.uint8)
    window._receive_frame(newer)
    window._receive_frame(None)          # 沒有新畫面的佔位，不能蓋掉
    assert window.grab().bgr is newer
    assert window.size == (1080, 1920)


def test_tap_sends_down_then_up_in_native_pixels(monkeypatch):
    sleeps = []
    monkeypatch.setattr(scrcpy_window.time, "sleep", sleeps.append)
    window = connected_window()
    window.tap(Point(500, 1590))
    assert window._client.control.touches == [(500, 1590, 0), (500, 1590, 1)]
    assert sleeps == [scrcpy_window.TAP_HOLD_SECONDS]


def test_screen_position_is_native():
    assert connected_window().screen_position(Point(500, 1590)) == (500, 1590)


def test_on_frame_listener_errors_do_not_propagate(capsys):
    def broken(frame):
        raise ValueError("boom")

    window = ScrcpyWindow(on_frame=broken)
    window._receive_frame(numpy.zeros((2, 2, 3), dtype=numpy.uint8))
    assert "boom" in capsys.readouterr().out
    assert window._first_frame.is_set()


class ReconnectingWindow(ScrcpyWindow):
    """_connect 依序成功或失敗，不碰 adb。"""

    def __init__(self, outcomes):
        super().__init__()
        self.outcomes = list(outcomes)
        self.connects = 0

    def _connect(self):
        self.connects += 1
        if not self.outcomes.pop(0):
            raise OSError("adb 不見了")
        self._client = FakeClient()
        self._scrcpy = FAKE_SCRCPY
        self._receive_frame(numpy.full((1920, 1080, 3), self.connects, dtype=numpy.uint8))


def test_grab_reconnects_when_stream_died(monkeypatch, capsys):
    monkeypatch.setattr(scrcpy_window.time, "sleep", lambda seconds: None)
    window = ReconnectingWindow([True, False, True])
    window.start()
    old_client = window._client
    old_client.alive = False             # 串流執行緒掛了
    frame = window.grab()
    assert old_client.stopped
    assert window.connects == 3
    assert frame.bgr[0, 0, 0] == 3       # 拿到的是重連後的新畫面
    assert "第 2 次重連" in capsys.readouterr().out


def test_grab_gives_up_after_too_many_failures(monkeypatch):
    monkeypatch.setattr(scrcpy_window.time, "sleep", lambda seconds: None)
    window = ReconnectingWindow([True] + [False] * scrcpy_window.RECONNECT_ATTEMPTS)
    window.start()
    window._client.alive = False
    with pytest.raises(RuntimeError, match="重連"):
        window.grab()


def test_stop_is_safe_to_call_twice():
    window = connected_window()
    client = window._client
    window.stop()
    window.stop()
    assert client.stopped and window._client is None
