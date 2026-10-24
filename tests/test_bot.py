import pytest

from fishing_bot import config
from fishing_bot.bot import DedupLogger, FishingBot
from tests.conftest import FakeScreenshot, FakeWindow


def test_dedup_logger_prints_same_message_once(capsys):
    log = DedupLogger()
    log("a"); log("a"); log("b"); log("a")
    assert capsys.readouterr().out == "a\nb\na\n"


def make_bot(*frames):
    window = FakeWindow(frames)
    return FishingBot(window), window


def test_small_fish_settlement_claims(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_dark_sky().with_claim_button())
    assert bot.step() is True
    assert window.taps == [config.CLAIM_TAP]
    assert clock.sleeps == [config.SETTLEMENT_SLEEP]
    assert capsys.readouterr().out == "小魚結算，點 Claim Now\n"


def test_big_fish_settlement_dismisses(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_dark_sky())
    bot.step()
    assert window.taps == [config.REWARD_DISMISS]
    assert clock.sleeps == [config.SETTLEMENT_SLEEP]
    assert capsys.readouterr().out == "大魚結算，關掉\n"


def test_dark_sky_wins_over_bite_and_cast_button(clock):
    bot, window = make_bot(FakeScreenshot().with_dark_sky().with_bite().with_cast_button())
    bot.step()
    assert window.taps == [config.REWARD_DISMISS]


def test_bite_reels_in(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_bite().with_cast_button())
    bot.step()
    assert window.taps == [config.BUTTON]
    assert clock.sleeps == [config.REEL_SLEEP]
    assert capsys.readouterr().out == "上鉤，收竿\n"


def test_qte_frame_takes_priority_over_cast_button(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_yellow_band(200, 230).with_cast_button())
    assert bot.step() is True
    assert window.taps == []
    assert clock.sleeps == []
    assert capsys.readouterr().out == "QTE 中\n"


def test_green_button_casts_and_counts(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_cast_button(), FakeScreenshot().with_cast_button())
    assert bot.step() is True and bot.step() is True
    assert bot.casts_done == 2
    assert window.taps == [config.BUTTON, config.BUTTON]
    assert clock.sleeps == [config.CAST_SLEEP, config.CAST_SLEEP]
    assert capsys.readouterr().out == "拋竿  第 1 次\n拋竿  第 2 次\n"


def test_stops_when_max_casts_reached(clock, monkeypatch):
    monkeypatch.setattr(config, "MAX_CASTS", 2)
    bot, window = make_bot(*[FakeScreenshot().with_cast_button() for _ in range(3)])
    assert bot.step() is True
    assert bot.step() is True
    assert bot.step() is False          # 第三次看到綠色按鈕：不點，回報該停了
    assert bot.casts_done == 2
    assert len(window.taps) == 2


def test_max_casts_only_checked_when_button_is_green(clock, monkeypatch):
    monkeypatch.setattr(config, "MAX_CASTS", 0)
    bot, window = make_bot(FakeScreenshot().with_bite())
    assert bot.step() is True           # 上鉤還是會收竿
    assert window.taps == [config.BUTTON]


def test_waiting_logs_once(clock, capsys):
    bot, window = make_bot(FakeScreenshot(), FakeScreenshot())
    bot.step(); bot.step()
    assert window.taps == []
    assert clock.sleeps == []
    assert capsys.readouterr().out == "等待中\n"


def test_waiting_with_show_colors_prints_colors(clock, monkeypatch, capsys):
    monkeypatch.setattr(config, "SHOW_COLORS", True)
    bot, _ = make_bot(FakeScreenshot())
    bot.step()
    assert capsys.readouterr().out == (
        "等待中  本圈 0 ms  按鈕(135, 206, 235) 天空(135, 206, 235) 上鉤框(135, 206, 235)\n"
    )


def test_run_sleeps_between_steps_and_stops_on_max_casts(clock, monkeypatch):
    monkeypatch.setattr(config, "MAX_CASTS", 1)
    bot, window = make_bot(
        FakeScreenshot(),                        # 等待
        FakeScreenshot().with_cast_button(),     # 拋竿 1
        FakeScreenshot().with_cast_button(),     # 達上限 → 停
    )
    bot.run()
    assert window.frames == []
    assert window.taps == [config.BUTTON]
    assert clock.sleeps == [config.LOOP_SLEEP, config.CAST_SLEEP, config.LOOP_SLEEP]


def test_full_cycle(clock, capsys):
    """拋竿 → 等待 → QTE 命中 → 上鉤收竿 → 結算 Claim。"""
    bot, window = make_bot(
        FakeScreenshot().with_cast_button(),
        FakeScreenshot(),
        FakeScreenshot().with_yellow_band(200, 230).with_marker(150, 152),
        FakeScreenshot().with_yellow_band(200, 230).with_marker(210, 212),
        FakeScreenshot().with_bite(),
        FakeScreenshot().with_dark_sky().with_claim_button(),
    )
    for _ in range(6):
        assert bot.step() is True
    assert window.taps == [config.BUTTON, config.BUTTON, config.BUTTON, config.CLAIM_TAP]
    assert capsys.readouterr().out.splitlines() == [
        "拋竿  第 1 次",
        "等待中",
        "QTE 中",
        "  命中  黃區 200 - 230  浮標 211  預判 211",
        "上鉤，收竿",
        "小魚結算，點 Claim Now",
    ]


def test_main_loads_env_configures_and_reports(clock, monkeypatch, tmp_path, capsys):
    import mss
    import pyautogui
    from fishing_bot import bot as bot_module

    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("WINDOW_LEFT=516\nWINDOW_TOP=51\nWINDOW_RIGHT=981\nWINDOW_BOTTOM=860\n")
    monkeypatch.setattr(config, "MAX_CASTS", 0)
    frames = [FakeScreenshot().with_cast_button()]
    regions = []

    class FakeMSS:
        def grab(self, region):
            regions.append(region)
            return frames.pop(0)

    monkeypatch.setattr(mss, "MSS", FakeMSS)
    monkeypatch.setattr(pyautogui, "click", lambda x, y: pytest.fail("should not click"))

    bot_module.main()

    assert clock.sleeps == [config.START_DELAY]
    assert regions == [{"left": 516, "top": 51, "width": 465, "height": 809}]
    assert pyautogui.FAILSAFE is True and pyautogui.PAUSE == 0
    assert capsys.readouterr().out == "5 秒後開始，切到遊戲釣魚畫面\n已釣 0 次，結束\n"
