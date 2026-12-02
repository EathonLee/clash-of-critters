"""截圖與點擊：把「視窗內座標」和「螢幕座標」的換算收在這裡。"""

from typing import Protocol

import mss
import pyautogui

from .window_rect import Point, WindowRect

Color = tuple[int, int, int]   # (red, green, blue)

PATCH_RADIUS = 3               # 取色時以中心點為準，左右上下各取這麼多像素（7x7）


class Screenshot(Protocol):
    """mss 截圖物件需要用到的部分：寬高 + BGRA 原始 bytes。"""

    width: int
    height: int
    raw: bytes


class Capturer(Protocol):
    def grab(self, region: dict[str, int]) -> Screenshot: ...


def configure_pyautogui() -> None:
    pyautogui.FAILSAFE = True     # 滑鼠甩到螢幕左上角可以緊急停止
    pyautogui.PAUSE = 0           # pyautogui 預設每次點完多停 0.1 秒，關掉


def pixel_at(screenshot: Screenshot, x: int, y: int) -> Color:
    # 直接從原始 bytes 取，不用 screenshot.pixel()（它會先把整張圖轉成 tuple，很慢）
    start = (y * screenshot.width + x) * 4
    blue = screenshot.raw[start]
    green = screenshot.raw[start + 1]
    red = screenshot.raw[start + 2]
    return red, green, blue


def average_color_of_patch(screenshot: Screenshot, center: Point) -> Color:
    total_red = 0
    total_green = 0
    total_blue = 0
    count = 0
    for offset_y in range(-PATCH_RADIUS, PATCH_RADIUS + 1):
        for offset_x in range(-PATCH_RADIUS, PATCH_RADIUS + 1):
            red, green, blue = pixel_at(screenshot, center.x + offset_x, center.y + offset_y)
            total_red += red
            total_green += green
            total_blue += blue
            count += 1
    return total_red // count, total_green // count, total_blue // count


class Window:
    """遊戲視窗：負責截圖和把視窗內座標換成螢幕座標去點。"""

    def __init__(self, rect: WindowRect, capturer: Capturer | None = None):
        self.rect = rect
        self._capturer: Capturer = capturer if capturer is not None else mss.MSS()

    def grab(self) -> Screenshot:
        region = {
            "left": self.rect.left,
            "top": self.rect.top,
            "width": self.rect.width,
            "height": self.rect.height,
        }
        return self._capturer.grab(region)

    def tap(self, point: Point) -> None:
        screen_x = self.rect.left + point.x
        screen_y = self.rect.top + point.y
        pyautogui.click(screen_x, screen_y)
