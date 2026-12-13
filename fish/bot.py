"""主流程：每圈截一張圖，依序判斷「結算畫面 → 上鉤 → QTE → 可以拋竿」。"""

import sys
import time

from screen.game_area import find_game_area
from screen.window import Screenshot, Window, average_color_of_patch, configure_pyautogui
from screen.window_rect import load_window_rect

from . import config
from .color_checks import is_dark, is_green, is_purple
from .layout import Layout
from .qte import QteTracker


class DedupLogger:
    """同樣的訊息只印一次，避免每圈洗版。"""

    def __init__(self) -> None:
        self.last_message = ""

    def __call__(self, message: str) -> None:
        if message == self.last_message:
            return
        print(message)
        self.last_message = message


class FishingBot:
    def __init__(
        self,
        window: Window,
        max_casts: int,
        log: DedupLogger | None = None,
        layout: Layout | None = None,
    ):
        self.window = window
        self.layout = layout if layout is not None else Layout.reference()
        self.max_casts = max_casts   # 釣幾次就停，防止釣竿用完後狂點
        self.log = log if log is not None else DedupLogger()
        self.qte = QteTracker(window, self.log, self.layout)
        self.casts_done = 0

    def run(self) -> None:
        while self.step():
            time.sleep(config.LOOP_SLEEP)

    def step(self) -> bool:
        """處理一張截圖。回傳 False 表示已達 max_casts，該停了。"""
        loop_start_time = time.time()
        screenshot = self.window.grab()

        # QTE 前只算這兩塊，省時間
        top_sky_color = average_color_of_patch(screenshot, self.layout.top_sky)
        bite_color = average_color_of_patch(screenshot, self.layout.bite_box)

        if is_dark(*top_sky_color):
            self._dismiss_settlement(screenshot)
        elif is_purple(*bite_color):
            self._reel_in()
        elif self.qte.handle(screenshot):
            pass
        else:
            button_color = average_color_of_patch(screenshot, self.layout.button_color_sample)
            if is_green(*button_color):
                return self._cast()
            if config.SHOW_COLORS:
                loop_milliseconds = int((time.time() - loop_start_time) * 1000)
                self.log(
                    "等待中  本圈 " + str(loop_milliseconds) + " ms"
                    + "  按鈕" + str(button_color)
                    + " 天空" + str(top_sky_color)
                    + " 上鉤框" + str(bite_color)
                )
        return True

    def _dismiss_settlement(self, screenshot: Screenshot) -> None:
        claim_color = average_color_of_patch(screenshot, self.layout.claim_sample)
        if is_green(*claim_color):
            self.log("  小魚")
            self.window.tap(self.layout.claim_tap)
        else:
            self.log("  大魚")
            self.window.tap(self.layout.reward_dismiss)
        time.sleep(config.SETTLEMENT_SLEEP)

    def _reel_in(self) -> None:
        self.log("  收竿")
        self.window.tap(self.layout.button)
        time.sleep(config.REEL_SLEEP)

    def _cast(self) -> bool:
        if self.casts_done >= self.max_casts:
            return False
        self.casts_done += 1
        self.log("第 " + str(self.casts_done) + " 次")
        self.window.tap(self.layout.button)
        time.sleep(config.CAST_SLEEP)
        return True


def parse_cast_count(text: str) -> int | None:
    """把輸入的字串轉成次數；不是正整數就回傳 None。"""
    text = text.strip()
    if not text.isascii() or not text.isdigit() or int(text) == 0:
        return None
    return int(text)


def main(argv: list[str] | None = None) -> None:
    """`uv run fish` 釣一次；`uv run fish 50` 釣 50 次。"""
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) > 1:
        sys.exit("用法：uv run fish [次數]")
    max_casts = 1
    if arguments:
        max_casts = parse_cast_count(arguments[0])
        if max_casts is None:
            sys.exit("次數要是正整數，例如：uv run fish 50")

    rect = load_window_rect()
    print(f"{config.START_DELAY} 秒後開始")
    time.sleep(config.START_DELAY)

    configure_pyautogui()
    window = Window(rect)
    try:
        game_area = find_game_area(window.grab())
    except ValueError as error:
        sys.exit(str(error))
    bot = FishingBot(window, max_casts, layout=Layout.for_game_area(game_area))
    bot.run()
    print(f"共 {bot.casts_done} 次")
