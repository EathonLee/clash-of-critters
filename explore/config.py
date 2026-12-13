"""探險玩法可調整的參數。畫面位置都用比例（0–1），視窗大小改了也不用重調。"""

# ---------- 決策 ----------
ALWAYS_FIGHT = True           # 遇到臭臭一律選 Fight，不看勝率
MIN_WIN_RATE_TO_FIGHT = 50    # ALWAYS_FIGHT=False 時，勝率達到這個數字才戰鬥
ALWAYS_FIGHT_WITH_BUFF = True # ALWAYS_FIGHT=False 時，有未使用的增益（寶石）也會戰鬥

# ---------- 畫面位置（比例：左上角 (0, 0)，右下角 (1, 1)） ----------
ADVANCE_BUTTON = (0.5, 0.84)  # 「前進」圓形按鈕的中心；讀得到按鈕上的字時會改用字的位置
NEUTRAL_TAP = (0.5, 0.75)     # 「點任意位置關閉」的畫面點這裡；這個位置在其他畫面上沒有按鈕
FIGHT_BUTTON = (0.73, 0.77)   # 讀不到「戰鬥」「撤離」的字時，退而求其次點這兩個位置
RETREAT_BUTTON = (0.26, 0.77)

# 一般寶藏彈出畫面：畫面中間偏下會有一行價值數字
TREASURE_VALUE_X = (0.35, 0.70)
TREASURE_VALUE_Y = (0.50, 0.68)

# ---------- 等待秒數 ----------
START_DELAY = 5               # 啟動後等幾秒，讓人切到遊戲畫面
LOOP_SLEEP = 0.1              # 每圈等幾秒再截下一張
AFTER_TAP_SLEEP = 0.5         # 點完之後等幾秒，讓動畫跑一下
LAYER_SETTLE_SECONDS = 1.2    # 到新的一層後等這麼久才前進（寶藏、增益畫面會晚一點才跳出來）
VICTORY_SETTLE_SECONDS = 3.0  # 打贏後最多等這麼久讓寶藏畫面跳出來，才繼續前進
LOBBY_SETTLE_SECONDS = 3.0    # 回到準備介面後等這麼久才按去探險（里程碑獎勵會晚一點才跳出來）
STUCK_SECONDS = 30            # 連續這麼多秒都認不出畫面，就存截圖並停下來

# ---------- 紀錄 ----------
LOG_DIRECTORY = "logs"                      # 戰鬥紀錄和認不出的畫面截圖放這裡
BATTLE_LOG_FILE = "explore_battles.csv"
TIMING_LOG_FILE = "explore_timing.csv"      # 每圈看到什麼畫面、花多久、有沒有點；每次啟動會蓋掉，調速度用
