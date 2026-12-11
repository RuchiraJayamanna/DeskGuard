"""'Check for updates' window (Fluent style). Created on demand, destroyed on close."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QUrl, QVariantAnimation
from PySide6.QtGui import QCloseEvent, QColor, QDesktopServices, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from deskguard import APP_NAME, __version__, icons, updater, win32
from deskguard.ui import theme
from deskguard.ui.widgets import GlyphLabel, label
from deskguard.update_worker import UpdateWorker

_alive: set[UpdateWorker] = set()  # workers outlive a closed dialog until their request ends


class Spinner(QWidget):
    """Small indeterminate ring (Windows 11 style)."""

    def __init__(self, size: int = 40, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._angle = 0
        self._anim = QVariantAnimation(self, startValue=0, endValue=360, duration=1000, loopCount=-1)
        self._anim.valueChanged.connect(self._turn)

    def _turn(self, v: int) -> None:
        self._angle = int(v)
        self.update()

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        self._anim.start()

    def hideEvent(self, event) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        self._anim.stop()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(theme.current().accent), 3.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        p.drawArc(r, -self._angle * 16, 100 * 16)
        p.end()


class UpdateDialog(QWidget):
    def __init__(self, app) -> None:  # type: ignore[no-untyped-def]
        super().__init__(None)
        self.app = app
        self.info: updater.UpdateInfo | None = None
        self.worker: UpdateWorker | None = None
        self.state = ""
        self.setObjectName("SettingsRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle(f"{APP_NAME} updates")
        self.setWindowIcon(icons.icon())
        self.resize(560, 440)
        self.setMinimumSize(480, 320)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 22)
        root.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(icons.icon().pixmap(40, 40))
        head.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("Updates", "heroTitle"))
        names.addWidget(label(f"Installed: DeskGuard {__version__}", "caption"))
        head.addLayout(names, 1)
        root.addLayout(head)
        root.addSpacing(6)

        status = QHBoxLayout()
        status.setSpacing(14)
        self.spinner = Spinner()
        self.glyph = GlyphLabel("check", 36)
        status.addWidget(self.spinner)
        status.addWidget(self.glyph)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = label("", "hint", wrap=True)
        self.detail = label("", "caption", wrap=True)
        text.addWidget(self.title)
        text.addWidget(self.detail)
        status.addLayout(text, 1)
        root.addLayout(status)

        self.notes = QTextBrowser()
        self.notes.setOpenExternalLinks(True)
        self.notes.setObjectName("Card")
        root.addWidget(self.notes, 1)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        root.addWidget(self.bar)
        root.addStretch(0)

        buttons = QHBoxLayout()
        self.page_btn = QPushButton("View on GitHub")
        self.page_btn.clicked.connect(self._open_page)
        buttons.addWidget(self.page_btn)
        buttons.addStretch(1)
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self._close_or_cancel)
        buttons.addWidget(self.close_btn)
        self.action_btn = QPushButton("")
        self.action_btn.setProperty("accent", True)
        self.action_btn.clicked.connect(self._action)
        buttons.addWidget(self.action_btn)
        root.addLayout(buttons)

        pal = theme.current()
        self.setStyleSheet(theme.stylesheet(pal) + f"""
            QTextBrowser {{ background: {pal.card}; color: {pal.text}; border: 1px solid {pal.stroke};
                            border-radius: 8px; padding: 8px; }}
            QProgressBar {{ background: {pal.control}; border: none; border-radius: 3px; }}
            QProgressBar::chunk {{ background: {pal.accent}; border-radius: 3px; }}""")
        win32.set_dark_title_bar(int(self.winId()), pal.dark)
        self.check()

    # ------------------------------------------------------------------ #
    def _set(self, state: str, title: str, detail: str = "", action: str = "", busy: bool = False,
             glyph: str = "check", glyph_color: str | None = None, close: str = "Close") -> None:
        self.state = state
        self.title.setText(title)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        self.spinner.setVisible(busy)
        self.glyph.setVisible(not busy)
        self.glyph.set_glyph(glyph, glyph_color)
        self.action_btn.setText(action)
        self.action_btn.setVisible(bool(action))
        self.close_btn.setText(close)
        self.notes.setVisible(state in ("available", "downloading") and bool(self.info and self.info.notes))
        self.bar.setVisible(state == "downloading")
        self.page_btn.setVisible(self.info is not None or state == "error")

    def check(self) -> None:
        self.info = None
        self._set("checking", "Checking for updates…", "DeskGuard only goes online when you ask it to.", busy=True)
        self._start(UpdateWorker("check", check_fn=self.app.update_check_fn))

    def _start(self, worker: UpdateWorker) -> None:
        self.worker = worker
        _alive.add(worker)
        worker.finished.connect(lambda w=worker: _alive.discard(w))
        worker.checked.connect(self._on_checked)
        worker.progress.connect(self._on_progress)
        worker.downloaded.connect(self._on_downloaded)
        worker.failed.connect(self._on_failed)
        worker.start()

    def _on_checked(self, info: updater.UpdateInfo | None, error: str) -> None:
        self.app.note_update_check()
        pal = theme.current()
        if error:
            self._set("error", "Couldn't check for updates", error, "Try again", glyph="alert",
                      glyph_color=pal.warning)
            return
        if info is None:
            self._set("uptodate", "You're up to date", f"DeskGuard {__version__} is the latest version.",
                      glyph="check", glyph_color=pal.success)
            return
        self.info = info
        size = f" · {info.installer_size / 1048576:.0f} MB" if info.installer_size else ""
        self.notes.setMarkdown(info.notes or "")
        if updater.is_frozen():
            self._set("available", f"DeskGuard {info.version} is available",
                      f"You have {__version__}{size}. DeskGuard will close, update and reopen; "
                      "your settings and face profile are kept.", "Update now", glyph="shield",
                      glyph_color=pal.accent, close="Later")
        else:
            self._set("available", f"DeskGuard {info.version} is available",
                      "You're running DeskGuard from source – update it with git pull.",
                      glyph="shield", glyph_color=pal.accent, close="Later")

    def _download(self) -> None:
        assert self.info is not None
        self.bar.setRange(0, 0)
        self._set("downloading", f"Downloading DeskGuard {self.info.version}…", "", busy=True, close="Cancel")
        self._start(UpdateWorker("download", self.info, download_fn=self.app.update_download_fn))

    def _on_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            self.detail.setText(f"{done / 1048576:.1f} of {total / 1048576:.1f} MB")
        else:
            self.detail.setText(f"{done / 1048576:.1f} MB")
        self.detail.setVisible(True)

    def _on_downloaded(self, path) -> None:  # type: ignore[no-untyped-def]
        self._set("installing", "Installing – DeskGuard will restart in a moment.",
                  "The download was verified (SHA-256).", busy=True, close="Close")
        self.close_btn.setEnabled(False)
        self.app.install_update(path)

    def _on_failed(self, message: str) -> None:
        pal = theme.current()
        if message == "Download cancelled.":
            self._on_checked(self.info, "")
            return
        self._set("error", "The update wasn't installed", message, "Try again", glyph="alert",
                  glyph_color=pal.warning)

    def _action(self) -> None:
        if self.state == "available":
            self._download()
        elif self.state == "error":
            if self.info is not None:
                self._download()
            else:
                self.check()

    def _close_or_cancel(self) -> None:
        if self.state == "downloading" and self.worker is not None:
            self.worker.cancel()
        else:
            self.close()

    def _open_page(self) -> None:
        QDesktopServices.openUrl(QUrl(self.info.page_url if self.info else updater.RELEASES_PAGE))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        w = self.worker
        if w is not None and w.isRunning():
            w.cancel()
            for sig in (w.checked, w.progress, w.downloaded, w.failed):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
        super().closeEvent(event)
