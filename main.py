import time

import mss
import pyautogui


# ---------- 視窗位置（螢幕座標），從 .env 讀，用 measure.py 產生 ----------
def read_env_file():
    values = {}
    env_file = open(".env", "r")
    for line in env_file:
        line = line.strip()
        if line == "":
            continue
        key, value = line.split("=")
        values[key] = int(value)
    env_file.close()
    return values


env_values = read_env_file()
WINDOW_LEFT = env_values["WINDOW_LEFT"]
WINDOW_TOP = env_values["WINDOW_TOP"]
WINDOW_RIGHT = env_values["WINDOW_RIGHT"]
WINDOW_BOTTOM = env_values["WINDOW_BOTTOM"]

# ---------- 視窗內的關鍵位置 ----------
BUTTON_X = 215                # 拋竿／收竿按鈕
BUTTON_Y = 670
BUTTON_COLOR_SAMPLE_X = 170   # 按鈕圈內、避開中間圖案的一小塊
BUTTON_COLOR_SAMPLE_Y = 650

BITE_BOX_X = 130              # 「Now! Reel it in!」紫色框
BITE_BOX_Y = 505

TOP_SKY_X = 30                # 左上角天空；結算畫面時整片會被壓暗
TOP_SKY_Y = 100

CLAIM_SAMPLE_X = 300          # 小魚結算的綠色 Claim Now 按鈕右半邊
CLAIM_SAMPLE_Y = 728
CLAIM_TAP_X = 217
CLAIM_TAP_Y = 728

REWARD_DISMISS_X = 215        # 大魚結算：點面板外面關掉（不要點魚的圖）
REWARD_DISMISS_Y = 690

QTE_BAR_Y = 552               # QTE 橫桿那一列
QTE_BAR_LEFT = 110
QTE_BAR_RIGHT = 335

# ---------- 行為設定 ----------
MAX_CASTS = 40               # 釣幾次就停，防止釣竿用完後狂點
LOOP_SLEEP = 0.01             # 每圈等幾秒再截下一張
SHOW_COLORS = False           # True 時印出顏色數字和 QTE 每圈的黃區／浮標位置，調門檻用

LEAD_SECONDS = 0.06           # 預判：用「這麼多秒之後浮標會在哪」來判斷；點太晚就調大、太早就調小
MAX_LEAD_PIXELS = 15          # 預判最多往前推這麼多像素，防止量測抖動算出離譜的速度
MIN_BAND_WIDTH = 12           # 黃區總寬度小於這個不算（實測真黃區最窄約 19，假的只有 1–8）
COVERED_TOLERANCE = 15        # 「被蓋住」判斷：浮標要在上次黃區左右各這麼多像素內

pyautogui.FAILSAFE = True     # 滑鼠甩到螢幕左上角可以緊急停止
pyautogui.PAUSE = 0           # pyautogui 預設每次點完多停 0.1 秒，關掉

last_logged_message = ""


# ---------- log：同樣的訊息只印一次 ----------
def log(message):
    global last_logged_message
    if message == last_logged_message:
        return
    print(message)
    last_logged_message = message


# ---------- 顏色判斷 ----------
def is_green(red, green, blue):
    return green > 150 and green > red + 50 and green > blue + 50


def is_purple(red, green, blue):
    return red > 150 and blue > 150 and green < 120


def is_yellow(red, green, blue):
    return red > 200 and green > 130 and blue < 120 and green > blue + 60


def is_red(red, green, blue):
    return red > 180 and green < 100 and blue < 100


def is_dark(red, green, blue):
    return red < 90 and green < 90 and blue < 90


# ---------- 截圖 ----------
def grab_window(screen_capturer):
    window_region = {
        "left": WINDOW_LEFT,
        "top": WINDOW_TOP,
        "width": WINDOW_RIGHT - WINDOW_LEFT,
        "height": WINDOW_BOTTOM - WINDOW_TOP,
    }
    return screen_capturer.grab(window_region)


def pixel_at(screenshot, x, y):
    # 直接從原始 bytes 取，不用 screenshot.pixel()（它會先把整張圖轉成 tuple，很慢）
    start = (y * screenshot.width + x) * 4
    blue = screenshot.raw[start]
    green = screenshot.raw[start + 1]
    red = screenshot.raw[start + 2]
    return red, green, blue


def average_color_of_patch(screenshot, center_x, center_y):
    total_red = 0
    total_green = 0
    total_blue = 0
    count = 0
    for offset_y in range(-3, 4):
        for offset_x in range(-3, 4):
            red, green, blue = pixel_at(screenshot, center_x + offset_x, center_y + offset_y)
            total_red = total_red + red
            total_green = total_green + green
            total_blue = total_blue + blue
            count = count + 1
    return total_red // count, total_green // count, total_blue // count


# ---------- 點擊 ----------
def tap(window_x, window_y):
    screen_x = WINDOW_LEFT + window_x
    screen_y = WINDOW_TOP + window_y
    pyautogui.click(screen_x, screen_y)


# ---------- QTE ----------
def find_yellow_band_and_red_marker(screenshot):
    yellow_left = None
    yellow_right = None
    red_left = None
    red_right = None
    for x in range(QTE_BAR_LEFT, QTE_BAR_RIGHT):
        red, green, blue = pixel_at(screenshot, x, QTE_BAR_Y)
        if is_yellow(red, green, blue):
            if yellow_left is None:
                yellow_left = x
            yellow_right = x
        if is_red(red, green, blue):
            if red_left is None:
                red_left = x
            red_right = x

    # 黃區太窄的當作沒有（擋掉閃爍的小黃點）
    if yellow_left is not None:
        if yellow_right - yellow_left + 1 < MIN_BAND_WIDTH:
            yellow_left = None
            yellow_right = None

    return yellow_left, yellow_right, red_left, red_right


last_yellow_seen_time = 0.0
last_yellow_left = 0
last_yellow_right = 0
previous_marker_center = None
previous_marker_time = 0.0


def predict_marker_center(marker_center):
    # 用上一圈的位置算速度（像素/秒），再推 LEAD_SECONDS 之後會在哪，最多推 MAX_LEAD_PIXELS
    global previous_marker_center, previous_marker_time
    now = time.time()
    predicted = marker_center
    if previous_marker_center is not None:
        elapsed = now - previous_marker_time
        if 0 < elapsed < 0.2:
            speed = (marker_center - previous_marker_center) / elapsed
            lead = speed * LEAD_SECONDS
            if lead > MAX_LEAD_PIXELS:
                lead = MAX_LEAD_PIXELS
            if lead < -MAX_LEAD_PIXELS:
                lead = -MAX_LEAD_PIXELS
            predicted = marker_center + lead
    previous_marker_center = marker_center
    previous_marker_time = now
    return predicted


def after_hit():
    # 命中後重置：下一個黃區要重新看到才算數，速度也重新算
    global last_yellow_seen_time, previous_marker_center
    last_yellow_seen_time = 0.0
    previous_marker_center = None
    time.sleep(0.25)


def handle_qte(screenshot):
    global last_yellow_seen_time, last_yellow_left, last_yellow_right, previous_marker_center
    yellow_left, yellow_right, red_left, red_right = find_yellow_band_and_red_marker(screenshot)

    if SHOW_COLORS:
        if yellow_left is not None or red_left is not None:
            print("    QTE 幀  黃區", yellow_left, "-", yellow_right, " 紅", red_left, "-", red_right)

    # 黃區和浮標都沒有：不是 QTE
    if yellow_left is None and red_left is None:
        previous_marker_center = None
        return False

    # 有浮標但黃區不見了：0.5 秒內看過黃區、而且浮標就在那個黃區的位置 → 黃區被浮標蓋住 = 對齊
    if yellow_left is None:
        marker_center = (red_left + red_right) // 2
        seen_recently = time.time() - last_yellow_seen_time < 0.5
        marker_on_band = (last_yellow_left - COVERED_TOLERANCE) <= marker_center <= (last_yellow_right + COVERED_TOLERANCE)
        if seen_recently and marker_on_band:
            tap(BUTTON_X, BUTTON_Y)
            print("  命中（黃區被浮標蓋住）  上次黃區", last_yellow_left, "-", last_yellow_right, " 浮標", marker_center)
            after_hit()
        return True

    last_yellow_seen_time = time.time()
    last_yellow_left = yellow_left
    last_yellow_right = yellow_right
    log("QTE 中")
    if red_left is None:
        return True

    marker_center = (red_left + red_right) // 2
    predicted_center = predict_marker_center(marker_center)
    if yellow_left <= predicted_center <= yellow_right:
        tap(BUTTON_X, BUTTON_Y)
        print("  命中  黃區", yellow_left, "-", yellow_right, " 浮標", marker_center, " 預判", int(predicted_center))
        after_hit()
    return True


# ---------- 主流程 ----------
def main():
    print("5 秒後開始，切到遊戲釣魚畫面")
    time.sleep(5)

    screen_capturer = mss.MSS()
    casts_done = 0

    while True:
        loop_start_time = time.time()
        screenshot = grab_window(screen_capturer)

        # QTE 前只算這兩塊，省時間
        top_sky_color = average_color_of_patch(screenshot, TOP_SKY_X, TOP_SKY_Y)
        bite_color = average_color_of_patch(screenshot, BITE_BOX_X, BITE_BOX_Y)

        if is_dark(*top_sky_color):
            claim_color = average_color_of_patch(screenshot, CLAIM_SAMPLE_X, CLAIM_SAMPLE_Y)
            if is_green(*claim_color):
                log("小魚結算，點 Claim Now")
                tap(CLAIM_TAP_X, CLAIM_TAP_Y)
            else:
                log("大魚結算，關掉")
                tap(REWARD_DISMISS_X, REWARD_DISMISS_Y)
            time.sleep(1.5)

        elif is_purple(*bite_color):
            log("上鉤，收竿")
            tap(BUTTON_X, BUTTON_Y)
            time.sleep(1.0)

        elif handle_qte(screenshot):
            pass

        else:
            button_color = average_color_of_patch(screenshot, BUTTON_COLOR_SAMPLE_X, BUTTON_COLOR_SAMPLE_Y)
            if is_green(*button_color):
                if casts_done >= MAX_CASTS:
                    break
                casts_done = casts_done + 1
                log("拋竿  第 " + str(casts_done) + " 次")
                tap(BUTTON_X, BUTTON_Y)
                time.sleep(2.0)
            elif SHOW_COLORS:
                loop_milliseconds = int((time.time() - loop_start_time) * 1000)
                log("等待中  本圈 " + str(loop_milliseconds) + " ms  按鈕" + str(button_color) + " 天空" + str(top_sky_color) + " 上鉤框" + str(bite_color))
            else:
                log("等待中")

        time.sleep(LOOP_SLEEP)

    print("已釣", casts_done, "次，結束")


main()