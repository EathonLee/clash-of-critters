"""從畫面上讀到的文字，判斷現在是哪個畫面，以及該點哪裡。"""

import re
from dataclasses import dataclass, replace
from enum import Enum

from screen.text_reader import TextLine

from . import config

Position = tuple[float, float]   # 畫面上的比例位置

SAME_ROW_TOLERANCE = 0.03              # 兩段文字的 y 差在這以內算同一列
ADVANCE_TEXT_TO_BUTTON_CENTER = 0.03   # 「前進」兩個字在圓形按鈕的下半部，往上移這麼多才是按鈕中心


class ScreenKind(Enum):
    LOBBY = "準備介面"
    ADVANCE = "可以前進"
    ENCOUNTER = "遭遇臭臭"
    VICTORY = "戰鬥勝利"
    DEFEAT = "戰鬥失敗"
    TREASURE = "獲得寶藏"
    SUPER_RARE = "超稀有寶藏"
    BUFF = "獲得增益"
    RUN_END = "探險結束"
    REWARD = "恭喜獲得"
    UNKNOWN = "認不出來"      # 動畫中、轉場，或沒看過的畫面


@dataclass(frozen=True)
class Screen:
    kind: ScreenKind
    tap: Position | None = None            # 這個畫面要點的位置；None 表示等就好
    layer: int | None = None               # 探險第幾層
    multiplier: int | None = None          # 幾倍場（每次前進花這麼多火把）；讀不到是 None
    win_rate: int | None = None            # 遭遇臭臭：我方勝率
    retreat_tap: Position | None = None    # 遭遇臭臭：撤離按鈕（tap 是戰鬥按鈕）
    lost_count: int | None = None          # 戰鬥失敗：被奪走幾個寶藏
    income: int | None = None              # 探險結束：總收益
    item_count: int = 1                    # 寶藏：這次拿到幾個
    label: str = ""                        # 給人看的說明：寶藏名稱、增益名稱、臭臭名稱


def only_han(text: str) -> str:
    """只留中文字。辨識結果常多出標點或符號，例如「•去探險！」「前進/」。"""
    return "".join(character for character in text if "一" <= character <= "鿿")


def numbers_in(text: str) -> list[int]:
    return [int(digits) for digits in re.findall(r"\d+", text.replace(",", ""))]


def find(lines: list[TextLine], keyword: str) -> TextLine | None:
    """第一行包含 keyword 的文字。"""
    for line in lines:
        if keyword in line.text:
            return line
    return None


def find_exact(lines: list[TextLine], word: str) -> TextLine | None:
    """第一行中文字剛好等於 word 的文字。"""
    for line in lines:
        if only_han(line.text) == word:
            return line
    return None


def position_of(line: TextLine | None, fallback: Position) -> Position:
    return (line.x, line.y) if line is not None else fallback


def read_layer(lines: list[TextLine]) -> int | None:
    line = find(lines, "探險第")
    if line is None:
        return None
    numbers = numbers_in(line.text.split("探險第")[1])
    return numbers[0] if numbers else None


def read_multiplier(lines: list[TextLine]) -> int | None:
    line = find(lines, "倍場")
    if line is None:
        return None
    numbers = numbers_in(line.text.split("倍場")[0])
    return numbers[-1] if numbers and numbers[-1] > 0 else None


def classify(lines: list[TextLine]) -> Screen:
    screen = _classify(lines, read_layer(lines))
    return replace(screen, multiplier=read_multiplier(lines))


def _classify(lines: list[TextLine], layer: int | None) -> Screen:
    # 順序有意義：蓋在上面的畫面先判斷
    for detect in (_encounter, _buff, _run_end, _super_rare, _reward, _defeat, _victory, _lobby):
        screen = detect(lines, layer)
        if screen is not None:
            return screen
    if find(lines, "倍場") is not None:
        return _exploring(lines, layer)
    return _treasure(lines) or Screen(ScreenKind.UNKNOWN, layer=layer)


def _encounter(lines: list[TextLine], layer: int | None) -> Screen | None:
    # 等勝率那行出現才算數（面板滑進來之前按鈕還不能按）
    win_rate_line = find(lines, "勝率")
    if win_rate_line is None:
        return None
    numbers = numbers_in(win_rate_line.text.split("勝率")[1])
    win_rate = numbers[0] if numbers and 1 <= numbers[0] <= 100 else None
    blocker_line = find(lines, "擋住了去路")
    return Screen(
        ScreenKind.ENCOUNTER,
        tap=position_of(find_exact(lines, "戰鬥"), config.FIGHT_BUTTON),
        retreat_tap=position_of(find_exact(lines, "撤離"), config.RETREAT_BUTTON),
        layer=layer,
        win_rate=win_rate,
        label=blocker_line.text.split("擋住")[0] if blocker_line else "",
    )


def _buff(lines: list[TextLine], layer: int | None) -> Screen | None:
    accept_line = find(lines, "開心收下")
    if accept_line is None:
        return None
    description = [line.text for line in lines if line.y < accept_line.y]
    return Screen(ScreenKind.BUFF, tap=(accept_line.x, accept_line.y), label="：".join(description))


def _run_end(lines: list[TextLine], layer: int | None) -> Screen | None:
    income_line = find(lines, "總收益")
    if find(lines, "探險結束") is None and income_line is None:   # 標題動畫中讀不到時，靠「總收益」認
        return None
    income_numbers = []
    if income_line is not None:
        # 視窗大的時候，「總收益」和後面的數字會被讀成同一列上的好幾段
        same_row = [line for line in lines if abs(line.y - income_line.y) <= SAME_ROW_TOLERANCE and line.x >= income_line.x]
        for line in sorted(same_row, key=lambda line: line.x):
            income_numbers += numbers_in(line.text)
    accept_line = find_exact(lines, "收下")   # 動畫跑完才會出現
    return Screen(
        ScreenKind.RUN_END,
        tap=(accept_line.x, accept_line.y) if accept_line else None,
        income=income_numbers[-1] if income_numbers else None,
    )


def _super_rare(lines: list[TextLine], layer: int | None) -> Screen | None:
    if find(lines, "超稀有") is None:
        return None
    item_count = 1
    label = ""
    for line in lines:
        text = line.text.strip()
        if len(text) < 2 or text[0] not in "SABCD" or not only_han(text[1:3]):
            continue                       # 不是「成色 + 名稱」那一行
        name, _, multiplier = text.replace("X", "×").replace("x", "×").partition("×")
        label = name.split("（")[0].split("(")[0].strip()
        if numbers_in(multiplier):
            item_count = numbers_in(multiplier)[0]
    return Screen(ScreenKind.SUPER_RARE, tap=config.NEUTRAL_TAP, item_count=item_count, label=label)


def _reward(lines: list[TextLine], layer: int | None) -> Screen | None:
    if find(lines, "恭喜獲得") is None:
        return None
    return Screen(ScreenKind.REWARD, tap=config.NEUTRAL_TAP)


def _defeat(lines: list[TextLine], layer: int | None) -> Screen | None:
    stolen_line = find(lines, "奪走了你的")
    if stolen_line is None:
        return None
    numbers = numbers_in(stolen_line.text.split("奪走了你的")[1])
    return Screen(ScreenKind.DEFEAT, layer=layer, lost_count=numbers[0] if numbers else None)


def _victory(lines: list[TextLine], layer: int | None) -> Screen | None:
    if find(lines, "勝利") is None and find(lines, "奪回了") is None:
        return None
    return Screen(ScreenKind.VICTORY, layer=layer)


def _lobby(lines: list[TextLine], layer: int | None) -> Screen | None:
    start_line = find(lines, "去探險")
    if start_line is None:
        return None
    return Screen(ScreenKind.LOBBY, tap=(start_line.x, start_line.y))


def _exploring(lines: list[TextLine], layer: int | None) -> Screen:
    """探險中的畫面（看得到「N倍場」）。動畫中按鈕上的字會消失，讀得到「前進」才表示可以按。"""
    if find(lines, "前進") is None:
        return Screen(ScreenKind.UNKNOWN, layer=layer)
    text_line = find_exact(lines, "前進")
    if text_line is None or numbers_in(text_line.text):   # 字跟下面的火把數量黏在一起，位置不準
        return Screen(ScreenKind.ADVANCE, tap=config.ADVANCE_BUTTON, layer=layer)
    return Screen(ScreenKind.ADVANCE, tap=(text_line.x, text_line.y - ADVANCE_TEXT_TO_BUTTON_CENTER), layer=layer)


def _treasure(lines: list[TextLine]) -> Screen | None:
    """一般寶藏：背景變暗（讀不到「N倍場」），畫面中間偏下有一行價值數字。"""
    left, right = config.TREASURE_VALUE_X
    top, bottom = config.TREASURE_VALUE_Y
    for line in lines:
        values = [number for number in numbers_in(line.text) if number >= 100]
        if not values or not (left <= line.x <= right and top <= line.y <= bottom):
            continue
        names = [other.text.strip(" \\/|") for other in lines if only_han(other.text) and top <= other.y < line.y]
        return Screen(ScreenKind.TREASURE, tap=config.NEUTRAL_TAP, label=" ".join(names + [str(values[0])]))
    return None
