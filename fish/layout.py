"""桌面模式：把遊戲原生座標的 profile，換算到截圖裡實際的遊戲畫面上。

視窗多大都能用：找出遊戲畫面在截圖裡的範圍後，位置和像素門檻都等比換算。
"""

from dataclasses import replace

from screen.game_area import GameArea, find_game_area
from screen.window import Screenshot
from screen.window_rect import Point

from . import config
from .profiles import BACKGROUND, FishProfile


def fit_profile_to_game_area(profile: FishProfile, area: GameArea, screenshot_size: tuple[int, int]) -> FishProfile:
    """回傳座標改成「截圖像素」的 profile（reference 就是截圖大小）。

    遊戲畫面的長寬比固定、貼齊視窗底部；BlueStacks 標題列下面偶爾多出來的一條不算。
    """
    reference_width, reference_height = profile.reference
    scale = area.width / reference_width
    game_height = round(reference_height * scale)
    game_top = area.bottom - game_height
    if game_top < area.top:               # 量到的範圍比遊戲畫面矮：就照量到的算
        game_top = area.top
        game_height = area.height
    scale_y = game_height / reference_height

    def x_of(x: int) -> int:
        return area.left + round(x * scale)

    def y_of(y: int) -> int:
        return game_top + round(y * scale_y)

    def point(reference_point: Point) -> Point:
        return Point(x_of(reference_point.x), y_of(reference_point.y))

    return replace(
        profile,
        reference=screenshot_size,
        button=point(profile.button),
        button_color_sample=point(profile.button_color_sample),
        bite_box=point(profile.bite_box),
        top_sky=point(profile.top_sky),
        claim_sample=point(profile.claim_sample),
        claim_tap=point(profile.claim_tap),
        reward_dismiss=point(profile.reward_dismiss),
        qte_bar_y=y_of(profile.qte_bar_y),
        qte_bar_left=x_of(profile.qte_bar_left),
        qte_bar_right=x_of(profile.qte_bar_right),
        min_band_width=max(1, round(profile.min_band_width * scale)),
        covered_tolerance=max(1, round(profile.covered_tolerance * scale)),
        max_lead_pixels=max(1, round(profile.max_lead_pixels * scale)),
    )


def desktop_profile(screenshot: Screenshot) -> FishProfile:
    """桌面模式實際用的 profile：遊戲原生座標換算到這張截圖。找不到遊戲畫面會丟 ValueError。"""
    native = replace(BACKGROUND, name="桌面", lead_seconds=config.LEAD_SECONDS)
    area = find_game_area(screenshot)
    return fit_profile_to_game_area(native, area, (screenshot.width, screenshot.height))
