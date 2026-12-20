from types import SimpleNamespace
from unittest.mock import Mock

import adbutils
import pytest

from screen.adb import get_adb_device


@pytest.fixture
def adb(monkeypatch):
    client = Mock(spec=adbutils.AdbClient)
    client.device_list.return_value = []
    monkeypatch.setattr(adbutils, "adb", client)
    monkeypatch.setattr("screen.adb.ensure_adb_path", lambda: None)
    return client


def test_existing_devices_need_no_connect(adb):
    first = SimpleNamespace(serial="emulator-5554")
    second = SimpleNamespace(serial="127.0.0.1:5555")
    adb.device_list.return_value = [first, second]
    assert get_adb_device(None) is first
    assert get_adb_device(second.serial) is second
    adb.connect.assert_not_called()


def test_empty_list_connects_to_bluestacks_and_waits_until_ready(adb):
    assert get_adb_device(None) is adb.device.return_value
    adb.connect.assert_called_once_with("127.0.0.1:5555", timeout=3)
    adb.wait_for.assert_called_once_with(serial="127.0.0.1:5555", timeout=3)
    adb.device.assert_called_once_with(serial="127.0.0.1:5555")


def test_explicit_local_address_takes_priority_over_other_devices(adb):
    adb.device_list.return_value = [SimpleNamespace(serial="emulator-5554")]
    get_adb_device("127.0.0.1:5565")
    adb.connect.assert_called_once_with("127.0.0.1:5565", timeout=3)
    adb.device.assert_called_once_with(serial="127.0.0.1:5565")


def test_missing_serial_does_not_fall_back_to_another_device(adb):
    adb.device_list.return_value = [SimpleNamespace(serial="127.0.0.1:5555")]
    with pytest.raises(RuntimeError, match="emulator-5554"):
        get_adb_device("emulator-5554")
    adb.connect.assert_not_called()


def test_failed_connect_reports_address_and_stops_before_shell(adb):
    adb.connect.return_value = "failed to connect"
    adb.wait_for.side_effect = adbutils.AdbTimeout("timeout")
    with pytest.raises(RuntimeError, match="127.0.0.1:5555.*BlueStacks"):
        get_adb_device(None)
    adb.device.assert_not_called()
