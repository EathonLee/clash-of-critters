import pytest

from fish import config
from fish.qte import QteFrame, QteTracker, Span, scan_qte_bar
from tests.conftest import FakeScreenshot


# ---------- Span ----------
def test_span_width_center_contains():
    span = Span(200, 230)
    assert span.width == 31
    assert span.center == 215
    assert span.contains(200) and span.contains(230)
    assert not span.contains(199) and not span.contains(231)
    assert span.contains(185, tolerance=15) and span.contains(245, tolerance=15)
    assert not span.contains(184, tolerance=15)


# ---------- scan_qte_bar ----------
def test_scan_finds_band_and_marker():
    shot = FakeScreenshot().with_yellow_band(200, 230).with_marker(150, 155)
    assert scan_qte_bar(shot) == QteFrame(Span(200, 230), Span(150, 155))


def test_scan_empty_bar():
    frame = scan_qte_bar(FakeScreenshot())
    assert frame == QteFrame(None, None)
    assert frame.is_empty


@pytest.mark.parametrize("width, kept", [(11, False), (12, True), (19, True)])
def test_scan_drops_bands_narrower_than_min_width(width, kept):
    shot = FakeScreenshot().with_yellow_band(200, 200 + width - 1)
    frame = scan_qte_bar(shot)
    assert (frame.yellow_band is not None) is kept


def test_scan_ignores_pixels_outside_bar_range():
    shot = FakeScreenshot()
    shot.with_yellow_band(config.QTE_BAR_RIGHT, config.QTE_BAR_RIGHT + 40)   # 右端點本身不算
    shot.with_marker(config.QTE_BAR_LEFT - 10, config.QTE_BAR_LEFT - 1)
    shot.hspan(200, 230, config.QTE_BAR_Y + 1, (250, 200, 50))              # 別的列
    assert scan_qte_bar(shot).is_empty


def test_scan_band_spans_from_first_to_last_yellow_pixel():
    shot = FakeScreenshot().with_yellow_band(200, 210).with_yellow_band(220, 230)
    assert scan_qte_bar(shot).yellow_band == Span(200, 230)


# ---------- QteTracker.predict_marker_center ----------
def test_predict_without_history_returns_marker(clock, window):
    tracker = QteTracker(window, lambda m: None)
    assert tracker.predict_marker_center(150) == 150
    assert tracker.previous_marker_center == 150
    assert tracker.previous_marker_time == clock.now


def test_predict_extrapolates_by_lead_seconds(clock, window):
    tracker = QteTracker(window, lambda m: None)
    tracker.predict_marker_center(150)
    clock.advance(0.05)
    # 速度 = 5 / 0.05 = 100 px/s → lead = 6 px
    assert tracker.predict_marker_center(155) == pytest.approx(161)


@pytest.mark.parametrize("delta, expected_lead", [(50, 15), (-50, -15)])
def test_predict_clamps_lead(clock, window, delta, expected_lead):
    tracker = QteTracker(window, lambda m: None)
    tracker.predict_marker_center(200)
    clock.advance(0.05)
    assert tracker.predict_marker_center(200 + delta) == 200 + delta + expected_lead


@pytest.mark.parametrize("gap", [0.0, 0.2, 1.0])
def test_predict_skips_speed_when_gap_out_of_range(clock, window, gap):
    tracker = QteTracker(window, lambda m: None)
    tracker.predict_marker_center(150)
    clock.advance(gap)
    assert tracker.predict_marker_center(180) == 180


# ---------- QteTracker.handle ----------
def make_tracker(window):
    messages = []
    tracker = QteTracker(window, messages.append)
    return tracker, messages


def test_handle_empty_frame_is_not_qte_and_resets_history(clock, window):
    tracker, messages = make_tracker(window)
    tracker.previous_marker_center = 123
    assert tracker.handle(FakeScreenshot()) is False
    assert tracker.previous_marker_center is None
    assert window.taps == [] and messages == []


def test_handle_band_only_logs_and_remembers_band(clock, window):
    tracker, messages = make_tracker(window)
    assert tracker.handle(FakeScreenshot().with_yellow_band(200, 230)) is True
    assert messages == ["  QTE"]
    assert tracker.last_yellow_band == Span(200, 230)
    assert tracker.last_yellow_seen_time == clock.now
    assert window.taps == []


def test_handle_marker_outside_band_does_not_tap(clock, window):
    tracker, _ = make_tracker(window)
    assert tracker.handle(FakeScreenshot().with_yellow_band(200, 230).with_marker(150, 155)) is True
    assert window.taps == []
    assert tracker.previous_marker_center == 152


def test_handle_marker_inside_band_taps_and_resets(clock, window, capsys):
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230).with_marker(210, 214))
    assert window.taps == [config.BUTTON]
    assert clock.sleeps == [config.AFTER_HIT_SLEEP]
    assert tracker.previous_marker_center is None
    assert tracker.last_yellow_seen_time == 0.0
    assert capsys.readouterr().out == "  命中\n"


def test_hit_prints_positions_when_show_colors(clock, window, monkeypatch, capsys):
    monkeypatch.setattr(config, "SHOW_COLORS", True)
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230).with_marker(210, 214))
    assert "  命中  黃區 200 - 230  浮標 212  預判 212" in capsys.readouterr().out


def test_handle_hits_on_prediction_even_if_marker_not_yet_in_band(clock, window, monkeypatch, capsys):
    monkeypatch.setattr(config, "SHOW_COLORS", True)   # 要看預判的數字
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230).with_marker(180, 182))  # center 181
    clock.advance(0.05)
    # center 191，速度 200 px/s → lead 12 → 預判 203，落在黃區內
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230).with_marker(190, 192))
    assert window.taps == [config.BUTTON]
    assert "預判 203" in capsys.readouterr().out


def test_handle_covered_band_taps_when_recent_and_aligned(clock, window, capsys):
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230))
    clock.advance(0.3)
    # 黃區不見，浮標在黃區 ±15 內
    tracker.handle(FakeScreenshot().with_marker(240, 250))  # center 245 = 230 + 15
    assert window.taps == [config.BUTTON]
    assert clock.sleeps == [config.AFTER_HIT_SLEEP]
    assert capsys.readouterr().out == "  命中\n"


def test_covered_hit_prints_positions_when_show_colors(clock, window, monkeypatch, capsys):
    monkeypatch.setattr(config, "SHOW_COLORS", True)
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230))
    clock.advance(0.3)
    tracker.handle(FakeScreenshot().with_marker(240, 250))
    assert "  命中（黃區被浮標蓋住）  上次黃區 200 - 230  浮標 245" in capsys.readouterr().out


def test_handle_covered_band_ignored_when_marker_too_far(clock, window):
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230))
    clock.advance(0.3)
    assert tracker.handle(FakeScreenshot().with_marker(246, 246)) is True
    assert window.taps == []


def test_handle_covered_band_ignored_when_band_seen_too_long_ago(clock, window):
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_yellow_band(200, 230))
    clock.advance(0.5)
    assert tracker.handle(FakeScreenshot().with_marker(210, 214)) is True
    assert window.taps == []


def test_handle_marker_only_without_any_band_history(clock, window):
    tracker, _ = make_tracker(window)
    assert tracker.handle(FakeScreenshot().with_marker(210, 214)) is True
    assert window.taps == []


def test_handle_show_colors_prints_frame(clock, window, monkeypatch, capsys):
    monkeypatch.setattr(config, "SHOW_COLORS", True)
    tracker, _ = make_tracker(window)
    tracker.handle(FakeScreenshot().with_marker(150, 155))
    tracker.handle(FakeScreenshot())
    out = capsys.readouterr().out
    assert out == "    QTE 幀  黃區 None - None  紅 150 - 155\n"
