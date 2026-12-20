"""尋找 adb 和背景模式要用的裝置。"""

import os
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from adbutils import AdbDevice

DEFAULT_HD_ADB = "/Applications/BlueStacks.app/Contents/MacOS/hd-adb"
DEFAULT_BLUESTACKS_ADDRESS = "127.0.0.1:5555"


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


def get_adb_device(serial: str | None) -> "AdbDevice":
    """優先使用已連線的裝置。BlueStacks 重啟後可能需要重新執行 adb connect。"""
    ensure_adb_path()
    from adbutils import AdbError, adb

    for device in adb.device_list():
        if not serial or device.serial == serial:
            return device

    address = serial or DEFAULT_BLUESTACKS_ADDRESS
    if not re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}", address):
        raise RuntimeError(f"找不到指定的 ADB 裝置 {address}，請用 adb devices 確認裝置名稱和狀態。")

    try:
        adb.connect(address, timeout=3)
        # connect 也可能回傳失敗訊息，等指定裝置就緒才能送指令。
        adb.wait_for(serial=address, timeout=3)
    except (AdbError, OSError) as error:
        raise RuntimeError(
            f"無法連上 ADB 裝置 {address}，請確認 BlueStacks 已啟動、已開啟 ADB 且連接埠正確。"
        ) from error
    return adb.device(serial=address)
