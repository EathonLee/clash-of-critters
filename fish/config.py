"""釣魚玩法可調整的參數都集中在這裡：視窗內的關鍵座標、行為設定。"""

from screen.window_rect import Point

# ---------- 基準視窗 ----------
# 下面的座標和像素長度，都是在這個大小的視窗量的。實際視窗多大都沒關係：
# 啟動時會找出遊戲畫面的範圍，layout.py 再把這些數字等比換算過去。
REFERENCE_GAME_LEFT = 0       # 基準視窗裡，遊戲畫面的左邊界
REFERENCE_GAME_TOP = 28       # 基準視窗裡，遊戲畫面的上邊界（上面是 BlueStacks 標題列）
REFERENCE_GAME_WIDTH = 435    # 基準視窗裡，遊戲畫面的寬度（465 扣掉右側工具列 30）

# ---------- 視窗內的關鍵位置（基準視窗的座標） ----------
BUTTON = Point(215, 670)              # 拋竿／收竿按鈕
BUTTON_COLOR_SAMPLE = Point(170, 650)  # 按鈕圈內、避開中間圖案的一小塊

BITE_BOX = Point(130, 505)            # 「Now! Reel it in!」紫色框

TOP_SKY = Point(30, 100)              # 左上角天空；結算畫面時整片會被壓暗

CLAIM_SAMPLE = Point(300, 728)        # 小魚結算的綠色 Claim Now 按鈕右半邊
CLAIM_TAP = Point(217, 728)

REWARD_DISMISS = Point(215, 690)      # 大魚結算：點面板外面關掉（不要點魚的圖）

QTE_BAR_Y = 552                       # QTE 橫桿那一列
QTE_BAR_LEFT = 110
QTE_BAR_RIGHT = 335

# ---------- 行為設定 ----------
LOOP_SLEEP = 0.01             # 每圈等幾秒再截下一張
SHOW_COLORS = False           # True 時印出顏色數字、QTE 每圈和命中時的黃區／浮標位置，調門檻用

LEAD_SECONDS = 0.06           # 預判：用「這麼多秒之後浮標會在哪」來判斷；點太晚就調大、太早就調小
MAX_LEAD_PIXELS = 15          # 預判最多往前推這麼多像素（基準視窗的像素，下面兩個也是），防止量測抖動算出離譜的速度
MIN_BAND_WIDTH = 12           # 黃區總寬度小於這個不算（實測真黃區最窄約 19，假的只有 1–8）
COVERED_TOLERANCE = 15        # 「被蓋住」判斷：浮標要在上次黃區左右各這麼多像素內

START_DELAY = 5               # 啟動後等幾秒，讓人切到遊戲畫面
SETTLEMENT_SLEEP = 1.5        # 點完結算畫面後等幾秒
REEL_SLEEP = 1.0              # 收竿後等幾秒
CAST_SLEEP = 2.0              # 拋竿後等幾秒
AFTER_HIT_SLEEP = 0.25        # QTE 命中後等幾秒
YELLOW_MEMORY_SECONDS = 0.5   # 黃區消失後，幾秒內還記得它的位置（判斷「被浮標蓋住」用）
MAX_SPEED_SAMPLE_GAP = 0.2    # 兩圈相隔超過這麼多秒就不拿來算速度
