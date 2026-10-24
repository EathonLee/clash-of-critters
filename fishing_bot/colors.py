"""顏色判斷：輸入 (red, green, blue)，回傳是否屬於某種顏色。"""

Color = tuple[int, int, int]


def is_green(red: int, green: int, blue: int) -> bool:
    return green > 150 and green > red + 50 and green > blue + 50


def is_purple(red: int, green: int, blue: int) -> bool:
    return red > 150 and blue > 150 and green < 120


def is_yellow(red: int, green: int, blue: int) -> bool:
    return red > 200 and green > 130 and blue < 120 and green > blue + 60


def is_red(red: int, green: int, blue: int) -> bool:
    return red > 180 and green < 100 and blue < 100


def is_dark(red: int, green: int, blue: int) -> bool:
    return red < 90 and green < 90 and blue < 90
