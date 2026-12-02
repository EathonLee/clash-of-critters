from screen.window_rect import WindowRect, load_window_rect, save_window_rect


def test_load_window_rect_parses_env_and_skips_blank_lines(tmp_path):
    env = tmp_path / ".env"
    env.write_text("WINDOW_LEFT=516\n\nWINDOW_TOP=51\n  WINDOW_RIGHT=981  \nWINDOW_BOTTOM=860\n")
    rect = load_window_rect(env)
    assert rect == WindowRect(left=516, top=51, right=981, bottom=860)
    assert (rect.width, rect.height) == (465, 809)


def test_save_then_load_roundtrip(tmp_path):
    env = tmp_path / ".env"
    rect = WindowRect(left=10, top=20, right=465, bottom=822)
    save_window_rect(rect, env)
    assert env.read_text() == "WINDOW_LEFT=10\nWINDOW_TOP=20\nWINDOW_RIGHT=465\nWINDOW_BOTTOM=822\n"
    assert load_window_rect(env) == rect
