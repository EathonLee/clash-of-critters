# clash-of-critters

Clash of Critters 自動釣魚腳本（BlueStacks 視窗）。

## 使用

```bash
uv run measure.py   # 量視窗位置，寫入 .env
uv run main.py      # 5 秒後開始自動釣魚；滑鼠甩到螢幕左上角可緊急停止
```

## 結構

- `fishing_bot/config.py` — 所有參數：視窗內座標、行為設定、各種等待秒數（顏色門檻在 colors.py）
- `fishing_bot/colors.py` — 顏色判斷（綠／紫／黃／紅／暗）
- `fishing_bot/screen.py` — 截圖、取像素、取 7x7 平均色、換算座標點擊
- `fishing_bot/qte.py` — QTE：掃橫桿找黃區與紅色浮標，預判後命中就按
- `fishing_bot/bot.py` — 主流程：結算 → 上鉤 → QTE → 拋竿

## 測試

```bash
uv run pytest
```
