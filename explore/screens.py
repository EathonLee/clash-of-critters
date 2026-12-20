"""從文字和必要的畫面特徵判斷目前畫面，以及該點哪裡。"""

import re
from dataclasses import dataclass
from enum import Enum

from screen.text_reader import TextLine
from screen.window import Screenshot, average_color_of_patch
from screen.window_rect import Point

from . import config

Position = tuple[float, float]   # 畫面上的比例位置

SAME_ROW_TOLERANCE = 0.03              # 兩段文字的 y 差在這以內算同一列
ADVANCE_TEXT_TO_BUTTON_CENTER = 0.03   # 「前進」兩個字在圓形按鈕的下半部，往上移這麼多才是按鈕中心


# Vision 可能把「Adventure Stage 1」讀成「Adventure Stagel」。只修正層數裡的字元。
ENGLISH_STAGE = re.compile(r"\b(?:adventure\s*)?stage\s*([\dlI]+)\b", re.IGNORECASE)


class ScreenKind(Enum):
    DEPLOYMENT = "主線佈陣"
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
    win_rate: int | None = None            # 遭遇臭臭：我方勝率
    retreat_tap: Position | None = None    # 遭遇臭臭：撤離按鈕（tap 是戰鬥按鈕）
    lost_count: int | None = None          # 戰鬥失敗：被奪走幾個寶藏
    income: int | None = None              # 探險結束：總收益
    item_count: int = 1                    # 寶藏：這次拿到幾個
    label: str = ""                        # 寶藏名稱、增益名稱、臭臭名稱或扭蛋進度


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


def find_english_exact(lines: list[TextLine], word: str) -> TextLine | None:
    pattern = rf"\s*{re.escape(word)}[!.]?\s*"
    return next((line for line in lines if re.fullmatch(pattern, line.text, re.IGNORECASE)), None)


def position_of(line: TextLine | None, fallback: Position) -> Position:
    return (line.x, line.y) if line is not None else fallback


def read_layer(lines: list[TextLine]) -> int | None:
    line = find(lines, "探險第")
    if line is not None:
        numbers = numbers_in(line.text.split("探險第")[1])
        if numbers:
            return numbers[0]
    for line in lines:
        match = ENGLISH_STAGE.search(line.text)
        if match:
            return int(re.sub(r"[lI]", "1", match.group(1), flags=re.IGNORECASE))
    return None


def classify(lines: list[TextLine], screenshot: Screenshot | None = None) -> Screen:
    # 主線佈陣頁的角色等級會落在寶藏價值的辨識區。
    if any(re.search(r"\bquick\s*deploy\b|\bdeployed\s*[:：]?\s*\d+\s*/\s*\d+", line.text, re.I) for line in lines):
        return Screen(ScreenKind.DEPLOYMENT)
    confirm = find_english_exact(lines, "Confirm")
    more = find_english_exact(lines, "Open Another")
    button = more or confirm
    if button is not None:
        # 不明確認視窗不能繼續比對底下的「去探險」或把金額當成寶藏。
        if screenshot is None or not _is_critter_reward(lines, button, screenshot):
            return Screen(ScreenKind.UNKNOWN)
        label = "扭蛋確認"
        if more is not None:
            progress = _critter_progress(lines, more)
            if not progress or confirm is not None:
                return Screen(ScreenKind.UNKNOWN)
            label = "扭蛋 " + progress
        return Screen(ScreenKind.REWARD, tap=(button.x, button.y), label=label)
    layer = read_layer(lines)
    # 順序有意義：蓋在上面的畫面先判斷
    for detect in (_encounter, _buff, _run_end, _super_rare, _reward, _defeat, _victory, _lobby):
        screen = detect(lines, layer)
        if screen is not None:
            return screen
    if _has_tap_to_continue(lines):
        return _treasure(lines) or Screen(ScreenKind.REWARD, tap=config.NEUTRAL_TAP)
    if find(lines, "倍場") is not None or any(ENGLISH_STAGE.search(line.text) for line in lines):
        return _exploring(lines, layer)
    return _treasure(lines) or Screen(ScreenKind.UNKNOWN, layer=layer)


def _critter_progress(lines: list[TextLine], button: TextLine) -> str | None:
    """Open Another 只在按鈕正上方顯示未開完的批次（例如 5/10）時才能按。"""
    for line in lines:
        if abs(line.x - button.x) > 0.06 or not 0.015 <= button.y - line.y <= 0.07:
            continue
        match = re.fullmatch(r"\s*(\d+)\s*[/／]\s*(\d+)\s*", line.text)
        if match:
            opened, total = map(int, match.groups())
            if 0 < opened < total and opened % 5 == 0:
                return f"{opened}/{total}"
    return None


def _is_critter_reward(lines: list[TextLine], button: TextLine, screenshot: Screenshot) -> bool:
    """五隻塔塔的扭蛋結果沒有標題，須同時核對左上角數量、綠色長按鈕和光圈分布。"""
    if not (0.44 <= button.x <= 0.56 and 0.86 <= button.y <= 0.92):
        return False
    if any(re.search(r"\b(spend|buy|purchase|cost|price)\b|購買|消耗|花費", line.text, re.I) for line in lines):
        return False
    if not any(line.x < 0.3 and line.y < 0.1 and numbers_in(line.text) for line in lines):
        return False

    size = screenshot.width, screenshot.height

    def color(x: float, y: float) -> tuple[int, int, int]:
        point = Point(round(x * screenshot.width), round(y * screenshot.height))
        return average_color_of_patch(screenshot, point, size)

    for x in (0.15, 0.85):
        red, green, blue = color(x, button.y)
        if green < 165 or green - red < 40 or green - blue < 90:
            return False

    # 取每隻腳下的藍紫光，避開會動的角色。容許一個光圈被擋住或是不同稀有度。
    halos = [(0.50, 0.19), (0.22, 0.395), (0.78, 0.395), (0.28, 0.665), (0.72, 0.665)]
    matches = 0
    for x, y in halos:
        _, green, blue = color(x, y)
        if blue >= 155 and blue - green >= 35:
            matches += 1
    return matches >= 4 and max(color(0.5, 0.34)) < 110


def _has_tap_to_continue(lines: list[TextLine]) -> bool:
    text = " ".join(line.text.lower() for line in lines)
    return "tap anywhere" in text and "continue" in text


def _encounter(lines: list[TextLine], layer: int | None) -> Screen | None:
    win_rate_line = find(lines, "勝率")
    blocker_line = find(lines, "擋住了去路")
    fight_line = find_exact(lines, "戰鬥") or find_english_exact(lines, "Fight")
    retreat_line = find_exact(lines, "撤離") or find_english_exact(lines, "Retreat")

    english_rate_line = next(
        (line for line in lines if re.search(r"\bwin\s+chance\b", line.text, re.IGNORECASE)),
        None,
    )
    english_blocker_line = next(
        (line for line in lines if re.search(r"\bis in the way\b", line.text, re.IGNORECASE)),
        None,
    )
    if blocker_line is None:
        blocker_line = english_blocker_line

    if win_rate_line is None:
        win_rate_line = english_rate_line
    if win_rate_line is None and not (config.ALWAYS_FIGHT and fight_line and retreat_line):
        return None

    win_rate = None
    if win_rate_line is not None:
        if "勝率" in win_rate_line.text:
            rate_text = win_rate_line.text.split("勝率", 1)[1]
        else:
            rate_text = re.split(r"\bwin\s+chance\b", win_rate_line.text, flags=re.IGNORECASE, maxsplit=1)[-1]
        numbers = numbers_in(rate_text)
        win_rate = numbers[0] if numbers and 1 <= numbers[0] <= 100 else None

    label = ""
    if blocker_line is not None:
        if english_blocker_line is blocker_line:
            label = re.split(r"\bis in the way\b", blocker_line.text, flags=re.IGNORECASE, maxsplit=1)[0].strip(" !:")
        else:
            label = blocker_line.text.split("擋住", 1)[0]
    return Screen(
        ScreenKind.ENCOUNTER,
        tap=position_of(fight_line, config.FIGHT_BUTTON),
        retreat_tap=position_of(retreat_line, config.RETREAT_BUTTON),
        layer=layer,
        win_rate=win_rate,
        label=label,
    )


def _buff(lines: list[TextLine], layer: int | None) -> Screen | None:
    accept_line = find(lines, "開心收下")
    if accept_line is None:
        # Vision 有時會把小寫 l 誤讀成 i：「Claim Now」→「Caim Now」。
        accept_line = next(
            (line for line in lines if re.search(r"\bcl?aim\s*now\b", line.text, re.IGNORECASE)),
            None,
        )
    if accept_line is None:
        return None
    description = [line.text for line in lines if line.y < accept_line.y]
    return Screen(ScreenKind.BUFF, tap=(accept_line.x, accept_line.y), label="：".join(description))


def _run_end(lines: list[TextLine], layer: int | None) -> Screen | None:
    income_line = find(lines, "總收益")
    english_income_line = next(
        (line for line in lines if re.search(r"\btotal\s+earnings\b", line.text, re.IGNORECASE)),
        None,
    )
    ended = find(lines, "探險結束") is not None or any(
        re.search(r"\badventure\s+ended\b", line.text, re.IGNORECASE) for line in lines
    )
    if income_line is None:
        income_line = english_income_line
    if not ended and income_line is None:   # 標題動畫中讀不到時，靠收益列辨識
        return None
    income_numbers = []
    if income_line is not None:
        # 視窗大的時候，收益標題和數字會被讀成同一列上的好幾段
        same_row = [line for line in lines if abs(line.y - income_line.y) <= SAME_ROW_TOLERANCE and line.x >= income_line.x]
        for line in sorted(same_row, key=lambda line: line.x):
            income_numbers += numbers_in(line.text)
    accept_line = find_exact(lines, "收下") or find_english_exact(lines, "Accept")   # 動畫跑完才會出現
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
    if start_line is not None:
        return Screen(ScreenKind.LOBBY, tap=(start_line.x, start_line.y))

    # 英文介面的按鈕「Start Adventure!」有時會被 OCR 拆成上下兩行。
    starts = [line for line in lines if re.search(r"\bstart\b", line.text, re.IGNORECASE)]
    adventures = [line for line in lines if re.search(r"\badventure\b", line.text, re.IGNORECASE)]
    for start in starts:
        for adventure in adventures:
            if abs(start.x - adventure.x) <= 0.16 and abs(start.y - adventure.y) <= 0.06:
                return Screen(
                    ScreenKind.LOBBY,
                    tap=((start.x + adventure.x) / 2, (start.y + adventure.y) / 2),
                )
    return None


def _exploring(lines: list[TextLine], layer: int | None) -> Screen:
    """探險中的畫面（看得到「N倍場」）。動畫中按鈕上的字會消失，讀得到「前進」才表示可以按。"""
    advance_line = find(lines, "前進")
    english_advance = False
    if advance_line is None:
        advance_line = next(
            (line for line in lines if re.search(r"\badvance\b", line.text, re.IGNORECASE)),
            None,
        )
        english_advance = advance_line is not None
    if advance_line is None:
        return Screen(ScreenKind.UNKNOWN, layer=layer)
    text_line = find_exact(lines, "前進") if not english_advance else advance_line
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
        names = [
            other.text.strip(" \\/|")
            for other in lines
            if (only_han(other.text) or re.search(r"[A-Za-z]{2,}", other.text))
            and top <= other.y < line.y
        ]
        return Screen(ScreenKind.TREASURE, tap=config.NEUTRAL_TAP, label=" ".join(names + [str(values[0])]))
    return None
