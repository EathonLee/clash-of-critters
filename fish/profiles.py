"""釣魚在兩種模式下的座標和像素門檻。

BACKGROUND：遊戲原生 1080x1920 像素的座標，從 clash-of-crittersfishing 實機校準搬過來。
    背景模式直接用；桌面模式也用這一套，由 layout.py 換算到視窗裡的遊戲畫面（視窗多大都行）。
DESKTOP：465x809 視窗的舊座標（數值在 config.py），實際執行已經不用，只剩測試當預設值。
像素門檻（黃區最窄寬度、被蓋住容許、預判上限）跟著解析度放大約 2.3 倍。
"""

from dataclasses import dataclass

from screen.window import Reference
from screen.window_rect import Point

from . import config


@dataclass(frozen=True)
class FishProfile:
    name: str
    reference: Reference          # 下面座標所用的基準尺寸

    button: Point                 # 拋竿／收竿按鈕
    button_color_sample: Point
    bite_box: Point
    top_sky: Point
    claim_sample: Point
    claim_tap: Point
    reward_dismiss: Point

    qte_bar_y: int
    qte_bar_left: int
    qte_bar_right: int

    min_band_width: int
    covered_tolerance: int
    max_lead_pixels: int
    lead_seconds: float           # 串流延遲不同，背景模式可能要另外調


DESKTOP = FishProfile(
    name="桌面",
    reference=(465, 809),
    button=config.BUTTON,
    button_color_sample=config.BUTTON_COLOR_SAMPLE,
    bite_box=config.BITE_BOX,
    top_sky=config.TOP_SKY,
    claim_sample=config.CLAIM_SAMPLE,
    claim_tap=config.CLAIM_TAP,
    reward_dismiss=config.REWARD_DISMISS,
    qte_bar_y=config.QTE_BAR_Y,
    qte_bar_left=config.QTE_BAR_LEFT,
    qte_bar_right=config.QTE_BAR_RIGHT,
    min_band_width=config.MIN_BAND_WIDTH,
    covered_tolerance=config.COVERED_TOLERANCE,
    max_lead_pixels=config.MAX_LEAD_PIXELS,
    lead_seconds=config.LEAD_SECONDS,
)

BACKGROUND = FishProfile(
    name="背景",
    reference=(1080, 1920),
    button=Point(500, 1590),
    button_color_sample=Point(450, 1490),
    bite_box=Point(302, 1199),
    top_sky=Point(50, 160),
    claim_sample=Point(697, 1728),
    claim_tap=Point(504, 1728),
    reward_dismiss=Point(500, 1638),
    qte_bar_y=1288,               # 黃區 y 1276–1309、浮標 1250–1294 的共同區間；原本 1310 剛好落在黃區下緣外
    qte_bar_left=255,
    qte_bar_right=820,            # 浮標最右會跑到 x≈811
    min_band_width=28,
    covered_tolerance=35,
    max_lead_pixels=35,
    lead_seconds=0.06,
)
