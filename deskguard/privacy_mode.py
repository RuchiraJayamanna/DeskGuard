"""CCTV privacy mode: a light, click-through masking overlay on every screen.

What it is: a translucent tinted layer, optionally with a fine pattern, drawn
above all windows on every monitor. It lowers contrast and adds texture at a
scale that a distant, low-resolution, compressed CCTV recording resolves badly,
while you keep reading at arm's length.

What it is not: protection that only affects cameras. A camera records the same
light you see. The effect depends on the camera's resolution, distance, lens,
compression, exposure and angle; nothing here is guaranteed, and DeskGuard
never interacts with CCTV equipment.

Cost: the pattern is rendered once into a small tile; each overlay repaints
only when a setting changes. Windows composites the static layers on the GPU,
so CPU use while idle is ~0. No screen content is ever captured.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPaintEvent, QPixmap, QScreen
from PySide6.QtWidgets import QWidget

from deskguard import win32
from deskguard.privacy_sim import MaskStyle, render_tile

log = logging.getLogger(__name__)

FADE_MS = 150
BADGE_FULL_MS = 3000
TOPMOST_INTERVAL_MS = 4000

PRESETS: dict[str, MaskStyle] = {
    "light": MaskStyle("veil", 20, 0, 1, "grey"),
    "balanced": MaskStyle("grain", 28, 60, 3, "grey"),
    "strong": MaskStyle("grain", 40, 70, 3, "grey"),
}


def tile_pixmap(style: MaskStyle, dpr: float) -> QPixmap:
    """The overlay tile as a pixmap whose pixels map 1:1 to physical screen pixels."""
    arr = render_tile(style)
    h, w = arr.shape[:2]
    img = QImage(arr.data, w, h, arr.strides[0], QImage.Format.Format_RGBA8888_Premultiplied).copy()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(max(1.0, dpr))
    return pm


class PrivacyOverlay(QWidget):
    """One full-screen, click-through, never-focused masking layer."""

    def __init__(self, screen: QScreen) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput,
        )
        self.setWindowTitle("DeskGuard privacy mode")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.screen_ref = screen
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self._tile: QPixmap | None = None
        self._badge_text = ""
        self._badge_full = True
        self._badge_timer = QTimer(self, singleShot=True, interval=BADGE_FULL_MS, timeout=self._shrink_badge)
        self._font = QFont(self.font())
        self._font.setPixelSize(12)
        self._font.setWeight(QFont.Weight.DemiBold)
        self._fade: QPropertyAnimation | None = None
        self._configured = False

    def set_style(self, style: MaskStyle, badge_text: str) -> None:
        self._tile = tile_pixmap(style, self.screen_ref.devicePixelRatio())
        self._badge_text = badge_text
        self.update()

    def appear(self, animate: bool = True) -> None:
        self.setGeometry(self.screen_ref.geometry())
        self._badge_full = True
        if self._badge_text:
            self._badge_timer.start()
        if animate:
            self.setWindowOpacity(0.0)
        self.show()  # WA_ShowWithoutActivating: never takes focus
        if not self._configured:
            self._configured = True
            hwnd = int(self.winId())
            win32.exclude_from_capture(hwnd)  # your own screenshots / screen sharing stay clean
            win32.set_topmost(hwnd, True)
        if animate:
            self._fade = QPropertyAnimation(self, b"windowOpacity", self, duration=FADE_MS,
                                            startValue=0.0, endValue=1.0)
            self._fade.start()
        else:
            self.setWindowOpacity(1.0)

    def vanish(self) -> None:
        """Instant: no fade-out, the normal desktop is back immediately."""
        if self._fade is not None:
            self._fade.stop()
        self._badge_timer.stop()
        self.hide()

    def _shrink_badge(self) -> None:
        self._badge_full = False
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        if self._tile is not None:
            p.drawTiledPixmap(self.rect(), self._tile)
        if self._badge_text:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self._badge_full:
                p.setFont(self._font)
                w = p.fontMetrics().horizontalAdvance(self._badge_text) + 34
                r = QRectF((self.width() - w) / 2, 6, w, 24)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(20, 22, 26, 190))
                p.drawRoundedRect(r, 12, 12)
                p.setBrush(QColor("#60cdff"))
                p.drawEllipse(r.left() + 12, r.center().y() - 4, 8, 8)
                p.setPen(QColor(255, 255, 255, 230))
                p.drawText(r.adjusted(26, 0, -8, 0), int(Qt.AlignmentFlag.AlignVCenter), self._badge_text)
            else:  # after a few seconds: a tiny dot that says "privacy mode is on"
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(20, 22, 26, 150))
                p.drawEllipse(QRectF(self.width() / 2 - 7, 4, 14, 14))
                p.setBrush(QColor("#60cdff"))
                p.drawEllipse(QRectF(self.width() / 2 - 3.5, 7.5, 7, 7))
        p.end()


class PrivacyMode(QObject):
    """Owns one overlay per screen; follows screens being added/removed/changed."""

    changed = Signal(bool)

    def __init__(self, keep_above=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__()
        self.enabled = False
        self.style = PRESETS["balanced"]
        self.badge = True
        self.hotkey_text = ""
        self._keep_above = keep_above  # callable -> list of hwnds that stay above the overlay
        self.overlays: dict[QScreen, PrivacyOverlay] = {}
        self._topmost = QTimer(self, interval=TOPMOST_INTERVAL_MS, timeout=self._reassert_topmost)
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._screens_changed)
        app.screenRemoved.connect(self._screens_changed)

    # ------------------------------------------------------------------ #
    def set_style(self, style: MaskStyle, badge: bool, hotkey_text: str = "") -> None:
        self.style, self.badge, self.hotkey_text = style, badge, hotkey_text
        for ov in self.overlays.values():
            ov.set_style(style, self._badge_text())

    def set_enabled(self, on: bool) -> None:
        if on == self.enabled:
            return
        self.enabled = on
        if on:
            self._sync_screens()
            for ov in self.overlays.values():
                ov.appear()
            self._reassert_topmost()
            self._topmost.start()
            log.info("CCTV privacy mode on (%s, %d%%)", self.style.effect, self.style.opacity)
        else:
            self._topmost.stop()
            for ov in self.overlays.values():
                ov.vanish()  # instant: the normal desktop is back now
            self._release_overlays()
            log.info("CCTV privacy mode off")
        self.changed.emit(on)

    def toggle(self) -> bool:
        self.set_enabled(not self.enabled)
        return self.enabled

    def shutdown(self) -> None:
        self._topmost.stop()
        for ov in list(self.overlays.values()):
            ov.vanish()
        self._release_overlays()
        self.enabled = False

    def _release_overlays(self) -> None:
        """Free the full-screen window buffers (~8 MB per 1080p screen) while off."""
        for ov in self.overlays.values():
            ov.deleteLater()
        self.overlays.clear()

    # ------------------------------------------------------------------ #
    def _badge_text(self) -> str:
        if not self.badge:
            return ""
        return "CCTV privacy on" + (f" · {self.hotkey_text}" if self.hotkey_text else "")

    def _sync_screens(self) -> None:
        screens = list(QGuiApplication.screens())
        for scr in list(self.overlays):
            if scr not in screens:
                self.overlays.pop(scr).deleteLater()
        for scr in screens:
            if scr not in self.overlays:
                ov = PrivacyOverlay(scr)
                ov.set_style(self.style, self._badge_text())
                scr.geometryChanged.connect(lambda _g, o=ov: o.setGeometry(o.screen_ref.geometry()))
                self.overlays[scr] = ov

    def _screens_changed(self, *_args) -> None:  # type: ignore[no-untyped-def]
        if not self.enabled:
            return  # overlays are created when the mode is turned on
        self._sync_screens()
        if self.enabled:
            for ov in self.overlays.values():
                if not ov.isVisible():
                    ov.appear(animate=False)
            self._reassert_topmost()

    def _reassert_topmost(self) -> None:
        """Keep the overlay above other always-on-top windows, but below DeskGuard's own."""
        for ov in self.overlays.values():
            if ov.isVisible():
                win32.set_topmost(int(ov.winId()), True)
        if self._keep_above is not None:
            for hwnd in self._keep_above():
                win32.set_topmost(hwnd, True)
