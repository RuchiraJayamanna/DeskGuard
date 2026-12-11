import sys

import pytest

from deskguard.hotkey import GlobalHotkey, format_hotkey, parse_hotkey


@pytest.mark.parametrize("text,expected", [
    ("Ctrl+Alt+P", (0x0003, ord("P"))),
    ("Ctrl+Shift+F9", (0x0006, 0x78)),
    ("Win+7", (0x0008, ord("7"))),
    ("Alt+F1", (0x0001, 0x70)),
])
def test_parse_hotkey(text, expected):
    assert parse_hotkey(text) == expected


@pytest.mark.parametrize("text", ["P", "Shift+P", "Ctrl+Alt+F13", "Ctrl+Alt+PP", "", "Alt+Ctrl+P"])
def test_parse_rejects_invalid(text):
    assert parse_hotkey(text) is None


def test_format_hotkey():
    assert format_hotkey(True, True, False, False, "P") == "Ctrl+Alt+P"
    assert format_hotkey(False, False, True, True, "F5") == "Shift+Win+F5"


def test_invalid_hotkey_reports_error(qapp):
    hk = GlobalHotkey()
    assert hk.set_hotkey("P") is False and "not a valid" in hk.error
    hk.shutdown()


def test_unregistered_on_shutdown(qapp, monkeypatch):
    calls = []
    monkeypatch.setattr("deskguard.win32.unregister_hotkey", lambda i: calls.append(i))
    hk = GlobalHotkey()
    assert hk.set_hotkey("Ctrl+Alt+P") is True
    hk.shutdown()
    assert calls and not hk.registered


@pytest.mark.real_hotkey
@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_simulated_wm_hotkey_reaches_app(qapp):
    """Posts a real WM_HOTKEY to this thread and checks the native filter fires."""
    import ctypes

    from deskguard.hotkey import HOTKEY_ID, WM_HOTKEY
    from tests.conftest import wait_until

    hk = GlobalHotkey()
    got = []
    hk.activated.connect(lambda: got.append(1))
    tid = ctypes.windll.kernel32.GetCurrentThreadId()
    assert ctypes.windll.user32.PostThreadMessageW(tid, WM_HOTKEY, HOTKEY_ID, 0)
    assert wait_until(qapp, lambda: bool(got), timeout=2)
    hk.shutdown()
