"""Update check / download / install args against a local fake of the GitHub API."""

import hashlib
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from deskguard import updater
from deskguard.updater import UpdateError, check_latest, download, installer_args, is_newer, parse_version

PAYLOAD = b"MZ fake installer " * 5000
TEST_HOSTS = {"127.0.0.1"}


class FakeGitHub:
    def __init__(self):
        self.routes = {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                status, body, ctype = fake.routes.get(self.path, (404, b"{}", "application/json"))
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def release(self, tag="v9.1.0", assets=True, checksum=None, **extra):
        ver = tag.lstrip("v")
        name = f"DeskGuard-Setup-{ver}.exe"
        data = {"tag_name": tag, "body": "## New\n- faster", "html_url": f"{self.base}/page",
                "draft": False, "prerelease": False, "assets": []}
        data.update(extra)
        if assets:
            data["assets"] = [
                {"name": name, "size": len(PAYLOAD), "browser_download_url": f"{self.base}/dl/{name}"},
                {"name": name + ".sha256", "size": 90, "browser_download_url": f"{self.base}/dl/{name}.sha256"},
            ]
        digest = checksum or hashlib.sha256(PAYLOAD).hexdigest()
        self.routes["/latest"] = (200, json.dumps(data).encode(), "application/json")
        self.routes[f"/dl/{name}"] = (200, PAYLOAD, "application/octet-stream")
        self.routes[f"/dl/{name}.sha256"] = (200, f"{digest}  {name}\n".encode(), "text/plain")

    def close(self):
        self.server.shutdown()


@pytest.fixture
def gh():
    g = FakeGitHub()
    yield g
    g.close()


def check(gh, current="1.6.0"):
    return check_latest(current, url=f"{gh.base}/latest", test_hosts=TEST_HOSTS)


@pytest.mark.parametrize("text,expected", [("v1.6.0", (1, 6, 0)), ("1.6", (1, 6, 0)), ("v10.0.1", (10, 0, 1)),
                                           ("1.6.0-beta", None), ("latest", None), ("", None)])
def test_parse_version(text, expected):
    assert parse_version(text) == expected


def test_is_newer():
    assert is_newer("v1.10.0", "1.9.9") and not is_newer("1.6.0", "1.6.0") and not is_newer("1.5.9", "1.6.0")
    assert not is_newer("garbage", "1.0.0")


def test_newer_release_found(gh):
    gh.release("v9.1.0")
    info = check(gh)
    assert info.version == "9.1.0" and info.installer_name == "DeskGuard-Setup-9.1.0.exe"
    assert info.installer_size == len(PAYLOAD) and "faster" in info.notes


@pytest.mark.parametrize("tag", ["v1.6.0", "v1.5.0"])
def test_same_or_older_is_up_to_date(gh, tag):
    gh.release(tag)
    assert check(gh) is None


@pytest.mark.parametrize("extra", [{"draft": True}, {"prerelease": True}])
def test_draft_and_prerelease_ignored(gh, extra):
    gh.release("v9.1.0", **extra)
    assert check(gh) is None


def test_release_without_installer(gh):
    gh.release("v9.1.0", assets=False)
    with pytest.raises(UpdateError, match="without an installer"):
        check(gh)


@pytest.mark.parametrize("status,msg", [(404, "No DeskGuard releases"), (403, "rate limit"), (500, "error")])
def test_http_errors(gh, status, msg):
    gh.routes["/latest"] = (status, b"{}", "application/json")
    with pytest.raises(UpdateError, match=msg):
        check(gh)


def test_malformed_answer(gh):
    gh.routes["/latest"] = (200, b"<html>", "text/html")
    with pytest.raises(UpdateError, match="unexpected answer"):
        check(gh)


def test_offline():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()  # nothing listens here
    with pytest.raises(UpdateError, match="offline"):
        check_latest("1.6.0", url=f"http://127.0.0.1:{port}/latest", test_hosts=TEST_HOSTS)


def test_only_allow_listed_https_hosts():
    with pytest.raises(UpdateError, match="unexpected address"):
        updater._check_host("https://evil.example.com/DeskGuard-Setup.exe")
    with pytest.raises(UpdateError, match="unexpected address"):
        updater._check_host("http://github.com/x")  # plain http to a real host is refused
    updater._check_host("https://github.com/RuchiraJayamanna/DeskGuard/releases/download/v1/x.exe")
    updater._check_host("https://objects.githubusercontent.com/x")


def test_download_verifies_checksum(gh, tmp_path):
    gh.release("v9.1.0")
    info = check(gh)
    seen = []
    path = download(info, tmp_path, progress=lambda d, t: seen.append((d, t)), test_hosts=TEST_HOSTS)
    assert path.read_bytes() == PAYLOAD and path.name == "DeskGuard-Setup-9.1.0.exe"
    assert seen[-1] == (len(PAYLOAD), len(PAYLOAD))
    assert not list(tmp_path.glob("*.part"))


def test_checksum_mismatch_deletes_file(gh, tmp_path):
    gh.release("v9.1.0", checksum="0" * 64)
    info = check(gh)
    with pytest.raises(UpdateError, match="checksum mismatch"):
        download(info, tmp_path, test_hosts=TEST_HOSTS)
    assert list(tmp_path.iterdir()) == []


def test_bad_checksum_file(gh, tmp_path):
    gh.release("v9.1.0")
    info = check(gh)
    gh.routes["/dl/DeskGuard-Setup-9.1.0.exe.sha256"] = (200, b"not a hash", "text/plain")
    with pytest.raises(UpdateError, match="checksum file"):
        download(info, tmp_path, test_hosts=TEST_HOSTS)


def test_cancel_and_size_limit(gh, tmp_path, monkeypatch):
    gh.release("v9.1.0")
    info = check(gh)
    with pytest.raises(UpdateError, match="cancelled"):
        download(info, tmp_path, cancelled=lambda: True, test_hosts=TEST_HOSTS)
    assert list(tmp_path.iterdir()) == []
    monkeypatch.setattr(updater, "MAX_DOWNLOAD", 1000)
    with pytest.raises(UpdateError, match="unexpectedly large"):
        download(info, tmp_path, test_hosts=TEST_HOSTS)


def test_installer_args_update_in_place():
    args = installer_args(Path("C:/u/DeskGuard-Setup-9.1.0.exe"), Path("D:/DeskGuard"))
    assert args[0].endswith("DeskGuard-Setup-9.1.0.exe")
    for flag in ("/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1"):
        assert flag in args
    assert any(a.startswith("/DIR=") and a.endswith("DeskGuard") for a in args)


def test_cleanup_old_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "updates_dir", lambda: tmp_path)
    (tmp_path / "DeskGuard-Setup-1.0.0.exe").write_bytes(b"x")   # older than us: done, remove
    (tmp_path / "DeskGuard-Setup-99.0.0.exe").write_bytes(b"x")  # newer: keep
    (tmp_path / "half.exe.part").write_bytes(b"x")
    updater.cleanup_old_downloads()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["DeskGuard-Setup-99.0.0.exe"]


def test_run_cli(monkeypatch, tmp_path):
    info = updater.UpdateInfo("9.1.0", "", "https://github.com/a", "DeskGuard-Setup-9.1.0.exe", 1,
                              "https://github.com/b", "https://github.com/p")
    lines = []
    monkeypatch.setattr(updater, "check_latest", lambda: None)
    assert updater.run_cli(True, lines.append) == 0 and "up to date" in lines[-1]
    monkeypatch.setattr(updater, "check_latest", lambda: info)
    assert updater.run_cli(False, lines.append) == 2
    monkeypatch.setattr(updater, "is_frozen", lambda: False)
    assert updater.run_cli(True, lines.append) == 1 and "git pull" in lines[-1]
    monkeypatch.setattr(updater, "is_frozen", lambda: True)
    installer = tmp_path / "DeskGuard-Setup-9.1.0.exe"

    def fake_download(i, progress=None):
        progress(1, 2)
        progress(2, 2)
        return installer
    launched = []
    monkeypatch.setattr(updater, "download", fake_download)
    monkeypatch.setattr(updater, "launch_installer", lambda p: launched.append(p))
    assert updater.run_cli(True, lines.append) == 0 and launched == [installer]
    monkeypatch.setattr(updater, "check_latest", lambda: (_ for _ in ()).throw(UpdateError("offline")))
    assert updater.run_cli(True, lines.append) == 1 and "offline" in lines[-1]
