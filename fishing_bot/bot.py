"""主流程：每圈截一張圖，依序判斷「結算畫面 → 上鉤 → QTE → 可以拋竿」。"""

import time

from . import config
from .colors import is_dark, is_green, is_purple
from .qte import QteTracker
from .screen import Screenshot, Window, average_color_of_patch, configure_pyautogui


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
    def __init__(self, window: Window, log: DedupLogger | None = None):
        self.window = window
        self.log = log if log is not None else DedupLogger()
        self.qte = QteTracker(window, self.log)
        self.casts_done = 0

    def run(self) -> None:
        while self.step():
            time.sleep(config.LOOP_SLEEP)

    def step(self) -> bool:
        """處理一張截圖。回傳 False 表示已達 MAX_CASTS，該停了。"""
        loop_start_time = time.time()
        screenshot = self.window.grab()

        # QTE 前只算這兩塊，省時間
        top_sky_color = average_color_of_patch(screenshot, config.TOP_SKY)
        bite_color = average_color_of_patch(screenshot, config.BITE_BOX)

        if is_dark(*top_sky_color):
            self._dismiss_settlement(screenshot)
        elif is_purple(*bite_color):
            self._reel_in()
        elif self.qte.handle(screenshot):
            pass
        else:
            button_color = average_color_of_patch(screenshot, config.BUTTON_COLOR_SAMPLE)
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
            else:
                self.log("等待中")
        return True

    def _dismiss_settlement(self, screenshot: Screenshot) -> None:
        claim_color = average_color_of_patch(screenshot, config.CLAIM_SAMPLE)
        if is_green(*claim_color):
            self.log("小魚結算，點 Claim Now")
            self.window.tap(config.CLAIM_TAP)
        else:
            self.log("大魚結算，關掉")
            self.window.tap(config.REWARD_DISMISS)
        time.sleep(config.SETTLEMENT_SLEEP)

    def _reel_in(self) -> None:
        self.log("上鉤，收竿")
        self.window.tap(config.BUTTON)
        time.sleep(config.REEL_SLEEP)

    def _cast(self) -> bool:
        if self.casts_done >= config.MAX_CASTS:
            return False
        self.casts_done += 1
        self.log("拋竿  第 " + str(self.casts_done) + " 次")
        self.window.tap(config.BUTTON)
        time.sleep(config.CAST_SLEEP)
        return True


def main() -> None:
    rect = config.load_window_rect()
    print("5 秒後開始，切到遊戲釣魚畫面")
    time.sleep(config.START_DELAY)

    configure_pyautogui()
    bot = FishingBot(Window(rect))
    bot.run()
    print("已釣", bot.casts_done, "次，結束")
