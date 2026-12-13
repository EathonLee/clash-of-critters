"""在量到的視窗範圍裡找出真正的遊戲畫面（扣掉 BlueStacks 的標題列和右側工具列）。"""

from dataclasses import dataclass

import numpy as np

from .window import Screenshot

CHROME_GRAY = 40          # BlueStacks 標題列／工具列的底色是 (40, 40, 40)
CHROME_TOLERANCE = 3
CHROME_FRACTION = 0.5     # 一整行（列）有超過這個比例是底色，就當作是外框而不是遊戲畫面


@dataclass(frozen=True)
class GameArea:
    """遊戲畫面在視窗截圖裡的範圍（視窗內座標，right／bottom 不含）。"""

    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


def find_game_area(screenshot: Screenshot) -> GameArea:
    """找不到外框就回傳整張截圖；整張都是外框色（沒對到視窗）則丟 ValueError。"""
    pixels = np.frombuffer(screenshot.raw, dtype=np.uint8)
    pixels = pixels.reshape(screenshot.height, screenshot.width, 4)[:, :, :3].astype(np.int16)
    is_chrome = (np.abs(pixels - CHROME_GRAY) <= CHROME_TOLERANCE).all(axis=2)

    game_columns = np.flatnonzero(is_chrome.mean(axis=0) < CHROME_FRACTION)
    if len(game_columns) == 0:
        raise ValueError("截圖裡找不到遊戲畫面，請確認 BlueStacks 視窗沒被擋住，並重新執行 uv run measure")
    left, right = int(game_columns[0]), int(game_columns[-1]) + 1

    # 只看遊戲那幾行，右側工具列才不會把每一列都拉成「有一部分是底色」
    game_rows = np.flatnonzero(is_chrome[:, left:right].mean(axis=1) < CHROME_FRACTION)
    top, bottom = int(game_rows[0]), int(game_rows[-1]) + 1
    return GameArea(left=left, top=top, right=right, bottom=bottom)
