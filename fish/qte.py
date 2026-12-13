"""QTE：在橫桿上找黃區和紅色浮標，浮標（預判後）落在黃區內就按。"""

import time
from dataclasses import dataclass
from typing import Callable

from screen.window import GameWindow, Screenshot, pixel_at

from . import config
from .color_checks import is_red, is_yellow
from .coordinates import tap_reference
from .profiles import DESKTOP, FishProfile

Logger = Callable[[str], None]


@dataclass(frozen=True)
class Span:
    """橫桿上的一段連續區間（像素 x 座標，左右都含）。"""

    left: int
    right: int

    @property
    def width(self) -> int:
        return self.right - self.left + 1

    @property
    def center(self) -> int:
        return (self.left + self.right) // 2

    def contains(self, x: float, tolerance: int = 0) -> bool:
        return (self.left - tolerance) <= x <= (self.right + tolerance)


@dataclass(frozen=True)
class QteFrame:
    """一張截圖在 QTE 橫桿上看到的東西。"""

    yellow_band: Span | None
    marker: Span | None

    @property
    def is_empty(self) -> bool:
        return self.yellow_band is None and self.marker is None


def _span_or_none(left: int | None, right: int | None) -> Span | None:
    if left is None or right is None:
        return None
    return Span(left, right)


def scan_qte_bar(screenshot: Screenshot, profile: FishProfile = DESKTOP) -> QteFrame:
    yellow_left = yellow_right = None
    red_left = red_right = None
    for x in range(profile.qte_bar_left, profile.qte_bar_right):
        red, green, blue = pixel_at(screenshot, x, profile.qte_bar_y, profile.reference)
        if is_yellow(red, green, blue):
            if yellow_left is None:
                yellow_left = x
            yellow_right = x
        if is_red(red, green, blue):
            if red_left is None:
                red_left = x
            red_right = x

    yellow_band = _span_or_none(yellow_left, yellow_right)
    # 黃區太窄的當作沒有（擋掉閃爍的小黃點）
    if yellow_band is not None and yellow_band.width < profile.min_band_width:
        yellow_band = None

    return QteFrame(yellow_band=yellow_band, marker=_span_or_none(red_left, red_right))


class QteTracker:
    """跨多張截圖記住 QTE 狀態：上次黃區在哪、浮標上一圈在哪（算速度用）。"""

    def __init__(self, window: GameWindow, log: Logger, profile: FishProfile = DESKTOP):
        self._window = window
        self._log = log
        self._profile = profile
        self.last_yellow_seen_time = 0.0
        self.last_yellow_band: Span | None = None
        self.previous_marker_center: int | None = None
        self.previous_marker_time = 0.0

    def predict_marker_center(self, marker_center: int) -> float:
        # 用上一圈的位置算速度（像素/秒），再推 lead_seconds 之後會在哪，最多推 max_lead_pixels
        now = time.time()
        predicted: float = marker_center
        if self.previous_marker_center is not None:
            elapsed = now - self.previous_marker_time
            if 0 < elapsed < config.MAX_SPEED_SAMPLE_GAP:
                speed = (marker_center - self.previous_marker_center) / elapsed
                lead = speed * self._profile.lead_seconds
                max_lead = self._profile.max_lead_pixels
                lead = max(-max_lead, min(max_lead, lead))
                predicted = marker_center + lead
        self.previous_marker_center = marker_center
        self.previous_marker_time = now
        return predicted

    def _after_hit(self) -> None:
        # 命中後重置：下一個黃區要重新看到才算數，速度也重新算
        self.last_yellow_seen_time = 0.0
        self.previous_marker_center = None
        time.sleep(config.AFTER_HIT_SLEEP)

    def handle(self, screenshot: Screenshot) -> bool:
        """回傳 True 表示這張截圖是 QTE 畫面（已處理），False 表示不是。"""
        frame = scan_qte_bar(screenshot, self._profile)
        yellow_band, marker = frame.yellow_band, frame.marker

        if config.SHOW_COLORS and not frame.is_empty:
            print(
                "    QTE 幀  黃區", _left(yellow_band), "-", _right(yellow_band),
                " 紅", _left(marker), "-", _right(marker),
            )

        # 黃區和浮標都沒有：不是 QTE
        if frame.is_empty:
            self.previous_marker_center = None
            return False

        # 有浮標但黃區不見了：0.5 秒內看過黃區、而且浮標就在那個黃區的位置 → 黃區被浮標蓋住 = 對齊
        if yellow_band is None:
            assert marker is not None
            self._handle_covered_band(marker.center)
            return True

        self.last_yellow_seen_time = time.time()
        self.last_yellow_band = yellow_band
        self._log("  QTE")
        if marker is None:
            return True

        predicted_center = self.predict_marker_center(marker.center)
        if yellow_band.contains(predicted_center):
            tap_reference(self._window, self._profile.button, self._profile)
            if config.SHOW_COLORS:
                print(
                    "  命中  黃區", yellow_band.left, "-", yellow_band.right,
                    " 浮標", marker.center, " 預判", int(predicted_center),
                )
            else:
                print("  命中")
            self._after_hit()
        return True

    def _handle_covered_band(self, marker_center: int) -> None:
        seen_recently = time.time() - self.last_yellow_seen_time < config.YELLOW_MEMORY_SECONDS
        band = self.last_yellow_band
        marker_on_band = band is not None and band.contains(marker_center, self._profile.covered_tolerance)
        if seen_recently and marker_on_band:
            tap_reference(self._window, self._profile.button, self._profile)
            if config.SHOW_COLORS:
                print(
                    "  命中（黃區被浮標蓋住）  上次黃區", band.left, "-", band.right,
                    " 浮標", marker_center,
                )
            else:
                print("  命中")
            self._after_hit()


def _left(span: Span | None) -> int | None:
    return None if span is None else span.left


def _right(span: Span | None) -> int | None:
    return None if span is None else span.right
