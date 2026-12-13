"""截圖與點擊：把「視窗內座標」和「螢幕座標」的換算收在這裡。"""

from typing import Protocol

import mss
import pyautogui

from .window_rect import Point, WindowRect

Color = tuple[int, int, int]   # (red, green, blue)

PATCH_RADIUS = 3               # 取色時以中心點為準，左右上下各取這麼多像素（7x7）
REFERENCE_WIDTH = 465          # 視窗內座標使用的基準尺寸
REFERENCE_HEIGHT = 809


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


Reference = tuple[int, int]
DESKTOP_REFERENCE: Reference = (REFERENCE_WIDTH, REFERENCE_HEIGHT)


def pixel_at(screenshot: Screenshot, x: int, y: int, reference: Reference = DESKTOP_REFERENCE) -> Color:
    """(x, y) 是以 reference 尺寸記錄的座標；依截圖實際像素尺寸換算後取色。"""
    reference_width, reference_height = reference
    # 截圖像素尺寸可能和座標基準不同（例如 Retina 會是兩倍），先換算座標。
    # 小型假截圖不套用基準尺寸縮放，方便測試單一像素讀取。
    if screenshot.width >= reference_width // 2 and screenshot.height >= reference_height // 2:
        pixel_x = min(round(x * screenshot.width / reference_width), screenshot.width - 1)
        pixel_y = min(round(y * screenshot.height / reference_height), screenshot.height - 1)
    else:
        pixel_x, pixel_y = x, y
    # scrcpy 畫面直接讀 BGR 陣列，省掉整張轉 BGRA（約 6 ms）；釣魚每圈只讀幾百個像素
    bgr = getattr(screenshot, "bgr", None)
    if bgr is not None:
        blue, green, red = bgr[pixel_y, pixel_x]
        return int(red), int(green), int(blue)
    # 直接從原始 bytes 取，不用 screenshot.pixel()（它會先把整張圖轉成 tuple，很慢）
    start = (pixel_y * screenshot.width + pixel_x) * 4
    blue = screenshot.raw[start]
    green = screenshot.raw[start + 1]
    red = screenshot.raw[start + 2]
    return red, green, blue


def average_color_of_patch(screenshot: Screenshot, center: Point, reference: Reference = DESKTOP_REFERENCE) -> Color:
    total_red = 0
    total_green = 0
    total_blue = 0
    count = 0
    for offset_y in range(-PATCH_RADIUS, PATCH_RADIUS + 1):
        for offset_x in range(-PATCH_RADIUS, PATCH_RADIUS + 1):
            red, green, blue = pixel_at(screenshot, center.x + offset_x, center.y + offset_y, reference)
            total_red += red
            total_green += green
            total_blue += blue
            count += 1
    return total_red // count, total_green // count, total_blue // count


class GameWindow(Protocol):
    """各玩法的 bot 需要的視窗操作；桌面模式是 Window，背景模式是 screen.scrcpy_window.ScrcpyWindow。"""

    @property
    def size(self) -> tuple[int, int]: ...   # tap() 座標系的寬高

    def grab(self) -> Screenshot: ...

    def tap(self, point: Point) -> None: ...   # point 是 size 座標系內的位置

    def screen_position(self, point: Point) -> tuple[int, int]: ...   # 給人看的座標（--check 用）

    def stop(self) -> None: ...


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

    @property
    def size(self) -> tuple[int, int]:
        return self.rect.width, self.rect.height

    def tap(self, point: Point) -> None:
        pyautogui.click(*self.screen_position(point))

    def screen_position(self, point: Point) -> tuple[int, int]:
        return self.rect.left + point.x, self.rect.top + point.y

    def stop(self) -> None:
        close = getattr(self._capturer, "close", None)
        if close is not None:
            close()
