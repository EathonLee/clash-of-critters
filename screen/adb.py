"""找 adb：PATH 裡沒有時，改用 BlueStacks Air 內建的 hd-adb。"""

import os
import shutil
from pathlib import Path

DEFAULT_HD_ADB = "/Applications/BlueStacks.app/Contents/MacOS/hd-adb"


def ensure_adb_path() -> str | None:
    """設定 adbutils 要用的 adb 執行檔，回傳實際使用的路徑；都找不到就回傳 None。"""
    if os.getenv("ADBUTILS_ADB_PATH"):
        return os.environ["ADBUTILS_ADB_PATH"]
    found = shutil.which("adb")
    if found:
        return found
    if Path(DEFAULT_HD_ADB).is_file():
        os.environ["ADBUTILS_ADB_PATH"] = DEFAULT_HD_ADB
        return DEFAULT_HD_ADB
    return None
