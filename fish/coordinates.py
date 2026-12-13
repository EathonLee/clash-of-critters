"""把釣魚 profile 的基準座標換算成實際視窗（桌面）或畫面（背景）座標。"""

from screen.window import GameWindow, Reference
from screen.window_rect import Point

from .profiles import DESKTOP, FishProfile


def scale_reference_point(point: Point, size: tuple[int, int], reference: Reference) -> Point:
    width, height = size
    reference_width, reference_height = reference
    return Point(
        round(point.x * width / reference_width),
        round(point.y * height / reference_height),
    )


def screen_position(point: Point, window: GameWindow, profile: FishProfile = DESKTOP) -> tuple[int, int]:
    """給人看的座標：桌面模式是螢幕座標，背景模式是遊戲原生像素。"""
    return window.screen_position(scale_reference_point(point, window.size, profile.reference))


def tap_reference(window: GameWindow, point: Point, profile: FishProfile = DESKTOP) -> None:
    """點擊以 profile 基準尺寸記錄的座標。"""
    window.tap(scale_reference_point(point, window.size, profile.reference))
