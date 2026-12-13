import pytest

from screen import backend
from screen.backend import BackendOptions, open_window, pop_backend_options
from screen.window import Window


def test_no_flags_means_desktop():
    assert pop_backend_options(["50", "--check"]) == (BackendOptions(), ["50", "--check"])


def test_background_and_serial_are_removed_from_arguments():
    options, rest = pop_backend_options(["--background", "10", "--serial=emulator-5554"])
    assert options == BackendOptions(background=True, serial="emulator-5554")
    assert rest == ["10"]


def test_serial_without_background_is_rejected():
    with pytest.raises(SystemExit, match="--background"):
        pop_backend_options(["--serial=abc"])


def test_desktop_window_reads_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("WINDOW_LEFT=516\nWINDOW_TOP=51\nWINDOW_RIGHT=981\nWINDOW_BOTTOM=860\n")
    window = open_window(BackendOptions())
    assert isinstance(window, Window)
    assert window.size == (465, 809)


def test_background_window_does_not_need_env(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)          # 沒有 .env
    started = []

    class FakeScrcpyWindow:
        def __init__(self, serial):
            self.serial = serial
            self.size = (1080, 1920)

        def start(self):
            started.append(self.serial)

    import screen.scrcpy_window
    monkeypatch.setattr(screen.scrcpy_window, "ScrcpyWindow", FakeScrcpyWindow)
    window = open_window(BackendOptions(background=True, serial="abc"))
    assert started == ["abc"]
    assert isinstance(window, FakeScrcpyWindow)
    assert "1080 x 1920" in capsys.readouterr().out


def test_backend_module_does_not_import_scrcpy_for_desktop():
    assert "scrcpy" not in vars(backend)
