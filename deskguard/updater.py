"""Manual update check and install from GitHub Releases (no Qt).

Privacy: DeskGuard goes online only when you press "Check for updates". The
only request is for the latest release of the public repository; it carries a
generic User-Agent and no IDs, settings or personal data.

Integrity: HTTPS plus a SHA-256 checksum published with each release protects
against corrupted or tampered downloads in transit. It does not protect
against a compromised GitHub account (the installer is not code-signed).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from deskguard import __version__
from deskguard.config import log_dir

log = logging.getLogger(__name__)

REPO = "RuchiraJayamanna/DeskGuard"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
ALLOWED_HOSTS = {"api.github.com", "github.com", "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com"}
TIMEOUT_S = 10
MAX_DOWNLOAD = 300 * 1024 * 1024
CHUNK = 64 * 1024


class UpdateError(Exception):
    """Raised with a message that can be shown to the user as-is."""


@dataclass
class UpdateInfo:
    version: str
    notes: str
    installer_url: str
    installer_name: str
    installer_size: int
    checksum_url: str
    page_url: str


def parse_version(text: str) -> tuple[int, ...] | None:
    """'v1.6.0' / '1.6' -> (1, 6, 0); anything else -> None."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", (text or "").strip())
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())


def is_newer(candidate: str, current: str) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    return a is not None and b is not None and a > b


def updates_dir() -> Path:
    return log_dir() / "updates"


def is_frozen() -> bool:
    """True when running as the built DeskGuard.exe (only then can it self-update)."""
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    return Path(sys.executable).resolve().parent if is_frozen() else Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------------- #
# Network (standard library; ssl is imported only when a check runs)
# --------------------------------------------------------------------------- #
def _check_host(url: str, test_hosts: set[str] | None = None) -> None:
    parsed = urlparse(url)
    allowed = ALLOWED_HOSTS | (test_hosts or set())
    if parsed.hostname not in allowed or (parsed.scheme != "https" and parsed.hostname not in (test_hosts or set())):
        raise UpdateError("Refusing to download from an unexpected address.")


def _open(url: str, test_hosts: set[str] | None = None):  # type: ignore[no-untyped-def]
    import ssl
    import urllib.error
    import urllib.request

    _check_host(url, test_hosts)
    req = urllib.request.Request(url, headers={
        "User-Agent": f"DeskGuard-Updater/{__version__}",
        "Accept": "application/vnd.github+json" if "api.github.com" in url else "application/octet-stream",
    })
    ctx = ssl.create_default_context()  # Windows certificate store
    try:
        resp = urllib.request.urlopen(req, timeout=TIMEOUT_S, context=ctx)  # noqa: S310 - https, allow-listed
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError("No DeskGuard releases have been published yet.") from exc
        if exc.code in (403, 429):
            raise UpdateError("GitHub's rate limit was reached. Try again in a few minutes.") from exc
        raise UpdateError(f"GitHub answered with an error ({exc.code}). Try again later.") from exc
    except (urllib.error.URLError, OSError, ssl.SSLError) as exc:
        raise UpdateError("You're offline or GitHub can't be reached. Check the connection and try again.") from exc
    # Redirects must also stay on allow-listed hosts.
    _check_host(resp.geturl(), test_hosts)
    return resp


def check_latest(current: str = __version__, url: str = API_URL,
                 test_hosts: set[str] | None = None) -> UpdateInfo | None:
    """The newer release, or None if `current` is up to date."""
    with _open(url, test_hosts) as resp:
        try:
            data = json.loads(resp.read(2_000_000).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise UpdateError("GitHub sent an unexpected answer. Try again later.") from exc
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    tag = str(data.get("tag_name", ""))
    version = parse_version(tag)
    if version is None:
        raise UpdateError(f"The latest release has an unexpected version tag ({tag!r}).")
    if not is_newer(tag, current):
        return None
    vtext = ".".join(map(str, version))
    name = f"DeskGuard-Setup-{vtext}.exe"
    assets = {a.get("name"): a for a in data.get("assets", []) if isinstance(a, dict)}
    inst, chk = assets.get(name), assets.get(name + ".sha256")
    if inst is None or chk is None:
        raise UpdateError(f"DeskGuard {vtext} was published without an installer or checksum. "
                          "Download it from the releases page instead.")
    return UpdateInfo(
        version=vtext,
        notes=str(data.get("body") or ""),
        installer_url=str(inst.get("browser_download_url", "")),
        installer_name=name,
        installer_size=int(inst.get("size") or 0),
        checksum_url=str(chk.get("browser_download_url", "")),
        page_url=str(data.get("html_url") or RELEASES_PAGE),
    )


def download(info: UpdateInfo, dest: Path | None = None,
             progress: Callable[[int, int], None] | None = None,
             cancelled: Callable[[], bool] | None = None,
             test_hosts: set[str] | None = None) -> Path:
    """Download and verify the installer. Returns its path."""
    dest = dest or updates_dir()
    dest.mkdir(parents=True, exist_ok=True)
    if info.installer_size > MAX_DOWNLOAD:
        raise UpdateError("The update is unexpectedly large; not downloading it.")

    with _open(info.checksum_url, test_hosts) as resp:
        text = resp.read(4096).decode("ascii", "replace")
    m = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    if not m:
        raise UpdateError("The release's checksum file is missing or invalid; nothing was installed.")
    expected = m.group(1).lower()

    target = dest / info.installer_name
    part = target.with_suffix(target.suffix + ".part")
    h = hashlib.sha256()
    done = 0
    try:
        with _open(info.installer_url, test_hosts) as resp, part.open("wb") as fh:
            total = int(resp.headers.get("Content-Length") or info.installer_size or 0)
            while True:
                if cancelled is not None and cancelled():
                    raise UpdateError("Download cancelled.")
                chunk = resp.read(CHUNK)
                if not chunk:
                    break
                done += len(chunk)
                if done > MAX_DOWNLOAD:
                    raise UpdateError("The update is unexpectedly large; download stopped.")
                h.update(chunk)
                fh.write(chunk)
                if progress is not None:
                    progress(done, total)
        if h.hexdigest() != expected:
            raise UpdateError("The download was damaged (checksum mismatch). Nothing was installed – "
                              "please try again.")
        os.replace(part, target)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    log.info("Downloaded and verified %s (%d bytes)", target.name, done)
    return target


# --------------------------------------------------------------------------- #
# Install
# --------------------------------------------------------------------------- #
def installer_args(installer: Path, target_dir: Path) -> list[str]:
    """Silent Inno Setup run that installs over the running copy's folder and
    reopens DeskGuard afterwards (see installer/deskguard.iss: RELAUNCH)."""
    return [str(installer), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS",
            f"/DIR={target_dir}", "/RELAUNCH=1", f"/LOG={updates_dir() / 'install.log'}"]


def launch_installer(installer: Path, target_dir: Path | None = None) -> None:
    """Start the installer detached, so it outlives DeskGuard (which quits next)."""
    args = installer_args(installer, target_dir or app_dir())
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS  # type: ignore[attr-defined]
    subprocess.Popen(args, creationflags=flags, close_fds=True)  # noqa: S603 - our verified installer
    log.info("Installer started: %s", " ".join(args[1:]))


def run_cli(install: bool, log_fn: Callable[[str], None] | None = None) -> int:
    """`--check-updates` / `--update` from the command line. Returns an exit code:
    0 = up to date / update started, 1 = failed, 2 = update available (check only)."""
    say = log_fn or log.info
    try:
        info = check_latest()
    except UpdateError as exc:
        say(f"Update check failed: {exc}")
        return 1
    if info is None:
        say(f"DeskGuard {__version__} is up to date.")
        return 0
    say(f"DeskGuard {info.version} is available: {info.page_url}")
    if not install:
        return 2
    if not is_frozen():
        say("Running from source – update with git pull.")
        return 1
    last = [-1]

    def progress(done: int, total: int) -> None:
        pct = int(done * 100 / total) if total else -1
        if pct // 10 != last[0] // 10:
            last[0] = pct
            say(f"Downloading… {pct} %")
    try:
        path = download(info, progress=progress)
        launch_installer(path)
    except (UpdateError, OSError) as exc:
        say(f"Update failed: {exc}")
        return 1
    say(f"Installing DeskGuard {info.version}; it will reopen when done.")
    return 0


def cleanup_old_downloads() -> None:
    """Remove installers left over from an update that has finished."""
    d = updates_dir()
    if not d.is_dir():
        return
    for f in d.iterdir():
        if f.suffix in (".exe", ".part"):
            v = re.search(r"Setup-(\d+\.\d+\.\d+)", f.name)
            if f.suffix == ".part" or (v and not is_newer(v.group(1), __version__)):
                try:
                    f.unlink()
                except OSError:
                    pass
