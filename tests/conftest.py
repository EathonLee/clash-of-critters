"""測試共用的假物件：假截圖、假視窗、假時鐘。"""

import time

import pytest

from fish import config
from screen.window import PATCH_RADIUS
from screen.window_rect import Point, WindowRect

WIDTH, HEIGHT = 465, 809   # 跟實際 .env 量出來的視窗一樣大

SKY = (135, 206, 235)
GRAY = (100, 100, 100)
DARK = (40, 40, 40)
CHROME = (40, 40, 40)      # BlueStacks 標題列／工具列的底色
GREEN = (50, 200, 60)
PURPLE = (200, 50, 200)
YELLOW = (250, 200, 50)
RED = (230, 30, 30)


class FakeScreenshot:
    """模仿 mss 截圖：width + BGRA raw bytes。"""

    def __init__(self, fill=SKY, width=WIDTH, height=HEIGHT):
        self.width = width
        self.height = height
        red, green, blue = fill
        self.raw = bytearray(bytes([blue, green, red, 255]) * (width * height))

    def put(self, x, y, color):
        red, green, blue = color
        start = (y * self.width + x) * 4
        self.raw[start] = blue
        self.raw[start + 1] = green
        self.raw[start + 2] = red
        return self

    def patch(self, center: Point, color, radius=PATCH_RADIUS):
        for y in range(center.y - radius, center.y + radius + 1):
            for x in range(center.x - radius, center.x + radius + 1):
                self.put(x, y, color)
        return self

    def hspan(self, left, right, y, color):
        for x in range(left, right + 1):
            self.put(x, y, color)
        return self

    def rect(self, left, top, right, bottom, color):
        """塗滿一塊（right／bottom 不含）。"""
        red, green, blue = color
        row = bytes([blue, green, red, 255]) * (right - left)
        for y in range(top, bottom):
            start = (y * self.width + left) * 4
            self.raw[start:start + len(row)] = row
        return self

    def with_chrome(self, title_bar=36, sidebar=30):
        """畫上 BlueStacks 外框：上面的標題列、右邊的工具列（預設 465x809 剛好留下 435x773 的 9:16 畫面）。"""
        self.rect(0, 0, self.width, title_bar, CHROME)
        return self.rect(self.width - sidebar, 0, self.width, self.height, CHROME)

    # 方便組合各種遊戲畫面
    def with_dark_sky(self):
        return self.patch(config.TOP_SKY, DARK)

    def with_claim_button(self):
        return self.patch(config.CLAIM_SAMPLE, GREEN)

    def with_bite(self):
        return self.patch(config.BITE_BOX, PURPLE)

    def with_cast_button(self):
        return self.patch(config.BUTTON_COLOR_SAMPLE, GREEN)

    def with_yellow_band(self, left, right):
        return self.hspan(left, right, config.QTE_BAR_Y, YELLOW)

    def with_marker(self, left, right):
        return self.hspan(left, right, config.QTE_BAR_Y, RED)


class FakeWindow:
    """記錄 tap 過哪些點，grab 依序吐出事先準備好的截圖。"""

    def __init__(self, frames=()):
        self.rect = WindowRect(516, 51, 981, 860)
        self.frames = list(frames)
        self.taps: list[Point] = []

    @property
    def size(self):
        return self.rect.width, self.rect.height

    def grab(self):
        return self.frames.pop(0)

    def tap(self, point):
        self.taps.append(point)

    def screen_position(self, point):
        return self.rect.left + point.x, self.rect.top + point.y

    def stop(self):
        pass


class FakeClock:
    """time.time() 只有在 sleep / advance 時才前進，讓測試可以精準控制時間。"""

    def __init__(self, start=1000.0):
        self.now = start
        self.sleeps: list[float] = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(time, "time", fake.time)
    monkeypatch.setattr(time, "sleep", fake.sleep)
    return fake


@pytest.fixture
def window():
    return FakeWindow()
