import pyautogui

from screen import measure_window
from screen.window_rect import Point


def test_measure_writes_env_from_two_mouse_positions(monkeypatch, tmp_path, capsys):
    positions = [Point(10, 20), Point(465, 822)]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("builtins.input", lambda: "")
    monkeypatch.setattr(pyautogui, "position", lambda: positions.pop(0))

    measure_window.main()

    assert (tmp_path / ".env").read_text() == "WINDOW_LEFT=10\nWINDOW_TOP=20\nWINDOW_RIGHT=465\nWINDOW_BOTTOM=822\n"
    assert "視窗大小: 455 x 802" in capsys.readouterr().out
