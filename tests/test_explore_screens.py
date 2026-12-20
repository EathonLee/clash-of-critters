import pytest

from explore import config
from explore.screens import ScreenKind, classify, only_han
from screen.text_reader import TextLine
from tests import explore_frames as frames


def test_only_han_drops_symbols_and_digits():
    assert only_han("•去探險！") == "去探險"
    assert only_han("前進/ 47") == "前進"


def test_lobby_taps_the_start_button_text():
    screen = classify(frames.LOBBY)
    assert screen.kind is ScreenKind.LOBBY
    assert screen.tap == (0.56, 0.86)


def test_advance_reads_layer_and_taps_button_center():
    screen = classify(frames.ADVANCE_LAYER_1)
    assert (screen.kind, screen.layer) == (ScreenKind.ADVANCE, 1)
    assert screen.tap == pytest.approx((0.5, 0.84))       # 「前進」兩個字往上一點，按鈕中心


@pytest.mark.parametrize("title, layer", [
    ("Adventure Stagel", 1),
    ("Adventure Stage I", 1),
    ("Adventure Stage 1", 1),
    ("Stage 1l", 11),
    ("Adventure Stage12", 12),
])
def test_english_advance_reads_stage_even_when_vision_confuses_one(title, layer):
    lines = frames.lines((title, 0.5, 0.03), ("50x", 0.5, 0.08), ("Advance", 0.5, 0.86), ("1573", 0.51, 0.9))
    screen = classify(lines)
    assert (screen.kind, screen.layer) == (ScreenKind.ADVANCE, layer)
    assert screen.tap == pytest.approx((0.5, 0.83))


def test_english_advance_requires_stage_and_button():
    stage = TextLine("Adventure Stagel", 0.5, 0.03)
    button = TextLine("Advance", 0.5, 0.86)
    assert classify([stage]).tap is None
    assert classify([button]).tap is None
    assert classify([TextLine("Stage Info", 0.5, 0.03), button]).tap is None


def test_advance_uses_configured_button_when_text_is_glued_to_something():
    lines = [TextLine("探險第6層", 0.5, 0.03), TextLine("1倍場", 0.5, 0.07), TextLine("前進 39", 0.5, 0.93)]
    assert classify(lines).tap == config.ADVANCE_BUTTON


def test_advance_with_midway_banner():
    screen = classify(frames.ADVANCE_LAYER_6_WITH_BANNER)
    assert (screen.kind, screen.layer) == (ScreenKind.ADVANCE, 6)


def test_walking_animation_is_unknown_but_still_reports_layer():
    screen = classify(frames.WALKING_LAYER_4)
    assert (screen.kind, screen.layer, screen.tap) == (ScreenKind.UNKNOWN, 4, None)


def test_blank_frame_is_unknown():
    assert classify(frames.BLANK).kind is ScreenKind.UNKNOWN


@pytest.mark.parametrize("lines, win_rate, layer, name", [
    (frames.ENCOUNTER_90, 90, 4, "雙頭臭臭"),
    (frames.ENCOUNTER_50, 50, 7, "酒鬼臭臭"),
    (frames.ENCOUNTER_40, 40, 9, "水手臭臭"),
])
def test_encounter_reads_win_rate_and_buttons(lines, win_rate, layer, name):
    screen = classify(lines)
    assert screen.kind is ScreenKind.ENCOUNTER
    assert (screen.win_rate, screen.layer, screen.label) == (win_rate, layer, name)
    assert screen.tap[0] > 0.6 and screen.retreat_tap[0] < 0.4      # 戰鬥在右、撤離在左
    assert 0.7 < screen.tap[1] < 0.85 and 0.7 < screen.retreat_tap[1] < 0.85


def test_encounter_falls_back_to_configured_buttons_when_labels_unreadable():
    screen = classify([TextLine("我方勝率 65%", 0.73, 0.87)])
    assert (screen.win_rate, screen.tap, screen.retreat_tap) == (65, config.FIGHT_BUTTON, config.RETREAT_BUTTON)


@pytest.mark.parametrize("text", ["我方勝率", "我方勝率 %", "我方勝率 0%", "我方勝率 250%"])
def test_encounter_with_unreadable_win_rate(text):
    screen = classify([TextLine(text, 0.73, 0.87)])
    assert (screen.kind, screen.win_rate) == (ScreenKind.ENCOUNTER, None)


def test_blocker_text_without_win_rate_is_not_yet_an_encounter():
    lines = [TextLine("探險第4層", 0.5, 0.03), TextLine("1倍場", 0.5, 0.07), TextLine("雙頭臭臭擋住了去路！", 0.48, 0.58)]
    assert classify(lines).kind is ScreenKind.UNKNOWN


def test_victory_and_defeat():
    assert classify(frames.VICTORY).kind is ScreenKind.VICTORY
    defeat = classify(frames.DEFEAT)
    assert (defeat.kind, defeat.lost_count, defeat.tap) == (ScreenKind.DEFEAT, 1, None)


def test_defeat_reads_larger_lost_count():
    screen = classify([TextLine("臭臭奪走了你的 12 個寶藏......", 0.5, 0.28)])
    assert screen.lost_count == 12


def test_treasure_popup():
    screen = classify(frames.TREASURE)
    assert (screen.kind, screen.tap, screen.item_count) == (ScreenKind.TREASURE, config.NEUTRAL_TAP, 1)
    assert screen.label == "C古代盛裝 1421"


def test_number_outside_popup_area_is_not_a_treasure():
    assert classify([TextLine("5472", 0.85, 0.22)]).kind is ScreenKind.UNKNOWN


def test_buff_waits_for_accept_button():
    assert classify(frames.BUFF_BEFORE_BUTTON).kind is ScreenKind.UNKNOWN
    screen = classify(frames.BUFF)
    assert (screen.kind, screen.tap) == (ScreenKind.BUFF, (0.5, 0.93))
    assert screen.label == "好事成雙：下個寶藏獲得3倍物品"


def test_super_rare_counts_multiplied_items():
    first = classify(frames.SUPER_RARE_FIRST)
    assert (first.kind, first.item_count, first.tap) == (ScreenKind.SUPER_RARE, 1, config.NEUTRAL_TAP)
    triple = classify(frames.SUPER_RARE_TRIPLE)
    assert (triple.kind, triple.item_count, triple.label) == (ScreenKind.SUPER_RARE, 3, "B 荷魯斯之眼")
    assert first.label == "B荷魯斯之眼"


def test_run_end_waits_for_accept_button_and_reads_income():
    animating = classify(frames.RUN_END_ANIMATING)
    assert (animating.kind, animating.tap, animating.income) == (ScreenKind.RUN_END, None, 5472)
    defeat = classify(frames.RUN_END_AFTER_DEFEAT)
    assert (defeat.kind, defeat.tap, defeat.income) == (ScreenKind.RUN_END, (0.5, 0.92), 5472)
    retreat = classify(frames.RUN_END_AFTER_RETREAT)
    assert (retreat.kind, retreat.tap, retreat.income) == (ScreenKind.RUN_END, (0.49, 0.93), 13449)


def test_run_end_income_split_into_separate_pieces_on_large_window():
    screen = classify(frames.RUN_END_LARGE_WINDOW)
    assert (screen.kind, screen.income, screen.tap) == (ScreenKind.RUN_END, 13449, (0.47, 0.93))


def test_run_end_recognized_by_income_row_while_title_is_animating():
    screen = classify(frames.RUN_END_LARGE_WINDOW_TITLE_ANIMATING)    # 不能被當成寶藏畫面
    assert (screen.kind, screen.income) == (ScreenKind.RUN_END, 13449)


def test_income_with_thousands_separator():
    screen = classify([TextLine("探險結束", 0.5, 0.07), TextLine("總收益 1,234,567", 0.5, 0.85)])
    assert screen.income == 1234567


def test_reward_popup():
    screen = classify(frames.REWARD)
    assert (screen.kind, screen.tap) == (ScreenKind.REWARD, config.NEUTRAL_TAP)
