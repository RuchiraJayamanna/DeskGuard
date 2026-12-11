"""Runs the update check / download off the GUI thread."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from deskguard import updater

log = logging.getLogger(__name__)


class UpdateWorker(QThread):
    checked = Signal(object, str)      # UpdateInfo | None, error message ("" = ok)
    progress = Signal(int, int)        # bytes done, bytes total
    downloaded = Signal(object)        # Path of the verified installer
    failed = Signal(str)

    def __init__(self, task: str, info: updater.UpdateInfo | None = None, parent=None,  # type: ignore[no-untyped-def]
                 check_fn=updater.check_latest, download_fn=updater.download) -> None:
        super().__init__(parent)
        self.task, self.info = task, info
        self._check_fn, self._download_fn = check_fn, download_fn
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            if self.task == "check":
                self.checked.emit(self._check_fn(), "")
            else:
                assert self.info is not None
                path: Path = self._download_fn(self.info, progress=lambda d, t: self.progress.emit(d, t),
                                               cancelled=lambda: self._cancel)
                self.downloaded.emit(path)
        except updater.UpdateError as exc:
            if self.task == "check":
                self.checked.emit(None, str(exc))
            else:
                self.failed.emit(str(exc))
        except Exception:  # never let an update problem crash DeskGuard
            log.exception("Update %s failed", self.task)
            msg = "Something went wrong while checking for updates (details are in the log)."
            if self.task == "check":
                self.checked.emit(None, msg)
            else:
                self.failed.emit(msg)
