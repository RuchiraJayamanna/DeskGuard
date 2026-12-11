import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def wait_until(app, predicate, timeout=5.0):
    """Process Qt events until predicate() is true or timeout expires."""
    import time

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return predicate()


@pytest.fixture(autouse=True)
def _no_global_hotkeys(monkeypatch, request):
    """Tests must not grab real system-wide shortcuts on the developer's PC."""
    if "real_hotkey" in request.keywords:
        return
    registered = set()
    monkeypatch.setattr("deskguard.win32.register_hotkey", lambda i, m, vk: registered.add(i) or True)
    monkeypatch.setattr("deskguard.win32.unregister_hotkey", lambda i: registered.discard(i))


def pytest_configure(config):
    config.addinivalue_line("markers", "real_hotkey: register a real system-wide shortcut (Windows only)")
