"""主流程：每圈截一張圖，依序判斷「結算畫面 → 上鉤 → QTE → 可以拋竿」。"""

import sys
import time

from screen.backend import open_window, pop_backend_options
from screen.window import GameWindow, Screenshot, average_color_of_patch
from screen.window_rect import Point

from . import config
from .color_checks import is_dark, is_green, is_purple
from .coordinates import screen_position, tap_reference
from .layout import desktop_profile
from .profiles import BACKGROUND, DESKTOP, FishProfile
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
        window: GameWindow,
        max_casts: int,
        log: DedupLogger | None = None,
        profile: FishProfile = DESKTOP,
    ):
        self.window = window
        self.max_casts = max_casts   # 釣幾次就停，防止釣竿用完後狂點
        self.log = log if log is not None else DedupLogger()
        self.profile = profile
        self.qte = QteTracker(window, self.log, profile)
        self.casts_done = 0

    def run(self) -> None:
        while self.step():
            time.sleep(config.LOOP_SLEEP)

    def step(self) -> bool:
        """處理一張截圖。回傳 False 表示已達 max_casts，該停了。"""
        loop_start_time = time.time()
        screenshot = self.window.grab()

        # QTE 前只算這兩塊，省時間
        top_sky_color = self._color(screenshot, self.profile.top_sky)
        bite_color = self._color(screenshot, self.profile.bite_box)

        if is_dark(*top_sky_color):
            self._dismiss_settlement(screenshot)
        elif is_purple(*bite_color):
            self._reel_in()
        elif self.qte.handle(screenshot):
            pass
        else:
            button_color = self._color(screenshot, self.profile.button_color_sample)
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

    def _color(self, screenshot: Screenshot, point: Point):
        return average_color_of_patch(screenshot, point, self.profile.reference)

    def _tap(self, point: Point) -> None:
        tap_reference(self.window, point, self.profile)

    def _dismiss_settlement(self, screenshot: Screenshot) -> None:
        claim_color = self._color(screenshot, self.profile.claim_sample)
        if is_green(*claim_color):
            self.log("  小魚")
            self._tap(self.profile.claim_tap)
        else:
            self.log("  大魚")
            self._tap(self.profile.reward_dismiss)
        time.sleep(config.SETTLEMENT_SLEEP)

    def _reel_in(self) -> None:
        self.log("  收竿")
        self._tap(self.profile.button)
        time.sleep(config.REEL_SLEEP)

    def _cast(self) -> bool:
        if self.casts_done >= self.max_casts:
            return False
        self.casts_done += 1
        self.log("第 " + str(self.casts_done) + " 次")
        self._tap(self.profile.button)
        time.sleep(config.CAST_SLEEP)
        return True


def parse_cast_count(text: str) -> int | None:
    """把輸入的字串轉成次數；不是正整數就回傳 None。"""
    text = text.strip()
    if not text.isascii() or not text.isdigit() or int(text) == 0:
        return None
    return int(text)


def check_window(window: GameWindow, profile: FishProfile = DESKTOP) -> None:
    """只截圖並印出取色和點擊座標，不會點擊。"""
    screenshot = window.grab()
    print("模式:", profile.name, " 截圖像素:", screenshot.width, "x", screenshot.height)
    for name, point in (
        ("按鈕", profile.button_color_sample),
        ("天空", profile.top_sky),
        ("上鉤框", profile.bite_box),
    ):
        color = average_color_of_patch(screenshot, point, profile.reference)
        print(name, "座標", screen_position(point, window, profile), "RGB", color)
        if name == "按鈕":
            print("偵測到綠色按鈕:", is_green(*color))
    print("按鈕點擊座標:", screen_position(profile.button, window, profile), "（本次未點擊）")


USAGE = "用法：uv run fish [次數] [--check] [--background [--serial=裝置]]"


def main(argv: list[str] | None = None) -> None:
    """`uv run fish` 釣一次；`uv run fish 50` 釣 50 次；`--check` 只檢查座標和顏色；`--background` 用 scrcpy 背景執行。"""
    arguments = sys.argv[1:] if argv is None else argv
    options, arguments = pop_backend_options(arguments)
    check_mode = "--check" in arguments
    arguments = [argument for argument in arguments if argument != "--check"]
    if len(arguments) > 1:
        sys.exit(USAGE)
    if check_mode and arguments:
        sys.exit("用法：uv run fish --check [--background]")

    max_casts = 1
    if arguments:
        max_casts = parse_cast_count(arguments[0])
        if max_casts is None:
            sys.exit("次數要是正整數，例如：uv run fish 50")

    window = open_window(options)
    try:
        if not options.background and not check_mode:   # 背景模式不用切回遊戲畫面
            print(f"{config.START_DELAY} 秒後開始")
            time.sleep(config.START_DELAY)
        if options.background:
            profile = BACKGROUND
        else:
            try:                              # 視窗多大都行：找出遊戲畫面後換算座標
                profile = desktop_profile(window.grab())
            except ValueError as error:
                sys.exit(str(error))
        if check_mode:
            check_window(window, profile)
            return
        bot = FishingBot(window, max_casts, profile=profile)
        bot.run()
        print(f"共 {bot.casts_done} 次")
    finally:
        window.stop()
