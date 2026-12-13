"""驗證背景模式：連上 scrcpy，每秒印出 FPS 和最大幀間隔，可測一次點擊、存最後一幀。

執行：uv run verify-stream [--duration 30] [--tap X Y] [--save-frame logs/stream.png] [--serial 裝置]
觀察期間切換桌面 Space、開全螢幕 App，FPS 不應歸零、alive 要一直是 True。
"""

import argparse
import threading
import time
from pathlib import Path

import numpy

from .adb import ensure_adb_path
from .scrcpy_window import ScrcpyWindow
from .window_rect import Point


class FrameStats:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.total = 0
        self.changed = 0
        self.max_gap_ms = 0.0
        self._last_time: float | None = None
        self._previous_sample: numpy.ndarray | None = None

    def __call__(self, frame: numpy.ndarray) -> None:
        now = time.perf_counter()
        sample = frame[::16, ::16].copy()   # 抽樣比對，避免整張逐像素比拖慢串流執行緒
        with self.lock:
            self.total += 1
            if self._last_time is not None:
                self.max_gap_ms = max(self.max_gap_ms, (now - self._last_time) * 1000)
            self._last_time = now
            if self._previous_sample is None or not numpy.array_equal(sample, self._previous_sample):
                self.changed += 1
                self._previous_sample = sample

    def take(self) -> tuple[int, int, float]:
        with self.lock:
            result = self.total, self.changed, self.max_gap_ms
            self.max_gap_ms = 0.0
        return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="verify-stream", description="驗證 BlueStacks scrcpy 串流與觸控")
    parser.add_argument("--serial", help="ADB 裝置（預設第一台）")
    parser.add_argument("--duration", type=float, default=10.0, help="觀察幾秒（預設 10）")
    parser.add_argument("--tap", nargs=2, type=int, metavar=("X", "Y"), help="送出一次觸控（原生像素）")
    parser.add_argument("--save-frame", type=Path, help="結束前存最後一幀 PNG")
    args = parser.parse_args(argv)

    print("ADB:", ensure_adb_path() or "（找不到）")
    stats = FrameStats()
    window = ScrcpyWindow(serial=args.serial, on_frame=stats)
    started = time.perf_counter()
    window.start()
    try:
        width, height = window.size
        print(f"首幀 {(time.perf_counter() - started) * 1000:.0f} ms，畫面 {width} x {height}")

        if args.tap is not None:
            tap_started = time.perf_counter()
            window.tap(Point(*args.tap))
            print(f"已點 {tuple(args.tap)}，耗時 {(time.perf_counter() - tap_started) * 1000:.1f} ms（含按住時間）")

        print(f"觀察 {args.duration:.0f} 秒，現在可以切換桌面 Space 或開全螢幕…")
        previous_total = previous_changed = 0
        end = time.perf_counter() + args.duration
        second = 0
        while time.perf_counter() < end:
            time.sleep(1.0)
            second += 1
            total, changed, max_gap = stats.take()
            print(
                f"  第 {second:2d} 秒  FPS={total - previous_total:2d}  畫面有變化={changed - previous_changed:2d}"
                f"  最大幀間隔={max_gap:6.1f} ms  alive={window.alive}"
            )
            previous_total, previous_changed = total, changed
        print(f"共 {stats.total} 幀，畫面有變化 {stats.changed} 幀")

        if args.save_frame is not None:
            import cv2

            args.save_frame.parent.mkdir(parents=True, exist_ok=True)
            ok = cv2.imwrite(str(args.save_frame), window.grab().bgr)
            print("存檔", args.save_frame, "成功" if ok else "失敗")
    finally:
        window.stop()
