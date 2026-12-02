"""遊戲視窗在螢幕上的位置：讀寫 .env，以及視窗內座標的型別。"""

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

ENV_FILE = Path(".env")


class Point(NamedTuple):
    """視窗內的座標（相對於視窗左上角）。"""

    x: int
    y: int


@dataclass(frozen=True)
class WindowRect:
    """視窗在螢幕上的位置（螢幕座標），存在 .env，用 uv run measure 產生。"""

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


def load_window_rect(path: Path | str = ENV_FILE) -> WindowRect:
    values: dict[str, int] = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line == "":
            continue
        key, value = line.split("=")
        values[key] = int(value)
    return WindowRect(
        left=values["WINDOW_LEFT"],
        top=values["WINDOW_TOP"],
        right=values["WINDOW_RIGHT"],
        bottom=values["WINDOW_BOTTOM"],
    )


def save_window_rect(rect: WindowRect, path: Path | str = ENV_FILE) -> None:
    Path(path).write_text(
        f"WINDOW_LEFT={rect.left}\n"
        f"WINDOW_TOP={rect.top}\n"
        f"WINDOW_RIGHT={rect.right}\n"
        f"WINDOW_BOTTOM={rect.bottom}\n"
    )


EXPECTED_WINDOW_SIZE = (455, 802)   # measure_window.py 量完後提示用
