from fish import config
from fish.layout import desktop_profile, fit_profile_to_game_area
from fish.profiles import BACKGROUND
from fish.qte import scan_qte_bar
from screen.game_area import GameArea
from screen.window_rect import Point
from tests.conftest import RED, YELLOW, FakeScreenshot


def test_native_size_game_area_keeps_coordinates():
    area = GameArea(left=0, top=0, right=1080, bottom=1920)
    fitted = fit_profile_to_game_area(BACKGROUND, area, (1080, 1920))
    assert fitted == BACKGROUND


def test_scales_into_game_area_anchored_at_the_bottom():
    # 實測 726 x 1280 視窗：遊戲畫面 701 寬，標題列下面有一條不屬於遊戲（偵測到的 top 是 25）
    area = GameArea(left=0, top=25, right=701, bottom=1280)
    fitted = fit_profile_to_game_area(BACKGROUND, area, (726, 1280))
    assert fitted.reference == (726, 1280)
    assert fitted.qte_bar_y == 870                 # 實際黃區 y 866–882、浮標 854–874
    assert (fitted.qte_bar_left, fitted.qte_bar_right) == (166, 532)
    assert fitted.button == Point(325, 1066)
    assert (fitted.min_band_width, fitted.covered_tolerance, fitted.max_lead_pixels) == (18, 23, 23)


def test_game_area_offset_moves_every_point():
    base = fit_profile_to_game_area(BACKGROUND, GameArea(0, 0, 540, 960), (540, 960))
    moved = fit_profile_to_game_area(BACKGROUND, GameArea(7, 0, 547, 965), (600, 965))
    assert moved.button == Point(base.button.x + 7, base.button.y + 5)
    assert moved.qte_bar_left == base.qte_bar_left + 7
    assert moved.min_band_width == base.min_band_width


def test_area_shorter_than_the_game_uses_what_was_measured():
    fitted = fit_profile_to_game_area(BACKGROUND, GameArea(0, 10, 540, 910), (540, 910))
    assert fitted.qte_bar_y == 10 + round(BACKGROUND.qte_bar_y * 900 / 1920)


def test_tiny_window_keeps_lengths_at_least_one_pixel():
    fitted = fit_profile_to_game_area(BACKGROUND, GameArea(0, 0, 18, 32), (18, 32))
    assert fitted.min_band_width >= 1 and fitted.covered_tolerance >= 1 and fitted.max_lead_pixels >= 1


def test_desktop_profile_finds_game_area_and_uses_desktop_lead(monkeypatch):
    monkeypatch.setattr(config, "LEAD_SECONDS", 0.09)
    shot = FakeScreenshot(width=726, height=1280).with_chrome(title_bar=25, sidebar=25)
    profile = desktop_profile(shot)
    assert profile.name == "桌面"
    assert profile.lead_seconds == 0.09
    assert profile.reference == (726, 1280)
    assert profile.qte_bar_y == 870


def test_scan_qte_bar_reads_the_fitted_row_and_width_threshold():
    shot = FakeScreenshot(width=726, height=1280).with_chrome(title_bar=25, sidebar=25)
    profile = desktop_profile(shot)
    shot.hspan(300, 300 + profile.min_band_width - 1, profile.qte_bar_y, YELLOW)
    shot.hspan(400, 410, profile.qte_bar_y, RED)
    frame = scan_qte_bar(shot, profile)
    assert (frame.yellow_band.left, frame.yellow_band.right) == (300, 300 + profile.min_band_width - 1)
    assert (frame.marker.left, frame.marker.right) == (400, 410)

    narrow = FakeScreenshot(width=726, height=1280).with_chrome(title_bar=25, sidebar=25)
    narrow.hspan(300, 300 + profile.min_band_width - 2, profile.qte_bar_y, YELLOW)
    assert scan_qte_bar(narrow, profile).yellow_band is None
