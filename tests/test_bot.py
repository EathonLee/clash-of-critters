import pytest

from fish import config
from fish.bot import DedupLogger, FishingBot
from screen.window_rect import Point
from tests.conftest import FakeScreenshot, FakeWindow


def test_dedup_logger_prints_same_message_once(capsys):
    log = DedupLogger()
    log("a"); log("a"); log("b"); log("a")
    assert capsys.readouterr().out == "a\nb\na\n"


def make_bot(*frames, max_casts=1000):
    window = FakeWindow(frames)
    return FishingBot(window, max_casts), window


def test_small_fish_settlement_claims(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_dark_sky().with_claim_button())
    assert bot.step() is True
    assert window.taps == [config.CLAIM_TAP]
    assert clock.sleeps == [config.SETTLEMENT_SLEEP]
    assert capsys.readouterr().out == "  小魚\n"


def test_big_fish_settlement_dismisses(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_dark_sky())
    bot.step()
    assert window.taps == [config.REWARD_DISMISS]
    assert clock.sleeps == [config.SETTLEMENT_SLEEP]
    assert capsys.readouterr().out == "  大魚\n"


def test_dark_sky_wins_over_bite_and_cast_button(clock):
    bot, window = make_bot(FakeScreenshot().with_dark_sky().with_bite().with_cast_button())
    bot.step()
    assert window.taps == [config.REWARD_DISMISS]


def test_bite_reels_in(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_bite().with_cast_button())
    bot.step()
    assert window.taps == [config.BUTTON]
    assert clock.sleeps == [config.REEL_SLEEP]
    assert capsys.readouterr().out == "  收竿\n"


def test_qte_frame_takes_priority_over_cast_button(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_yellow_band(200, 230).with_cast_button())
    assert bot.step() is True
    assert window.taps == []
    assert clock.sleeps == []
    assert capsys.readouterr().out == "  QTE\n"


def test_green_button_casts_and_counts(clock, capsys):
    bot, window = make_bot(FakeScreenshot().with_cast_button(), FakeScreenshot().with_cast_button())
    assert bot.step() is True and bot.step() is True
    assert bot.casts_done == 2
    assert window.taps == [config.BUTTON, config.BUTTON]
    assert clock.sleeps == [config.CAST_SLEEP, config.CAST_SLEEP]
    assert capsys.readouterr().out == "第 1 次\n第 2 次\n"


def test_stops_when_max_casts_reached(clock):
    bot, window = make_bot(*[FakeScreenshot().with_cast_button() for _ in range(3)], max_casts=2)
    assert bot.step() is True
    assert bot.step() is True
    assert bot.step() is False          # 第三次看到綠色按鈕：不點，回報該停了
    assert bot.casts_done == 2
    assert len(window.taps) == 2


def test_max_casts_only_checked_when_button_is_green(clock):
    bot, window = make_bot(FakeScreenshot().with_bite(), max_casts=0)
    assert bot.step() is True           # 上鉤還是會收竿
    assert window.taps == [config.BUTTON]


def test_waiting_prints_nothing(clock, capsys):
    bot, window = make_bot(FakeScreenshot(), FakeScreenshot())
    bot.step(); bot.step()
    assert window.taps == []
    assert clock.sleeps == []
    assert capsys.readouterr().out == ""


def test_waiting_with_show_colors_prints_colors(clock, monkeypatch, capsys):
    monkeypatch.setattr(config, "SHOW_COLORS", True)
    bot, _ = make_bot(FakeScreenshot())
    bot.step()
    assert capsys.readouterr().out == (
        "等待中  本圈 0 ms  按鈕(135, 206, 235) 天空(135, 206, 235) 上鉤框(135, 206, 235)\n"
    )


def test_run_sleeps_between_steps_and_stops_on_max_casts(clock):
    bot, window = make_bot(
        FakeScreenshot(),                        # 等待
        FakeScreenshot().with_cast_button(),     # 拋竿 1
        FakeScreenshot().with_cast_button(),     # 達上限 → 停
        max_casts=1,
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
        "第 1 次",
        "  QTE",
        "  命中",
        "  收竿",
        "  小魚",
    ]


@pytest.fixture
def fake_game(clock, monkeypatch, tmp_path):
    """讓 main() 可以跑：假的 .env、假的截圖來源、記錄點擊。"""
    import mss
    import pyautogui

    from fish.layout import desktop_profile
    from tests.conftest import GREEN

    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("WINDOW_LEFT=516\nWINDOW_TOP=51\nWINDOW_RIGHT=981\nWINDOW_BOTTOM=860\n")

    # 第一張給 main() 找遊戲畫面範圍用，之後才是機器人每圈看的
    fitted_profile = desktop_profile(FakeScreenshot().with_chrome())

    class Game:
        profile = fitted_profile
        frames = [
            FakeScreenshot().with_chrome().patch(fitted_profile.button_color_sample, GREEN)
            for _ in range(4)
        ]
        regions = []
        clicks = []

    class FakeMSS:
        def grab(self, region):
            Game.regions.append(region)
            return Game.frames.pop(0)

    monkeypatch.setattr(mss, "MSS", FakeMSS)
    monkeypatch.setattr(pyautogui, "click", lambda x, y: Game.clicks.append((x, y)))
    return Game


def test_main_takes_cast_count_from_argument(clock, fake_game, capsys):
    import pyautogui
    from fish import bot as bot_module

    bot_module.main(["2"])

    assert clock.sleeps[0] == config.START_DELAY
    assert fake_game.regions[0] == {"left": 516, "top": 51, "width": 465, "height": 809}
    assert pyautogui.FAILSAFE is True and pyautogui.PAUSE == 0
    button = fake_game.profile.button
    assert fake_game.clicks == [(516 + button.x, 51 + button.y)] * 2
    assert capsys.readouterr().out == (
        "5 秒後開始\n第 1 次\n第 2 次\n共 2 次\n"
    )


def test_main_casts_once_without_argument(fake_game, capsys):
    from fish import bot as bot_module

    bot_module.main([])

    assert len(fake_game.clicks) == 1
    assert capsys.readouterr().out.endswith("共 1 次\n")


@pytest.mark.parametrize("argv", [["abc"], ["0"], ["-1"], ["1.5"], ["3", "4"], ["measure"]])
def test_main_rejects_bad_arguments(fake_game, argv):
    from fish import bot as bot_module

    with pytest.raises(SystemExit) as error:
        bot_module.main(argv)
    assert "uv run fish" in str(error.value)
    assert fake_game.clicks == []


def test_main_stops_when_window_shows_no_game(fake_game):
    from fish import bot as bot_module
    from tests.conftest import CHROME

    fake_game.frames[:] = [FakeScreenshot(fill=CHROME)]
    with pytest.raises(SystemExit) as error:
        bot_module.main([])
    assert "uv run measure" in str(error.value)
    assert fake_game.clicks == []


def test_bot_with_fitted_profile_samples_pixels_and_taps_window_points(clock):
    # Retina：截圖像素是視窗座標的兩倍，取色用像素、點擊要換回視窗座標
    from fish.layout import desktop_profile

    shot = FakeScreenshot(width=930, height=1618).with_chrome(title_bar=72, sidebar=60)
    profile = desktop_profile(shot)
    shot.patch(profile.button_color_sample, (50, 200, 60))
    window = FakeWindow([shot])           # 視窗座標是 465 x 809
    bot = FishingBot(window, 5, profile=profile)
    assert bot.step() is True
    assert window.taps == [Point(round(profile.button.x / 2), round(profile.button.y / 2))]
