import csv

import pytest

from explore import config
from explore.battle_log import BattleLog
from explore.bot import ExploreBot
from screen.text_reader import TextLine
from screen.window_rect import Point
from tests import explore_frames as frames
from tests.conftest import FakeWindow

WIDTH, HEIGHT = 465, 809   # FakeWindow 的視窗大小


def point(position):
    return Point(round(position[0] * WIDTH), round(position[1] * HEIGHT))


ADVANCE = point((0.5, 0.84))   # 「前進」兩個字的位置往上一點
NEUTRAL = point(config.NEUTRAL_TAP)


class Game:
    """假的遊戲：每圈吐出一組事先準備好的文字。"""

    def __init__(self, clock, tmp_path, max_torches=100):
        self.clock = clock
        clock.advance(100)   # 讓啟動時間不要卡在各種「等一下」的門檻內
        self.screens = []
        self.saved = []
        self.window = FakeWindow()
        self.log_path = tmp_path / "battles.csv"
        self.bot = ExploreBot(
            self.window,
            max_torches,
            BattleLog(self.log_path),
            read_text=lambda screenshot: self.screens.pop(0),
            save_screenshot=lambda screenshot, path: self.saved.append(path),
        )

    def show(self, lines, wait=10.0):
        """顯示一個畫面並跑一圈。wait：這圈之前先過幾秒（預設夠久，各種等待都已過）。"""
        self.clock.advance(wait)
        self.window.frames.append(object())
        self.screens.append(lines)
        return self.bot.step()

    def battle_rows(self):
        with self.log_path.open() as file:
            return list(csv.reader(file))[1:]


@pytest.fixture(autouse=True)
def decision_rules(monkeypatch):
    """測試不跟著 config.py 目前調的數值跑：固定用「勝率 50 以上才打、有增益就打」。"""
    monkeypatch.setattr(config, "ALWAYS_FIGHT", False)
    monkeypatch.setattr(config, "MIN_WIN_RATE_TO_FIGHT", 50)
    monkeypatch.setattr(config, "ALWAYS_FIGHT_WITH_BUFF", True)


@pytest.fixture
def game(clock, tmp_path):
    return Game(clock, tmp_path)


def test_advance_taps_button(game, capsys):
    assert game.show(frames.ADVANCE_LAYER_1) is True      # 剛到這一層：先等寶藏畫面有沒有要跳出來
    assert game.window.taps == []
    assert game.show(frames.ADVANCE_LAYER_1) is True
    assert game.window.taps == [ADVANCE]
    assert game.clock.sleeps == [config.AFTER_TAP_SLEEP]
    assert capsys.readouterr().out == "第 1 層\n"


def test_advance_waits_after_arriving_at_new_layer(game):
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER, wait=0.2)   # 剛到新的一層：寶藏畫面可能還沒跳出來
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER, wait=0.2)
    assert game.window.taps == [ADVANCE]
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER, wait=config.LAYER_SETTLE_SECONDS)
    assert game.window.taps == [ADVANCE, ADVANCE]


def test_unknown_screen_just_waits(game):
    assert game.show(frames.WALKING_LAYER_4, wait=1) is True
    assert game.window.taps == []
    assert game.bot.layer == 4


def test_fights_when_win_rate_reaches_threshold_and_logs_win(game, capsys):
    game.show(frames.ENCOUNTER_50)
    assert game.window.taps == [point((0.73, 0.77))]
    assert not game.log_path.exists()          # 還不知道勝負
    game.show(frames.VICTORY, wait=2)
    game.show(frames.VICTORY, wait=0.3)        # 同一場只記一次
    assert [row[1:] for row in game.battle_rows()] == [["7", "50", "0", "戰鬥", "勝", ""]]
    assert capsys.readouterr().out == "第 7 層 酒鬼臭臭 50% 戰鬥\n  勝\n"


def test_fight_lost_logs_how_many_treasures_were_taken(game, capsys):
    game.show(frames.ENCOUNTER_90)
    game.show(frames.DEFEAT, wait=2)
    assert [row[1:] for row in game.battle_rows()] == [["4", "90", "0", "戰鬥", "敗", "1"]]
    assert "  敗，丟 1 個\n" in capsys.readouterr().out


def test_retreats_below_threshold_and_logs_once(game, capsys):
    game.show(frames.ENCOUNTER_40)
    game.show(frames.ENCOUNTER_40, wait=0.3)   # 點了還沒反應：再點一次，但只記一筆
    assert game.window.taps == [point((0.26, 0.78)), point((0.26, 0.78))]
    assert [row[1:] for row in game.battle_rows()] == [["9", "40", "0", "撤離", "", ""]]
    assert capsys.readouterr().out == "第 9 層 水手臭臭 40% 撤離\n"


def test_never_retreats_while_holding_a_buff(game, capsys):
    game.show(frames.BUFF)
    game.show(frames.ENCOUNTER_40)
    assert game.window.taps[-1] == point((0.73, 0.78))          # 戰鬥，不是撤離
    assert "第 9 層 水手臭臭 40% 戰鬥（有增益）\n" in capsys.readouterr().out
    game.show(frames.VICTORY, wait=2)
    assert [row[1:] for row in game.battle_rows()] == [["9", "40", "0", "戰鬥", "勝", ""]]


def test_buff_is_used_up_by_the_next_treasure(game):
    game.show(frames.BUFF)
    game.show(frames.TREASURE)
    game.show(frames.ENCOUNTER_40)
    assert game.window.taps[-1] == point((0.26, 0.78))          # 增益用掉了，照勝率撤離


def test_buff_does_not_carry_over_to_the_next_run(game):
    game.show(frames.BUFF)
    game.show(frames.RUN_END_AFTER_DEFEAT)
    game.show(frames.LOBBY)
    game.show(frames.LOBBY, wait=config.LOBBY_SETTLE_SECONDS)
    game.show(frames.ENCOUNTER_40)
    assert game.window.taps[-1] == point((0.26, 0.78))


def test_buff_rule_can_be_turned_off(game, monkeypatch):
    monkeypatch.setattr(config, "ALWAYS_FIGHT_WITH_BUFF", False)
    game.show(frames.BUFF)
    game.show(frames.ENCOUNTER_40)
    assert game.window.taps[-1] == point((0.26, 0.78))


def test_threshold_is_configurable(game, monkeypatch):
    monkeypatch.setattr(config, "MIN_WIN_RATE_TO_FIGHT", 40)
    game.show(frames.ENCOUNTER_40)
    assert game.window.taps == [point((0.73, 0.78))]


def test_unreadable_win_rate_does_nothing(game, capsys):
    game.show([TextLine("我方勝率", 0.73, 0.87)])
    assert game.window.taps == []
    assert "讀不到勝率" in capsys.readouterr().out


def test_after_victory_waits_for_treasure_popup_before_advancing(game):
    game.show(frames.ENCOUNTER_90)
    game.show(frames.VICTORY, wait=2)
    taps_before = len(game.window.taps)
    advance_same_layer = [TextLine("探險第4層", 0.5, 0.03), TextLine("1倍場", 0.5, 0.07), TextLine("前進", 0.5, 0.87)]
    game.show(advance_same_layer, wait=0.5)
    assert len(game.window.taps) == taps_before              # 寶藏畫面還沒跳，先不前進
    game.show(frames.TREASURE, wait=0.5)
    game.show(advance_same_layer, wait=0.5)
    assert game.window.taps[taps_before:] == [NEUTRAL, ADVANCE]


def test_after_victory_advances_anyway_if_no_popup_shows_up(game):
    game.show(frames.ENCOUNTER_90)
    game.show(frames.VICTORY, wait=2)
    advance_same_layer = [TextLine("探險第4層", 0.5, 0.03), TextLine("1倍場", 0.5, 0.07), TextLine("前進", 0.5, 0.87)]
    game.show(advance_same_layer, wait=config.VICTORY_SETTLE_SECONDS)
    assert game.window.taps[-1] == ADVANCE


def test_treasure_popup_is_dismissed_and_counted_once(game, capsys):
    game.show(frames.TREASURE)
    game.show(frames.TREASURE, wait=0.3)
    assert game.window.taps == [NEUTRAL, NEUTRAL]
    assert game.bot.bag_count == 1
    assert capsys.readouterr().out == "  寶藏 C古代盛裝 1421\n"


def test_tripled_super_rare_counts_three(game, capsys):
    game.show(frames.TREASURE)                 # 辨識有時會先把超稀有認成一般寶藏
    game.show(frames.SUPER_RARE_FIRST, wait=0.3)
    game.show(frames.SUPER_RARE_TRIPLE, wait=0.3)
    game.show(frames.SUPER_RARE_TRIPLE, wait=0.3)
    assert game.bot.bag_count == 3
    assert capsys.readouterr().out == "  寶藏 C古代盛裝 1421\n  寶藏 B 荷魯斯之眼 ×3\n"
    assert game.window.taps == [NEUTRAL] * 4


def test_bag_count_is_recorded_with_battles(game):
    game.show(frames.TREASURE)
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.TREASURE)
    game.show(frames.ENCOUNTER_40)
    assert game.battle_rows()[0][3] == "2"


def test_buff_taps_accept_button(game, capsys):
    game.show(frames.BUFF)
    assert game.window.taps == [point((0.5, 0.93))]
    assert capsys.readouterr().out == "  增益 好事成雙\n"


def test_run_end_waits_for_button_then_counts_run_once(game, capsys):
    game.show(frames.RUN_END_ANIMATING)
    assert game.window.taps == [] and game.bot.runs_done == 0
    game.show(frames.RUN_END_AFTER_DEFEAT, wait=0.3)
    game.show(frames.RUN_END_AFTER_DEFEAT, wait=0.3)   # 點了還沒反應：再點，但不重複算
    assert game.window.taps == [point((0.5, 0.92))] * 2
    assert (game.bot.runs_done, game.bot.total_income) == (1, 5472)
    assert capsys.readouterr().out == "第 1 局結束：收益 5472，10 秒\n"


def test_run_end_closes_a_fight_whose_result_was_missed(game):
    game.show(frames.ENCOUNTER_50)
    game.show(frames.RUN_END_AFTER_DEFEAT)
    assert [row[4:] for row in game.battle_rows()] == [["戰鬥", "不明", ""]]


def test_reward_popup_is_dismissed(game):
    game.show(frames.REWARD)
    assert game.window.taps == [NEUTRAL]


def test_lobby_waits_for_reward_popup_before_starting(game, capsys):
    assert game.show(frames.LOBBY) is True
    assert game.window.taps == []                               # 剛看到準備介面：先等
    game.show(frames.REWARD, wait=1)
    game.show(frames.LOBBY, wait=1)                             # 關掉獎勵後重新等
    assert game.window.taps == [NEUTRAL]
    game.show(frames.LOBBY, wait=config.LOBBY_SETTLE_SECONDS)
    assert game.window.taps == [NEUTRAL, point((0.56, 0.86))]
    assert "第 1 局\n" in capsys.readouterr().out


def test_stops_at_lobby_when_torches_are_used_up(clock, tmp_path):
    game = Game(clock, tmp_path, max_torches=1)
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.RUN_END_AFTER_DEFEAT)
    game.window.taps.clear()
    assert game.show(frames.LOBBY) is True
    assert game.show(frames.LOBBY, wait=config.LOBBY_SETTLE_SECONDS) is False
    assert game.window.taps == []                               # 沒有再按去探險


def test_each_layer_costs_one_torch_even_if_tapped_twice(game):
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.ADVANCE_LAYER_1)
    game.show(frames.ADVANCE_LAYER_1, wait=0.3)                 # 點了還沒反應：再點，但不重複算
    assert game.window.taps == [ADVANCE, ADVANCE] and game.bot.torches_used == 1
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER)
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER)
    assert game.bot.torches_used == 2


def test_stops_mid_run_when_torches_are_used_up(clock, tmp_path, capsys):
    game = Game(clock, tmp_path, max_torches=1)
    game.show(frames.ADVANCE_LAYER_1)
    assert game.show(frames.ADVANCE_LAYER_1) is True
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER)
    assert game.show(frames.ADVANCE_LAYER_6_WITH_BANNER) is False
    assert game.window.taps == [ADVANCE] and game.bot.torches_used == 1
    assert "火把額度用完，停在第 6 層" in capsys.readouterr().out


def test_advance_costs_as_many_torches_as_the_multiplier(clock, tmp_path):
    game = Game(clock, tmp_path, max_torches=7)
    five_times = [TextLine("探險第1層", 0.5, 0.03), TextLine("5倍場", 0.5, 0.07), TextLine("前進", 0.5, 0.87)]
    game.show(five_times)
    assert game.show(five_times) is True
    assert game.bot.torches_used == 5
    next_layer = [TextLine("探險第2層", 0.5, 0.03)] + five_times[1:]
    game.show(next_layer)
    assert game.show(next_layer) is False                       # 剩 2 支，不夠 5 倍場再前進一次
    assert game.window.taps == [ADVANCE]


def test_retreat_gives_back_the_last_advance(game, monkeypatch):
    monkeypatch.setattr(config, "MIN_WIN_RATE_TO_FIGHT", 50)
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER)
    game.show(frames.ADVANCE_LAYER_6_WITH_BANNER)
    assert game.bot.torches_used == 1
    game.show(frames.ENCOUNTER_40)
    game.show(frames.ENCOUNTER_40, wait=0.3)                    # 再點一次也只退一次
    assert game.bot.torches_used == 0


def test_retreat_without_an_advance_of_our_own_gives_nothing_back(game, monkeypatch):
    monkeypatch.setattr(config, "MIN_WIN_RATE_TO_FIGHT", 50)
    game.show(frames.ENCOUNTER_40)                              # 從遭遇畫面啟動：那次前進不是機器人按的
    assert game.bot.torches_used == 0


def test_second_run_starts_with_empty_bag(game):
    game.show(frames.TREASURE)
    game.show(frames.RUN_END_AFTER_RETREAT)
    game.show(frames.LOBBY)
    assert game.show(frames.LOBBY, wait=config.LOBBY_SETTLE_SECONDS) is True
    assert game.bot.bag_count == 0 and game.bot.runs_done == 1
    game.show(frames.RUN_END_AFTER_DEFEAT)
    assert (game.bot.runs_done, game.bot.total_income) == (2, 13449 + 5472)


def test_stuck_on_unknown_screen_saves_screenshot_and_stops(game, capsys):
    game.show(frames.ADVANCE_LAYER_1)
    assert game.show(frames.BLANK, wait=config.STUCK_SECONDS - 2) is True
    assert game.show(frames.BLANK, wait=5) is False
    assert len(game.saved) == 1 and game.saved[0].parent.name == config.LOG_DIRECTORY
    assert "認不出畫面，停止" in capsys.readouterr().out


def test_timing_rows_record_each_step_and_can_be_saved(game, tmp_path):
    game.show(frames.WALKING_LAYER_4, wait=1)
    game.show(frames.TREASURE, wait=2)
    assert game.bot.timing_rows == [[1.0, "認不出來", 4, 0, ""], [3.0, "獲得寶藏", "", 0, "點"]]
    path = tmp_path / "logs" / "timing.csv"
    game.bot.save_timing(path)
    with path.open() as file:
        rows = list(csv.reader(file))
    assert rows[0] == ["秒", "畫面", "層", "截圖加讀字毫秒", "點擊"]
    assert rows[1:] == [["1.0", "認不出來", "4", "0", ""], ["3.0", "獲得寶藏", "", "0", "點"]]


def test_run_loops_until_step_says_stop(clock, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOBBY_SETTLE_SECONDS", 0)
    game = Game(clock, tmp_path, max_torches=1)
    game.bot.torches_used = 1
    game.window.frames = [object(), object()]
    game.screens = [frames.BLANK, frames.LOBBY]
    game.bot.run()
    assert game.window.frames == [] and clock.sleeps == [config.LOOP_SLEEP]


@pytest.mark.parametrize("argv", [[], ["abc"], ["0"], ["-1"], ["1.5"], ["3", "4"]])
def test_main_rejects_bad_arguments(argv):
    from explore import bot as bot_module

    with pytest.raises(SystemExit) as error:
        bot_module.main(argv)
    assert "uv run explore" in str(error.value)
