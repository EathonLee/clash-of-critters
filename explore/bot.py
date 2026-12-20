"""主流程：每圈截一張圖、讀字、判斷畫面，然後前進／戰鬥／撤離／關掉彈出畫面。"""

import csv
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cv2
import numpy

from screen.text_reader import TextLine, read_text
from screen.backend import open_window, pop_backend_options
from screen.window import GameWindow, Screenshot
from screen.window_rect import Point

from . import config
from .battle_log import BattleLog
from .screens import Position, Screen, ScreenKind, classify


@dataclass
class PendingFight:
    """已經按下戰鬥、還沒看到勝負的那一場。"""

    layer: int | None
    win_rate: int | None
    bag_count: int


def save_screenshot(screenshot: Screenshot, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = numpy.frombuffer(bytes(screenshot.raw), dtype=numpy.uint8).reshape(screenshot.height, screenshot.width, 4)
    cv2.imwrite(str(path), pixels)


class ExploreBot:
    def __init__(
        self,
        window: GameWindow,
        max_runs: int,
        battle_log: BattleLog,
        read_text: Callable[[Screenshot], list[TextLine]] = read_text,
        save_screenshot: Callable[[Screenshot, Path], None] = save_screenshot,
    ):
        self.window = window
        self.max_runs = max_runs      # 探險幾局就停
        self.battle_log = battle_log
        self.read_text = read_text
        self.save_screenshot = save_screenshot

        self.runs_done = 0
        self.total_income = 0
        self.run_in_progress = True   # 從探險途中啟動也算一局
        self.bag_count = 0            # 這一局背包裡大約有幾個寶藏（靠數彈出畫面，僅供紀錄參考）
        self.buff_active = False      # 拿到增益（寶石）後、下一個寶藏之前
        self.run_start_time = time.time()
        self.layer: int | None = None
        self.pending_fight: PendingFight | None = None
        self.previous_kind: ScreenKind | None = None
        self.counted_items = 0        # 目前這個寶藏畫面已經算進背包幾個
        self.layer_arrived_time = 0.0            # 什麼時候到這一層的
        self.wait_for_treasure_until = 0.0       # 打贏後，在這個時間之前先不前進
        self.lobby_since: float | None = None    # 什麼時候開始看到準備介面
        self.last_reward_page = ""              # 翻頁動畫中，避免重複點同一批扭蛋
        self.last_recognized_time = time.time()
        self.last_message = ""
        self.start_time = time.time()
        self.tapped_this_step = False
        self.timing_rows: list[list] = []   # 每圈一列：開始後幾秒、畫面、層、截圖加讀字花幾毫秒、有沒有點

    def log(self, message: str) -> None:
        """同樣的訊息只印一次，避免每圈洗版。"""
        if message != self.last_message:
            print(message)
            self.last_message = message

    def run(self) -> None:
        while self.step():
            time.sleep(config.LOOP_SLEEP)

    def step(self) -> bool:
        """處理一張截圖。回傳 False 表示該停了（局數到了，或卡住）。"""
        step_start = time.time()
        self.tapped_this_step = False
        screenshot = self.window.grab()
        screen = classify(self.read_text(screenshot), screenshot)
        read_milliseconds = round((time.time() - step_start) * 1000)
        if screen.layer is not None and screen.layer != self.layer:
            self.layer = screen.layer
            self.layer_arrived_time = time.time()
        if screen.kind is not ScreenKind.LOBBY:
            self.lobby_since = None

        reward_page = screen.label if screen.kind is ScreenKind.REWARD else ""
        if screen.kind is ScreenKind.UNKNOWN:
            keep_going = self._wait_for_change(screenshot, "認不出畫面")
        elif reward_page and reward_page == self.last_reward_page:
            keep_going = self._wait_for_change(screenshot, reward_page + " 畫面沒有變化")
        else:
            self.last_reward_page = reward_page
            self.last_recognized_time = time.time()
            keep_going = self._handle(screen)
        self.previous_kind = screen.kind
        self.timing_rows.append([
            round(step_start - self.start_time, 2),
            screen.kind.value,
            "" if screen.layer is None else screen.layer,
            read_milliseconds,
            "點" if self.tapped_this_step else "",
        ])
        return keep_going

    def _handle(self, screen: Screen) -> bool:
        kind = screen.kind
        if kind is ScreenKind.DEPLOYMENT:
            self.log("目前在主線佈陣頁，停止。請切到遺跡探險準備介面後再執行。")
            return False
        if kind is ScreenKind.LOBBY:
            if self.lobby_since is None:
                self.lobby_since = time.time()
            if time.time() - self.lobby_since < config.LOBBY_SETTLE_SECONDS:
                return True
            if self.runs_done >= self.max_runs:
                return False
            self.log("第 " + str(self.runs_done + 1) + " 局")
            self._start_run()
            self._tap(screen.tap)
        elif kind is ScreenKind.ADVANCE:
            self.run_in_progress = True
            now = time.time()
            if now - self.layer_arrived_time < config.LAYER_SETTLE_SECONDS or now < self.wait_for_treasure_until:
                return True
            self.log("第 " + str(self.layer) + " 層")
            self._tap(screen.tap)
        elif kind is ScreenKind.ENCOUNTER:
            self._handle_encounter(screen)
        elif kind is ScreenKind.VICTORY:
            self._finish_fight("勝", None)
            self.wait_for_treasure_until = time.time() + config.VICTORY_SETTLE_SECONDS
            self.log("  勝")
        elif kind is ScreenKind.DEFEAT:
            self._finish_fight("敗", screen.lost_count)
            self.log("  敗，丟 " + str(screen.lost_count) + " 個")
        elif kind in (ScreenKind.TREASURE, ScreenKind.SUPER_RARE):
            added = self._count_treasure(screen)
            self.wait_for_treasure_until = 0.0
            if added > 0:         # 同一個彈出畫面只印一次；變成 ×3 時再印一次
                self.buff_active = False      # 增益作用在下一個寶藏上，拿到就用掉了
                self.log("  寶藏 " + screen.label + (" ×" + str(screen.item_count) if screen.item_count > 1 else ""))
            self._tap(screen.tap)
        elif kind is ScreenKind.BUFF:
            self.buff_active = True
            self.log("  增益 " + screen.label.split("：")[0])
            self._tap(screen.tap)
        elif kind is ScreenKind.RUN_END:
            self._handle_run_end(screen)
        elif kind is ScreenKind.REWARD:
            if screen.label:
                self.log("  " + screen.label)
            self._tap(screen.tap)
        return True

    def _start_run(self) -> None:
        self.run_in_progress = True
        self.bag_count = 0
        self.buff_active = False
        self.run_start_time = time.time()
        self.layer = None
        self.lobby_since = None
        self.pending_fight = None

    def _handle_encounter(self, screen: Screen) -> None:
        self.run_in_progress = True
        if screen.win_rate is None and not config.ALWAYS_FIGHT:
            self.log("  讀不到勝率")
            return
        description = "第 " + str(self.layer) + " 層 " + (screen.label or "臭臭")
        if screen.win_rate is not None:
            description += " " + str(screen.win_rate) + "%"
        keep_buff = self.buff_active and config.ALWAYS_FIGHT_WITH_BUFF
        if config.ALWAYS_FIGHT or (screen.win_rate is not None and screen.win_rate >= config.MIN_WIN_RATE_TO_FIGHT) or keep_buff:
            has_low_rate_buff = (
                screen.win_rate is not None
                and screen.win_rate < config.MIN_WIN_RATE_TO_FIGHT
                and keep_buff
            )
            self.log(description + " 戰鬥" + ("（有增益）" if has_low_rate_buff else ""))
            self.pending_fight = PendingFight(self.layer, screen.win_rate, self.bag_count)
            self._tap(screen.tap)
        else:
            self.log(description + " 撤離")
            if self.previous_kind is not ScreenKind.ENCOUNTER:
                self.battle_log.record(self.layer, screen.win_rate, self.bag_count, "撤離")
            self._tap(screen.retreat_tap)

    def _finish_fight(self, result: str, lost_count: int | None) -> None:
        fight = self.pending_fight
        if fight is None:
            return
        self.battle_log.record(fight.layer, fight.win_rate, fight.bag_count, "戰鬥", result, lost_count)
        self.pending_fight = None

    def _count_treasure(self, screen: Screen) -> int:
        """把這個寶藏畫面算進背包，回傳這次新算進去幾個。"""
        if self.previous_kind not in (ScreenKind.TREASURE, ScreenKind.SUPER_RARE):
            self.counted_items = 0    # 新的寶藏畫面（一般和超稀有算同一類，辨識有時會先認成一般）
        added = max(0, screen.item_count - self.counted_items)
        self.bag_count += added
        self.counted_items += added
        return added

    def _handle_run_end(self, screen: Screen) -> None:
        if screen.tap is None:
            return                # 「收下」還沒出現，等動畫
        if self.run_in_progress:
            self._finish_fight("不明", None)   # 沒看到勝負畫面就結束了
            self.run_in_progress = False
            self.runs_done += 1
            if screen.income is not None:
                self.total_income += screen.income
            seconds = int(time.time() - self.run_start_time)
            income_text = "讀不到" if screen.income is None else str(screen.income)
            layer_text = "" if self.layer is None else "第 " + str(self.layer) + " 層，"
            self.log("第 " + str(self.runs_done) + " 局結束：" + layer_text + "收益 " + income_text + "，" + str(seconds) + " 秒")
        self._tap(screen.tap)

    def _wait_for_change(self, screenshot: Screenshot, reason: str) -> bool:
        stuck_seconds = time.time() - self.last_recognized_time
        if stuck_seconds < config.STUCK_SECONDS:
            return True
        path = Path(config.LOG_DIRECTORY) / ("explore_unknown_" + time.strftime("%Y%m%d_%H%M%S") + ".png")
        self.save_screenshot(screenshot, path)
        self.log(reason + "，停止。截圖：" + str(path))
        return False

    def _tap(self, position: Position | None) -> None:
        if position is None:
            return
        width, height = self.window.size
        self.window.tap(Point(round(position[0] * width), round(position[1] * height)))
        self.tapped_this_step = True
        time.sleep(config.AFTER_TAP_SLEEP)

    def save_timing(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["秒", "畫面", "層", "截圖加讀字毫秒", "點擊"])
            writer.writerows(self.timing_rows)


def parse_run_count(text: str) -> int | None:
    """把輸入的字串轉成局數；不是正整數就回傳 None。"""
    text = text.strip()
    if not text.isascii() or not text.isdigit() or int(text) == 0:
        return None
    return int(text)


def main(argv: list[str] | None = None) -> None:
    """`uv run explore` 探險一局；`uv run explore 10` 探險 10 局；加 `--background` 用 scrcpy 背景執行。"""
    arguments = sys.argv[1:] if argv is None else argv
    options, arguments = pop_backend_options(arguments)
    if len(arguments) > 1:
        sys.exit("用法：uv run explore [局數] [--background [--serial=裝置]]")
    max_runs = 1
    if arguments:
        max_runs = parse_run_count(arguments[0])
        if max_runs is None:
            sys.exit("局數要是正整數，例如：uv run explore 10")

    window = open_window(options)
    if not options.background:            # 背景模式不用切回遊戲畫面
        print(f"{config.START_DELAY} 秒後開始")
        time.sleep(config.START_DELAY)

    battle_log = BattleLog(Path(config.LOG_DIRECTORY) / config.BATTLE_LOG_FILE)
    bot = ExploreBot(window, max_runs, battle_log)
    try:
        bot.run()
    finally:                      # 中途按 Ctrl+C、甩滑鼠緊急停止或斷線，也把計時紀錄存下來
        bot.save_timing(Path(config.LOG_DIRECTORY) / config.TIMING_LOG_FILE)
        window.stop()
    print(f"共 {bot.runs_done} 局，收益 {bot.total_income}")
