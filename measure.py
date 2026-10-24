"""量 BlueStacks 視窗的螢幕座標，寫進 .env 給 main.py 用。"""

import pyautogui

from fishing_bot.config import EXPECTED_WINDOW_SIZE, WindowRect, save_window_rect


def main() -> None:
    print("把滑鼠放在 BlueStacks 視窗【左上角】，然後回到終端機按 Enter")
    input()
    top_left = pyautogui.position()
    print("左上角:", top_left.x, top_left.y)

    print("把滑鼠放在 BlueStacks 視窗【右下角】，然後回到終端機按 Enter")
    input()
    bottom_right = pyautogui.position()
    print("右下角:", bottom_right.x, bottom_right.y)

    rect = WindowRect(left=top_left.x, top=top_left.y, right=bottom_right.x, bottom=bottom_right.y)
    save_window_rect(rect)

    expected_width, expected_height = EXPECTED_WINDOW_SIZE
    print("已寫入 .env")
    print("視窗大小:", rect.width, "x", rect.height, f"（應該接近 {expected_width} x {expected_height}）")


if __name__ == "__main__":
    main()
