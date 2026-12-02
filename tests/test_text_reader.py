from types import SimpleNamespace

import cv2
import numpy

from explore.bot import save_screenshot
from screen.text_reader import read_text


def make_screenshot(text):
    """白底黑字的假截圖（BGRA，跟 mss 一樣）。"""
    image = numpy.full((200, 600, 3), 255, dtype=numpy.uint8)
    cv2.putText(image, text, (40, 160), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 4)
    bgra = cv2.cvtColor(image, cv2.COLOR_BGR2BGRA)
    return SimpleNamespace(width=600, height=200, raw=bgra.tobytes())


def test_read_text_returns_text_with_relative_position():
    lines = read_text(make_screenshot("WIN 90%"))
    assert len(lines) == 1
    assert lines[0].text.replace(" ", "") == "WIN90%"
    assert 0.2 < lines[0].x < 0.6      # 字在畫面左半
    assert 0.5 < lines[0].y < 0.9      # 字在畫面下半（y 從上往下算）


def test_read_text_on_blank_image_returns_nothing():
    blank = SimpleNamespace(width=100, height=100, raw=bytes([255]) * (100 * 100 * 4))
    assert read_text(blank) == []


def test_save_screenshot_writes_png(tmp_path):
    path = tmp_path / "logs" / "shot.png"
    save_screenshot(make_screenshot("HI"), path)
    assert cv2.imread(str(path)).shape == (200, 600, 3)
