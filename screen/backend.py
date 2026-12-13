"""依模式打開遊戲視窗：桌面模式（mss + pyautogui，要 .env）或背景模式（scrcpy + ADB）。"""

from dataclasses import dataclass

from .window import GameWindow, Window, configure_pyautogui
from .window_rect import load_window_rect

BACKGROUND_FLAG = "--background"
SERIAL_PREFIX = "--serial="


@dataclass(frozen=True)
class BackendOptions:
    background: bool = False
    serial: str | None = None


def pop_backend_options(arguments: list[str]) -> tuple[BackendOptions, list[str]]:
    """從命令列參數拿掉 --background、--serial=XXX，回傳選項和剩下的參數。"""
    background = False
    serial = None
    rest = []
    for argument in arguments:
        if argument == BACKGROUND_FLAG:
            background = True
        elif argument.startswith(SERIAL_PREFIX):
            serial = argument[len(SERIAL_PREFIX):] or None
        else:
            rest.append(argument)
    if serial is not None and not background:
        raise SystemExit("--serial 只能和 --background 一起用")
    return BackendOptions(background, serial), rest


def open_window(options: BackendOptions) -> GameWindow:
    """背景模式會連上模擬器並等到第一幀；桌面模式讀 .env 並設定 pyautogui。"""
    if options.background:
        from .scrcpy_window import ScrcpyWindow   # 桌面模式不需要 adb / scrcpy

        window = ScrcpyWindow(serial=options.serial)
        window.start()
        width, height = window.size
        print(f"背景模式：畫面 {width} x {height}")
        return window
    configure_pyautogui()
    return Window(load_window_rect())
