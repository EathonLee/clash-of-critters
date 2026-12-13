"""把 config.py 裡「基準視窗」的座標，換算成目前視窗大小下的實際座標。"""

from dataclasses import dataclass

from screen.game_area import GameArea
from screen.window_rect import Point

from . import config


@dataclass(frozen=True)
class Layout:
    """釣魚用到的所有位置和像素長度（視窗內座標），已依視窗大小縮放。"""

    button: Point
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
    max_lead_pixels: float
    covered_tolerance: int

    @classmethod
    def reference(cls) -> "Layout":
        """視窗剛好是基準大小時的版面：config.py 的數字原封不動。"""
        return cls(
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
            max_lead_pixels=config.MAX_LEAD_PIXELS,
            covered_tolerance=config.COVERED_TOLERANCE,
        )

    @classmethod
    def for_game_area(cls, area: GameArea) -> "Layout":
        """遊戲畫面等比縮放：用寬度算倍率，位置從遊戲畫面左上角算起。"""
        scale = area.width / config.REFERENCE_GAME_WIDTH

        def x_of(reference_x: int) -> int:
            return area.left + round((reference_x - config.REFERENCE_GAME_LEFT) * scale)

        def y_of(reference_y: int) -> int:
            return area.top + round((reference_y - config.REFERENCE_GAME_TOP) * scale)

        def point(reference: Point) -> Point:
            return Point(x_of(reference.x), y_of(reference.y))

        return cls(
            button=point(config.BUTTON),
            button_color_sample=point(config.BUTTON_COLOR_SAMPLE),
            bite_box=point(config.BITE_BOX),
            top_sky=point(config.TOP_SKY),
            claim_sample=point(config.CLAIM_SAMPLE),
            claim_tap=point(config.CLAIM_TAP),
            reward_dismiss=point(config.REWARD_DISMISS),
            qte_bar_y=y_of(config.QTE_BAR_Y),
            qte_bar_left=x_of(config.QTE_BAR_LEFT),
            qte_bar_right=x_of(config.QTE_BAR_RIGHT),
            min_band_width=max(1, round(config.MIN_BAND_WIDTH * scale)),
            max_lead_pixels=config.MAX_LEAD_PIXELS * scale,
            covered_tolerance=max(1, round(config.COVERED_TOLERANCE * scale)),
        )
