"""Prepare (and optionally publish) a DeskGuard release for in-app updates.

    build.bat                         (builds dist\\DeskGuard-Setup-<version>.exe)
    python tools\\make_release.py      (writes the .sha256 + a release-notes template)
    python tools\\make_release.py --publish   (also creates the GitHub release via the API;
                                       needs a GITHUB_TOKEN environment variable)

DeskGuard's "Check for updates" looks at the latest GitHub release of
RuchiraJayamanna/DeskGuard and needs exactly these two assets:
    DeskGuard-Setup-<version>.exe
    DeskGuard-Setup-<version>.exe.sha256
The release tag must be v<version> (e.g. v1.6.1), not a draft or pre-release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskguard import __version__  # noqa: E402
from deskguard.updater import REPO  # noqa: E402


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare(version: str) -> tuple[Path, Path, Path]:
    installer = ROOT / "dist" / f"DeskGuard-Setup-{version}.exe"
    if not installer.is_file():
        sys.exit(f"{installer} not found – run build.bat first.")
    checksum = installer.with_name(installer.name + ".sha256")
    checksum.write_text(f"{sha256(installer)}  {installer.name}\n", encoding="ascii")
    notes = ROOT / "dist" / f"release-notes-{version}.md"
    if not notes.exists():
        notes.write_text(f"## DeskGuard {version}\n\n- What's new: …\n- Fixes: …\n\n"
                         "Update from DeskGuard: right-click → *Check for updates…*.\n", encoding="utf-8")
    return installer, checksum, notes


def _api(method: str, url: str, token: str, body: bytes | None = None,
         content_type: str = "application/json") -> dict:
    req = urllib.request.Request(url, data=body, method=method, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "DeskGuard-release-tool", "Content-Type": content_type,
    })
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310 - fixed GitHub API
        return json.loads(resp.read().decode("utf-8"))


def publish(version: str, installer: Path, checksum: Path, notes: Path, target: str = "") -> None:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        sys.exit("Set GITHUB_TOKEN (a token with 'contents: write' on the repository) to publish.")
    rel = _api("POST", f"https://api.github.com/repos/{REPO}/releases", token, json.dumps({
        "tag_name": f"v{version}", "name": f"DeskGuard {version}",
        "body": notes.read_text(encoding="utf-8"), "draft": False, "prerelease": False,
        **({"target_commitish": target} if target else {}),
    }).encode())
    upload = rel["upload_url"].split("{")[0]
    for f in (installer, checksum):
        _api("POST", f"{upload}?name={f.name}", token, f.read_bytes(), "application/octet-stream")
        print(f"uploaded {f.name}")
    print(f"Published: {rel['html_url']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=__version__)
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--target", default="", help="commit SHA or branch the tag points at (default: main)")
    args = ap.parse_args()
    installer, checksum, notes = prepare(args.version)
    print(f"Installer : {installer}\nChecksum  : {checksum}\nNotes     : {notes}\n")
    if args.publish:
        publish(args.version, installer, checksum, notes, args.target)
    else:
        print("To publish in the browser:\n"
              f"  1. Open https://github.com/{REPO}/releases/new\n"
              f"  2. Tag: v{args.version}   Title: DeskGuard {args.version}\n"
              f"  3. Paste the notes from {notes.name}\n"
              f"  4. Attach {installer.name} and {checksum.name}\n"
              "  5. Leave 'pre-release' unticked and press Publish release.\n"
              "DeskGuard copies that press 'Check for updates' will then offer this version.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
