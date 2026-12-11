"""CCTV privacy mode: overlays, patterns, presets, indicators and the camera simulation."""

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from deskguard.privacy_mode import PRESETS, PrivacyMode, PrivacyOverlay, tile_pixmap
from deskguard.privacy_sim import MaskStyle, camera_view, composite, measure, render_tile, text_snr_db


def test_overlay_is_click_through_and_never_focused(qapp):
    ov = PrivacyOverlay(QGuiApplication.primaryScreen())
    flags = ov.windowFlags()
    for f in (Qt.WindowType.Tool, Qt.WindowType.FramelessWindowHint, Qt.WindowType.WindowStaysOnTopHint,
              Qt.WindowType.WindowDoesNotAcceptFocus, Qt.WindowType.WindowTransparentForInput):
        assert flags & f
    assert ov.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert ov.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert ov.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert ov.geometry() == QGuiApplication.primaryScreen().geometry()


def test_on_off_is_instant_and_shutdown_restores(qapp):
    pm = PrivacyMode()
    events = []
    pm.changed.connect(events.append)
    pm.set_enabled(True)
    screens = QGuiApplication.screens()
    assert len(pm.overlays) == len(screens) and all(o.isVisible() for o in pm.overlays.values())
    pm.set_enabled(False)
    assert not any(o.isVisible() for o in pm.overlays.values())  # no fade-out: gone immediately
    assert pm.toggle() is True and pm.toggle() is False
    assert events == [True, False, True, False]
    pm.set_enabled(True)
    pm.shutdown()
    assert pm.overlays == {} and not pm.enabled


def test_screen_changes_rebuild_overlays(qapp, monkeypatch):
    pm = PrivacyMode()
    pm.set_enabled(True)
    real = QGuiApplication.screens()
    monkeypatch.setattr(QGuiApplication, "screens", staticmethod(lambda: []))
    pm._screens_changed()
    assert pm.overlays == {}
    monkeypatch.setattr(QGuiApplication, "screens", staticmethod(lambda: real))
    pm._screens_changed()
    assert len(pm.overlays) == len(real) and all(o.isVisible() for o in pm.overlays.values())
    pm.shutdown()


def test_overlay_paints_pattern_and_badge(qapp):
    ov = PrivacyOverlay(QGuiApplication.primaryScreen())
    ov.resize(400, 200)
    ov.set_style(MaskStyle("scanlines", 40, 70, 2, "grey"), "CCTV privacy on · Ctrl+Alt+P")
    img = ov.grab().toImage()
    a1 = img.pixelColor(200, 150).alpha()
    a2 = img.pixelColor(200, 152).alpha()
    assert a1 != a2 and 0 < min(a1, a2)  # alternating 2-px scanlines
    ov._shrink_badge()
    ov.grab()


@pytest.mark.parametrize("effect", ["veil", "mesh", "scanlines", "grain", "hatch"])
def test_tile_mean_opacity_matches_setting(effect):
    tile = render_tile(MaskStyle(effect, 30, 60, 2))
    assert tile.dtype == np.uint8 and tile.shape[2] == 4
    assert tile[..., 3].mean() / 255 == pytest.approx(0.30, abs=0.03)


def test_tile_pixel_sizes_are_physical():
    mesh = render_tile(MaskStyle("mesh", 30, 80, 1))
    assert mesh.shape[:2] == (2, 2) and mesh[0, 0, 3] != mesh[0, 1, 3] and mesh[0, 0, 3] == mesh[1, 1, 3]
    assert render_tile(MaskStyle("mesh", 30, 80, 3)).shape[:2] == (6, 6)
    for dpr in (1.0, 2.0):
        pm = tile_pixmap(MaskStyle("mesh", 30, 80, 1), dpr)
        assert (pm.width(), pm.height()) == (2, 2) and pm.devicePixelRatio() == dpr  # 1 tile px = 1 screen px


def test_grain_is_identical_every_time():
    a = render_tile(MaskStyle("grain", 30, 60, 2))
    b = render_tile(MaskStyle("grain", 30, 60, 2))
    assert np.array_equal(a, b)  # fixed seed: no flicker between repaints


def test_tints_and_presets():
    dark = render_tile(MaskStyle("veil", 40, 0, 1, "dark"))
    warm = render_tile(MaskStyle("veil", 40, 0, 1, "warm"))
    assert dark[0, 0, 0] < warm[0, 0, 0]
    assert set(PRESETS) == {"light", "balanced", "strong"}
    ops = [PRESETS[k].opacity for k in ("light", "balanced", "strong")]
    assert ops == sorted(ops)


def text_sample():
    rng = np.random.default_rng(3)
    img = np.full((270, 480, 3), 245, np.uint8)
    for row in range(12):  # rows of small dark "glyphs"
        y = 10 + row * 21
        for x in range(10, 470, 7):
            if rng.random() < 0.75:
                img[y:y + 9, x:x + 2] = 30
                img[y + 3:y + 5, x:x + 5] = 30
    return img


def test_simulation_camera_readability_falls_with_strength():
    s = text_sample()
    base = measure(s, None)
    prev = base.camera_db
    for preset in ("light", "balanced", "strong"):
        r = measure(s, PRESETS[preset])
        assert r.camera_db < prev  # each step reduces what the simulated camera can read
        prev = r.camera_db
    # the light veil keeps your own view clean (contrast only)
    assert measure(s, PRESETS["light"]).you_db > 30


def test_simulation_helpers():
    s = text_sample()
    assert composite(s, render_tile(MaskStyle("veil", 0, 0, 1))).tolist() == s.tolist()
    cam = camera_view(s)
    assert cam.shape[0] < s.shape[0]
    assert text_snr_db(s, s) > 50


def test_app_privacy_mode_toggle_menu_tray_gesture(qapp, tmp_path, monkeypatch):
    from deskguard import app as app_mod
    from deskguard.camera_worker import CameraWorker
    from deskguard.config import ConfigStore
    from deskguard.faces import FaceProfile
    from tests.conftest import wait_until
    from tests.test_camera import FakeCameraSystem

    system = FakeCameraSystem()
    monkeypatch.setattr(app_mod, "CameraWorker", lambda: CameraWorker(open_fn=system.open))
    monkeypatch.setattr(app_mod, "list_cameras", lambda: ["Fake Cam"])
    store = ConfigStore(tmp_path / "config.json")
    g = app_mod.DeskGuardApp(qapp, store, profile=FaceProfile(tmp_path / "face.json"))
    g.start()
    try:
        assert wait_until(qapp, lambda: g.state == "live")
        assert g.hotkey.registered and not g.privacy.enabled
        g.hotkey.activated.emit()  # Ctrl+Alt+P
        assert g.privacy.enabled and store.load().privacy_mode is True
        assert "CCTV privacy on" in g.tray.toolTip() and g.window._privacy_on
        assert g.hud is not None and "privacy on" in g.hud.text
        g._build_menu()
        act = [a for a in g.menu.actions() if a.text().startswith("CCTV privacy mode")][0]
        assert act.isChecked() and "Ctrl+Alt+P" in act.text()
        g.cfg.gesture_actions = {**g.cfg.gesture_actions, "palm": "toggle_privacy"}
        g._on_gesture("palm")
        assert not g.privacy.enabled and not any(o.isVisible() for o in g.privacy.overlays.values())
        # sliders switch to a custom look that starts from the preset
        g.set_privacy_option("privacy_opacity", 45)
        c = store.load()
        assert (c.privacy_preset, c.privacy_opacity, c.privacy_effect) == ("custom", 45, "grain")
        assert g.privacy.style.opacity == 45
        g.set_privacy_option("privacy_preset", "strong")
        assert g.privacy.style == PRESETS["strong"]
        # a shortcut that can't be registered keeps the old one
        monkeypatch.setattr("deskguard.win32.register_hotkey", lambda i, m, vk: False)
        assert g.set_privacy_hotkey("Ctrl+Alt+K") is False
        assert store.load().privacy_hotkey == "Ctrl+Alt+P" and "already used" in g.hotkey.error
    finally:
        g.privacy.set_enabled(True)
        g._shutdown()
        assert not any(o.isVisible() for o in g.privacy.overlays.values())  # desktop restored on exit
