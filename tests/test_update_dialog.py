"""Update dialog states and the app's install hand-over (fake network, no installer run)."""

from pathlib import Path

import pytest

from deskguard import updater
from deskguard.updater import UpdateError, UpdateInfo
from tests.conftest import wait_until

INFO = UpdateInfo("9.1.0", "## New\n- faster", "https://github.com/x.exe", "DeskGuard-Setup-9.1.0.exe",
                  50_000_000, "https://github.com/x.exe.sha256", "https://github.com/page")


@pytest.fixture
def guard(qapp, tmp_path, monkeypatch):
    from deskguard import app as app_mod
    from deskguard.camera_worker import CameraWorker
    from deskguard.config import ConfigStore
    from deskguard.faces import FaceProfile
    from tests.test_camera import FakeCameraSystem

    system = FakeCameraSystem()
    monkeypatch.setattr(app_mod, "CameraWorker", lambda: CameraWorker(open_fn=system.open))
    monkeypatch.setattr(app_mod, "list_cameras", lambda: ["Fake Cam"])
    g = app_mod.DeskGuardApp(qapp, ConfigStore(tmp_path / "config.json"), profile=FaceProfile(tmp_path / "f.json"))
    g.start()
    yield g
    if g.update_dialog is not None:
        g.update_dialog.close()
    g.worker.stop()


def open_dialog(qapp, guard, check):
    guard.update_check_fn = check
    guard.check_for_updates()
    d = guard.update_dialog
    assert wait_until(qapp, lambda: d.state != "checking", timeout=5)
    return d


def test_up_to_date(qapp, guard):
    d = open_dialog(qapp, guard, lambda: None)
    assert d.state == "uptodate" and "up to date" in d.title.text()
    assert guard.store.load().last_update_check  # time of the check is remembered
    d.grab()


def test_error_and_retry(qapp, guard):
    calls = []

    def check():
        calls.append(1)
        if len(calls) == 1:
            raise UpdateError("You're offline or GitHub can't be reached.")
        return None
    d = open_dialog(qapp, guard, check)
    assert d.state == "error" and "offline" in d.detail.text() and d.action_btn.text() == "Try again"
    d.action_btn.click()
    assert wait_until(qapp, lambda: d.state == "uptodate")


def test_available_download_install(qapp, guard, monkeypatch, tmp_path):
    monkeypatch.setattr(updater, "is_frozen", lambda: True)
    d = open_dialog(qapp, guard, lambda: INFO)
    assert d.state == "available" and "9.1.0" in d.title.text() and d.action_btn.text() == "Update now"
    assert "faster" in d.notes.toPlainText()
    d.grab()
    installer = tmp_path / "DeskGuard-Setup-9.1.0.exe"

    def fake_download(info, progress=None, cancelled=None):
        for i in range(1, 5):
            progress(i * 1_000_000, 4_000_000)
        installer.write_bytes(b"x")
        return installer
    guard.update_download_fn = fake_download
    launched, quits = [], []
    monkeypatch.setattr(updater, "launch_installer", lambda path, target_dir=None: launched.append(path))
    monkeypatch.setattr(guard, "quit", lambda: quits.append(1))
    released = []
    monkeypatch.setattr("deskguard.win32.release_app_mutex", lambda: released.append(1))
    d.action_btn.click()
    assert wait_until(qapp, lambda: d.state == "installing", timeout=5)
    assert launched == [installer] and released == [1]
    assert wait_until(qapp, lambda: bool(quits), timeout=2)  # DeskGuard closes; the installer reopens it


def test_download_failure_installs_nothing(qapp, guard, monkeypatch):
    monkeypatch.setattr(updater, "is_frozen", lambda: True)
    d = open_dialog(qapp, guard, lambda: INFO)

    def bad_download(info, progress=None, cancelled=None):
        raise UpdateError("The download was damaged (checksum mismatch). Nothing was installed")
    guard.update_download_fn = bad_download
    launched = []
    monkeypatch.setattr(updater, "launch_installer", lambda *a, **k: launched.append(1))
    d.action_btn.click()
    assert wait_until(qapp, lambda: d.state == "error")
    assert "checksum" in d.detail.text() and launched == []


def test_running_from_source_does_not_offer_install(qapp, guard, monkeypatch):
    monkeypatch.setattr(updater, "is_frozen", lambda: False)
    d = open_dialog(qapp, guard, lambda: INFO)
    assert d.state == "available" and not d.action_btn.isVisible() and "git pull" in d.detail.text()


def test_menu_and_settings_entry(qapp, guard):
    guard._build_menu()
    assert "Check for updates…" in [a.text() for a in guard.menu.actions()]
    guard.open_settings("window")
    assert "Check for updates" in guard.settings.update_card.controls.itemAt(0).widget().text()
    assert "only goes online" in guard.settings.update_card.description.text()
    guard.settings.close()


def test_installer_start_failure_keeps_running(qapp, guard, monkeypatch, tmp_path):
    def boom(*a, **k):
        raise OSError("blocked")
    monkeypatch.setattr(updater, "launch_installer", boom)
    held = []
    monkeypatch.setattr("deskguard.win32.hold_app_mutex", lambda: held.append(1))
    quits = []
    monkeypatch.setattr(guard, "quit", lambda: quits.append(1))
    guard.install_update(Path(tmp_path / "x.exe"))
    qapp.processEvents()
    assert held == [1] and quits == []


def test_updated_note_after_update(qapp, tmp_path, monkeypatch):
    from deskguard import __version__
    from deskguard import app as app_mod
    from deskguard.camera_worker import CameraWorker
    from deskguard.config import ConfigStore
    from deskguard.faces import FaceProfile
    from tests.test_camera import FakeCameraSystem

    system = FakeCameraSystem()
    monkeypatch.setattr(app_mod, "CameraWorker", lambda: CameraWorker(open_fn=system.open))
    monkeypatch.setattr(app_mod, "list_cameras", lambda: ["Fake Cam"])
    store = ConfigStore(tmp_path / "config.json")
    cfg = store.load()
    cfg.last_version = "1.0.0"   # the previous run was an older version
    store.save(cfg)
    g = app_mod.DeskGuardApp(qapp, store, profile=FaceProfile(tmp_path / "f.json"))
    g.start()
    try:
        assert store.load().last_version == __version__
        assert wait_until(qapp, lambda: g.hud is not None and "Updated to" in g.hud.text, timeout=4)
    finally:
        g.worker.stop()
    # settings from a version that didn't record itself (1.6.0 and older): also an update
    store3 = ConfigStore(tmp_path / "c3.json")
    store3.path.write_text('{"fps": 10, "config_version": 6}', encoding="utf-8")
    g3 = app_mod.DeskGuardApp(qapp, store3, profile=FaceProfile(tmp_path / "f3.json"))
    g3.start()
    try:
        assert wait_until(qapp, lambda: g3.hud is not None and "Updated to" in g3.hud.text, timeout=4)
    finally:
        g3.worker.stop()
    # first run ever (no settings file yet): no note
    store2 = ConfigStore(tmp_path / "c2.json")
    g2 = app_mod.DeskGuardApp(qapp, store2, profile=FaceProfile(tmp_path / "f2.json"))
    g2.start()
    try:
        qapp.processEvents()
        assert store2.load().last_version == __version__ and g2.hud is None
    finally:
        g2.worker.stop()
