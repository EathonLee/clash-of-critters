# clash-of-critters

Clash of Critters（BlueStacks）自動化腳本：釣魚、遺跡探險。

有兩種執行模式，玩法邏輯完全相同，只差在「怎麼看畫面、怎麼點」：

| | 桌面模式（預設） | 背景模式（`--background`） |
|---|---|---|
| 看畫面 | 截取螢幕上的 BlueStacks 視窗（mss） | 從模擬器內部串流畫面（scrcpy） |
| 點擊 | 移動真的滑鼠點（pyautogui） | 透過 ADB 送觸控 |
| 需要 | `.env` 視窗座標、BlueStacks 留在畫面上 | BlueStacks 開啟 ADB |
| 可以切走嗎 | 不行，視窗被遮住或切 Space 就會失準 | 可以：遮住、切到別的桌面 Space、開全螢幕 App 都能跑 |
| 緊急停止 | Ctrl+C，或滑鼠甩到主螢幕左上角 | Ctrl+C |

## 安裝

需要 macOS、Python 3.12 以上和 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
```

- 桌面模式：替啟動程式的 App（Terminal、VS Code 等）開啟「螢幕錄製」和「輔助使用」權限。
- 背景模式：在 BlueStacks 設定裡開啟 ADB。PATH 沒有 `adb` 時，會自動改用 BlueStacks 內建的 `hd-adb`。
- 啟動時出現 `objc: Class AVFFrameReceiver is implemented in both ...` 警告是 opencv 和 av 各帶一份 FFmpeg，不影響使用。

## 背景模式

```bash
uv run verify-stream                 # 先驗證串流：每秒印出 FPS，期間可以切換 Space 測試
uv run fish --check --background     # 只取色、印出座標，不點擊
uv run fish 50 --background          # 背景釣 50 次
uv run explore 10 --background       # 背景探險 10 局
```

- 啟動後立刻開始，不用等 5 秒切畫面；但開始前遊戲要先停在對應畫面（釣魚首頁／遺跡探險準備介面）。
- `fish --check --background` 在釣魚首頁應顯示「偵測到綠色按鈕: True」。
- ADB 沒有已連線的裝置時，背景模式會嘗試連到 BlueStacks 的 `127.0.0.1:5555`。若使用其他連接埠，可指定本機位址，例如 `uv run explore 10 --background --serial=127.0.0.1:5565`。
- 有多台裝置時，用 `--serial=emulator-5554` 指定（`adb devices` 可以列出）。
- 不要同時開著 scrcpy App 或另一個背景 bot：啟動時會關掉裝置上舊的 scrcpy server。
- 座標是遊戲原生 1080 x 1920（`fish/profiles.py` 的 `BACKGROUND`）；模擬器解析度不同時會依比例換算。
- 斷線時會自動重連 3 次，都失敗才停止。

`verify-stream` 其他選項：`--duration 60` 觀察秒數、`--tap X Y` 測一次點擊（原生像素）、`--save-frame logs/stream.png` 存最後一幀、`--serial 裝置`。

## 桌面模式

```bash
uv run measure      # 量視窗位置，寫入 .env（所有玩法共用；視窗移動或縮放後要重量）
uv run fish --check # 只截圖，印出取色和螢幕座標，不會點擊
uv run fish         # 釣 1 次；5 秒後開始，這段時間切回遊戲
uv run fish 50      # 後面帶數字就釣那麼多次
uv run explore      # 探險 1 局；先切到遺跡探險的準備介面、調好倍率
uv run explore 10   # 後面帶數字就探險那麼多局
```

`measure` 會請你把滑鼠依序放在 BlueStacks 視窗的左上角和右下角，各按一次 Enter（滑鼠留在角落，用 ⌘Tab 切回終端機）。
座標以 465 x 809 的視窗為基準，依 `.env` 的實際大小和 Retina 像素換算。

## 玩法說明

**釣魚**：每圈依序判斷「結算畫面 → 上鉤 → QTE → 可以拋竿」，靠顏色判斷，拋竿次數到了就停。

**探險**：讀畫面上的字判斷是哪個畫面，然後前進、關掉寶藏／增益畫面、遇到臭臭決定戰鬥或撤離、收下獎勵。

- `explore/config.py` 的 `ALWAYS_FIGHT` 預設為 True，遇到臭臭一律選 Fight；關閉後才依 `MIN_WIN_RATE_TO_FIGHT`（預設 50）決定戰鬥或撤離。
- 每次遭遇都會記到 `logs/explore_battles.csv`（層、勝率、背包寶藏數、選擇、結果、被奪走幾個），用來之後調整門檻。
- 每圈看到什麼畫面、花多久會記到 `logs/explore_timing.csv`（每次啟動會覆蓋），調速度用。
- 連續 30 秒認不出畫面會停下來，並把截圖存到 `logs/`。

## 調整參數

| 想調什麼 | 在哪裡 |
|---|---|
| 釣魚等待秒數、`SHOW_COLORS`（印出顏色和 QTE 位置） | `fish/config.py` |
| 釣魚桌面座標 | `fish/config.py`（`fish/profiles.py` 的 `DESKTOP` 會沿用） |
| 釣魚背景座標、像素門檻 | `fish/profiles.py` 的 `BACKGROUND` |
| QTE 點太早／太晚 | `lead_seconds`：點太晚就調大、太早就調小（桌面在 `fish/config.py` 的 `LEAD_SECONDS`，背景在 `fish/profiles.py`） |
| 顏色門檻 | `fish/color_checks.py` |
| 探險戰鬥門檻、點擊位置（比例）、等待秒數 | `explore/config.py` |

## 結構

`screen/` — 各種玩法共用的視窗操作

- `screen/window.py` — 桌面模式視窗（截圖、換算座標點擊）、取像素、取 7x7 平均色，以及兩種模式共用的 `GameWindow` 介面
- `screen/scrcpy_window.py` — 背景模式視窗：scrcpy 串流取畫面、ADB 觸控、斷線重連
- `screen/backend.py` — 解析 `--background` / `--serial=`，打開對應的視窗
- `screen/adb.py` — 找 adb（沒有就用 BlueStacks 的 hd-adb）
- `screen/verify_stream.py` — `uv run verify-stream`，驗證串流與觸控
- `screen/window_rect.py` — 視窗在螢幕上的位置：讀寫 .env、座標型別
- `screen/measure_window.py` — 量 BlueStacks 視窗的螢幕座標，寫進 .env
- `screen/text_reader.py` — 讀出截圖上的文字和位置（macOS 內建文字辨識）

`fish/` — 釣魚玩法（靠顏色判斷畫面）

- `fish/config.py` — 桌面座標、行為設定、各種等待秒數
- `fish/profiles.py` — 座標與像素門檻：桌面（465 x 809）和背景（1080 x 1920）兩套
- `fish/coordinates.py` — 依視窗或畫面實際大小換算取樣與點擊座標
- `fish/color_checks.py` — 顏色判斷（綠／紫／黃／紅／暗）
- `fish/qte.py` — QTE：掃橫桿找黃區與紅色浮標，預判後命中就按
- `fish/bot.py` — 主流程與命令列
- `fish/EVENT_RULES.md` — 釣魚活動規則整理

`explore/` — 遺跡探險玩法（靠讀畫面上的字判斷畫面）

- `explore/config.py` — 戰鬥門檻、點擊位置（比例）、各種等待秒數
- `explore/screens.py` — 從讀到的文字判斷是哪個畫面、該點哪裡
- `explore/bot.py` — 主流程與命令列
- `explore/battle_log.py` — 把每次遭遇記成 CSV
- `explore/EVENT_RULES.md` — 探險活動規則整理

## 測試

```bash
uv run pytest
```

測試不需要模擬器：背景模式用假的 scrcpy client 和 1080 x 1920 假畫面測。
