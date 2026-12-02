"""把每次遭遇臭臭的結果記成 CSV，之後用來調整「勝率多少才打」。"""

import csv
import time
from pathlib import Path

COLUMNS = ["時間", "層", "勝率", "背包寶藏數", "選擇", "結果", "被奪走"]


class BattleLog:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def record(self, layer: int | None, win_rate: int | None, bag_count: int, choice: str, result: str = "", lost_count: int | None = None) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        is_new_file = not self.path.exists()
        with self.path.open("a", newline="") as file:
            writer = csv.writer(file)
            if is_new_file:
                writer.writerow(COLUMNS)
            writer.writerow([
                time.strftime("%Y-%m-%d %H:%M:%S"),
                "" if layer is None else layer,
                "" if win_rate is None else win_rate,
                bag_count,
                choice,
                result,
                "" if lost_count is None else lost_count,
            ])
