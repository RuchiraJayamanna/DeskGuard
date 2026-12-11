"""System-wide keyboard shortcut (e.g. Ctrl+Alt+P) via RegisterHotKey.

The hotkey is registered for the GUI thread (no window), so Windows posts
WM_HOTKEY to the thread's queue; Qt's event dispatcher hands it to the native
event filter below. Works while any other app has the keyboard focus.
"""

from __future__ import annotations

import ctypes
import logging
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, Signal

from deskguard import win32
from deskguard.config import valid_hotkey

log = logging.getLogger(__name__)

MOD = {"Alt": 0x0001, "Ctrl": 0x0002, "Shift": 0x0004, "Win": 0x0008}
WM_HOTKEY = 0x0312
HOTKEY_ID = 0xD6A1  # arbitrary, unique within this process


def parse_hotkey(text: str) -> tuple[int, int] | None:
    """'Ctrl+Alt+P' -> (modifiers, virtual-key code), or None if invalid."""
    if not valid_hotkey(text):
        return None
    *mods, key = text.split("+")
    modifiers = 0
    for m in mods:
        modifiers |= MOD[m]
    if len(key) == 1:
        vk = ord(key)                      # A-Z and 0-9 share their ASCII codes
    else:
        vk = 0x70 + int(key[1:]) - 1       # F1 = 0x70
    return modifiers, vk


def format_hotkey(ctrl: bool, alt: bool, shift: bool, win: bool, key: str) -> str:
    parts = [n for n, on in (("Ctrl", ctrl), ("Alt", alt), ("Shift", shift), ("Win", win)) if on]
    return "+".join(parts + [key])


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, owner: GlobalHotkey) -> None:
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, event_type, message):  # type: ignore[no-untyped-def]  # noqa: N802
        if sys.platform == "win32" and event_type in (b"windows_generic_MSG", "windows_generic_MSG"):
            from ctypes import wintypes

            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.owner.activated.emit()
                return True, 0
        return False, 0


class GlobalHotkey(QObject):
    activated = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.text = ""
        self.registered = False
        self.error = ""
        self._filter = _Filter(self)
        app = QCoreApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._filter)

    def set_hotkey(self, text: str) -> bool:
        """(Re)register. Returns False (with `error` set) if it can't be used."""
        self.clear()
        self.text = text
        parsed = parse_hotkey(text)
        if parsed is None:
            self.error = f"{text} is not a valid shortcut."
            return False
        if not win32.IS_WINDOWS:
            self.error = "Global shortcuts need Windows."
            return False
        self.registered = win32.register_hotkey(HOTKEY_ID, *parsed)
        if not self.registered:
            self.error = f"{text} is already used by another app – choose another shortcut."
            log.warning("Could not register hotkey %s (error %d)", text, ctypes.get_last_error())
        else:
            self.error = ""
            log.info("Hotkey %s registered", text)
        return self.registered

    def clear(self) -> None:
        if self.registered:
            win32.unregister_hotkey(HOTKEY_ID)
        self.registered = False

    def shutdown(self) -> None:
        self.clear()
        app = QCoreApplication.instance()
        if app is not None:
            app.removeNativeEventFilter(self._filter)
