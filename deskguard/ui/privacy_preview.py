"""Live preview for CCTV privacy mode: 'You see' next to a 'Simulated distant camera'.

Rendered from the same tile the overlay uses (deskguard.privacy_sim). Indicative
only: real cameras differ in resolution, distance, zoom, compression and angle.
"""

from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from deskguard.privacy_sim import MaskStyle, camera_view, composite, measure, render_tile
from deskguard.ui import theme

SAMPLE_W, SAMPLE_H = 420, 236
CAMERA_SCALE = 0.35   # a sharp camera (e.g. 4K, 2–3 m away): text is readable without the overlay

_LINES = [
    (13, "Q4 payroll – CONFIDENTIAL"),
    (10, "Invoice 2026-114   total LKR 1,284,560.00"),
    (10, "Approved by finance on 11 Dec 2026"),
    (9, "Customer: account 4471-2290-118, credit limit 2.5M"),
    (9, "Password reset link expires in 15 minutes"),
    (9, "Meeting notes: budget review, hiring plan, vendors"),
]


def render_sample(font_family: str | None = None) -> np.ndarray:
    """A small office-document image (RGB) rendered with the real UI font."""
    img = QImage(SAMPLE_W, SAMPLE_H, QImage.Format.Format_RGB888)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.fillRect(QRect(0, 0, SAMPLE_W, 26), QColor("#e8eef7"))
    p.setPen(QColor("#1f2937"))
    y = 34
    for pt, text in _LINES:
        f = QFont(font_family or "Segoe UI")
        f.setPointSize(pt)
        f.setBold(pt >= 13)
        p.setFont(f)
        p.drawText(QRect(12, y, SAMPLE_W - 24, 30), int(Qt.AlignmentFlag.AlignLeft), text)
        y += int(pt * 2.6)
    p.end()
    ptr = img.constBits()
    arr = np.frombuffer(ptr, np.uint8, img.sizeInBytes()).reshape(SAMPLE_H, img.bytesPerLine())
    return arr[:, : SAMPLE_W * 3].reshape(SAMPLE_H, SAMPLE_W, 3).copy()


def _to_qimage(rgb: np.ndarray) -> QImage:
    h, w = rgb.shape[:2]
    rgb = np.ascontiguousarray(rgb)
    return QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888).copy()


class PrivacyPreview(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(SAMPLE_H // 2 + 48)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(int(SAMPLE_H * 0.62) + 48)
        self._sample: np.ndarray | None = None
        self._you: QImage | None = None
        self._cam: QImage | None = None
        self.camera_drop_db = 0.0
        self.style: MaskStyle | None = None

    def set_style(self, style: MaskStyle | None) -> None:
        if self._sample is None:
            self._sample = render_sample()
        s = self._sample
        shown = s if style is None else composite(s, render_tile(style))
        cam = camera_view(shown, CAMERA_SCALE)
        # show the camera image at the same size (nearest: what the camera really resolved)
        cam_big = cv2.resize(cam, (SAMPLE_W, SAMPLE_H), interpolation=cv2.INTER_NEAREST)
        self._you, self._cam = _to_qimage(shown), _to_qimage(cam_big)
        base = measure(s, None, CAMERA_SCALE)
        now = measure(s, style, CAMERA_SCALE) if style is not None else base
        self.camera_drop_db = base.camera_db - now.camera_db
        self.style = style
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        gap = 16
        w = (self.width() - gap) / 2
        h = min(self.height() - 26, w * SAMPLE_H / SAMPLE_W)
        cap = QFont(self.font())
        cap.setPixelSize(12)
        p.setFont(cap)
        for i, (img, title) in enumerate(((self._you, "You see (at your desk)"),
                                          (self._cam, "Simulated distant CCTV camera"))):
            x = i * (w + gap)
            p.setPen(pal.q("text2"))
            p.drawText(QRectF(x, 0, w, 20), int(Qt.AlignmentFlag.AlignVCenter), title)
            r = QRectF(x, 24, w, h)
            if img is not None:
                p.save()
                from PySide6.QtGui import QPainterPath

                path = QPainterPath()
                path.addRoundedRect(r, 8, 8)
                p.setClipPath(path)
                p.drawImage(r, img)
                p.restore()
            p.setPen(pal.q("stroke"))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 8, 8)
        p.end()
