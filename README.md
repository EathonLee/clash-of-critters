# clash-of-critters

Clash of Critters 自動化腳本（BlueStacks 視窗）：釣魚、遺跡探險。

## 使用

```bash
uv run measure      # 量視窗位置，寫入 .env（所有玩法共用；視窗移動或縮放後要重量）
uv run fish         # 釣 1 次；5 秒後開始，滑鼠甩到螢幕左上角可緊急停止
uv run fish 50      # 後面帶數字就釣那麼多次
uv run explore 30   # 探險到用掉 30 支火把為止；先切到遺跡探險的準備介面、調好倍率
```

探險遇到臭臭時，畫面上的「我方勝率」達到 `explore/config.py` 的 `MIN_WIN_RATE_TO_FIGHT`（預設 50）就戰鬥，否則撤離。
火把數是機器人自己算的：每前進一層算「倍率」支，撤離退還的那次會扣回來。剩下的額度不夠再前進一次就停，可能停在一局的中途（寶藏還在背包裡），下次直接從那裡啟動就會接著走。
每次遭遇都會記到 `logs/explore_battles.csv`（層、勝率、背包寶藏數、選擇、結果、被奪走幾個），用來之後調整門檻。
連續 30 秒認不出畫面會停下來，並把截圖存到 `logs/`。

## 結構

`screen/` — 各種玩法共用的視窗操作

- `screen/window_rect.py` — 視窗在螢幕上的位置：讀寫 .env、座標型別
- `screen/window.py` — 截圖、取像素、取 7x7 平均色、換算座標點擊
- `screen/text_reader.py` — 讀出截圖上的文字和位置（macOS 內建文字辨識）
- `screen/game_area.py` — 在量到的視窗範圍裡找出遊戲畫面（扣掉 BlueStacks 標題列和右側工具列）
- `screen/measure_window.py` — 量 BlueStacks 視窗的螢幕座標，寫進 .env

`fish/` — 釣魚玩法（靠顏色判斷畫面）

- `fish/config.py` — 釣魚的參數：視窗內座標、行為設定、各種等待秒數（顏色門檻在 color_checks.py）
- `fish/layout.py` — 把 config.py 的基準座標依目前視窗大小等比換算（視窗多大都能用）
- `fish/color_checks.py` — 顏色判斷（綠／紫／黃／紅／暗）
- `fish/qte.py` — QTE：掃橫桿找黃區與紅色浮標，預判後命中就按
- `fish/bot.py` — 主流程：結算 → 上鉤 → QTE → 拋竿
- `fish/EVENT_RULES.md` — 釣魚活動規則整理

`explore/` — 遺跡探險玩法（靠讀畫面上的字判斷畫面）

- `explore/config.py` — 探險的參數：戰鬥門檻、點擊位置（比例）、各種等待秒數
- `explore/screens.py` — 從讀到的文字判斷是哪個畫面、該點哪裡
- `explore/bot.py` — 主流程：前進 → 關掉寶藏／增益畫面 → 遇到臭臭決定戰鬥或撤離 → 收下
- `explore/battle_log.py` — 把每次遭遇記成 CSV
- `explore/EVENT_RULES.md` — 探險活動規則整理

## 測試

```bash
uv run pytest
```
