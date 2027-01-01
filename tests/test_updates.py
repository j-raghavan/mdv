import http.client
import http.server
import io
import json
import os
import pty
import runpy
import sys
import threading
import time

import pytest

from mdv import __version__, cli, updates

NEWER = "99.0.0"


@pytest.fixture(autouse=True)
def checks_are_on(monkeypatch):
    monkeypatch.delenv("MDV_NO_UPDATE_CHECK")


@pytest.fixture
def found(tmp_path):
    """Store what an earlier check found."""

    def store(text, age=0):
        path = tmp_path / "cache" / "mdv" / "latest-version"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        os.utime(path, (time.time() - age,) * 2)
        return path

    return store


@pytest.fixture
def github(monkeypatch):
    """A local stand-in for GitHub's API. Call it with the status and body to answer with."""
    answer = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            answer["headers"] = dict(self.headers)
            self.send_response(answer["status"])
            self.end_headers()
            self.wfile.write(answer["body"])

        def log_message(self, *_arguments):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setattr(updates, "_LATEST_RELEASE", f"http://127.0.0.1:{server.server_port}/latest")

    def reply(body, status=200):
        answer.update(status=status, body=body if isinstance(body, bytes) else json.dumps(body).encode())
        return answer

    yield reply
    server.shutdown()
    server.server_close()


@pytest.fixture
def started(monkeypatch):
    """Record the processes that would be started."""
    commands = []
    monkeypatch.setattr(updates.subprocess, "Popen", lambda command, **options: commands.append((command, options)))
    return commands


def test_notice_names_both_versions_and_the_command(found):
    found(f"v{NEWER}\n")
    assert updates.notice() == (
        f"mdv {NEWER} is available, and you have {__version__}. To install it, run: mdv --update"
    )


@pytest.mark.parametrize(
    "text", ["", __version__, "0.0.9", "nonsense", "99.0.0\x1b[31m", "99.0.0; rm -rf ~", "99.0", "٩.0.0"]
)
def test_no_notice_without_a_newer_valid_version(found, text):
    found(text)
    assert updates.notice() is None


def test_no_notice_before_the_first_check():
    assert updates.notice() is None


@pytest.mark.parametrize(
    ("current", "latest", "newer"),
    [
        ("0.9.0", "0.10.0", True),
        ("0.9.0", "0.9.0", False),
        ("0.9.0", "0.8.10", False),
        ("0.2.0rc1", "0.2.0", True),
        ("0.2.0.dev1", "0.1.9", False),
        ("unknown", "0.1.0", True),
    ],
)
def test_versions_are_compared_as_numbers(monkeypatch, found, current, latest, newer):
    monkeypatch.setattr(updates, "__version__", current)
    found(latest)
    assert bool(updates.notice()) == newer


def test_user_without_a_home_can_still_read(monkeypatch, started):
    def no_home():
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.delenv("XDG_CACHE_HOME")
    monkeypatch.setattr(updates.Path, "home", no_home)
    updates.check_in_background()
    assert updates.notice() is None and not started


def test_checks_once_a_day(found, started):
    updates.check_in_background()
    updates.check_in_background()
    assert len(started) == 1
    found(NEWER, age=23 * 60 * 60)
    updates.check_in_background()
    assert len(started) == 1
    path = found(NEWER, age=25 * 60 * 60)
    updates.check_in_background()
    assert len(started) == 2
    assert path.read_text() == NEWER  # what is known already stays known if this check fails


def test_clock_that_was_wrong_does_not_stop_checks_for_good(found, started):
    found(NEWER, age=-365 * 24 * 60 * 60)
    updates.check_in_background()
    assert len(started) == 1


def test_background_process_is_detached_and_ignores_the_current_folder(started):
    updates.check_in_background()
    command, options = started[0]
    assert command == [sys.executable, "-I", "-m", "mdv.updates"]
    assert options["start_new_session"] and options["stdout"] == options["stderr"] == updates.subprocess.DEVNULL


def test_checks_can_be_turned_off(monkeypatch, found, started):
    path = found(NEWER, age=10**6)
    monkeypatch.setenv("MDV_NO_UPDATE_CHECK", "1")
    updates.check_in_background()
    assert updates.notice() is None and not started and path.exists()


def test_cache_that_cannot_be_written_is_not_an_error(monkeypatch, tmp_path, started):
    (tmp_path / "cache").write_text("a file, not a folder")
    updates.check_in_background()
    updates.save_latest()
    assert updates.notice() is None and not started


def test_cache_follows_the_xdg_specification(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    for value in ("", "relative/path"):
        monkeypatch.setenv("XDG_CACHE_HOME", value)
        assert updates._cache() == tmp_path / ".cache" / "mdv" / "latest-version"


def test_latest_release_is_saved(github, found):
    path = found("")
    answer = github({"tag_name": f"v{NEWER}"})
    updates.save_latest()
    assert path.read_text() == NEWER
    assert answer["headers"]["User-Agent"] == "mdv"


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b"{}", 404),
        (b"not json", 200),
        (b"[]", 200),
        (b"{}", 200),
        (b'{"tag_name": null}', 200),
        (b'{"tag_name": "v1; ls"}', 200),
    ],
)
def test_bad_answer_changes_nothing_and_is_reported_by_update(github, found, capsys, body, status):
    path = found("1.2.3")
    github(body, status)
    updates.save_latest()
    assert path.read_text() == "1.2.3"
    assert updates.update() == 1
    assert capsys.readouterr().err.startswith("mdv: cannot find the latest release: ")


@pytest.mark.parametrize(
    "error", [http.client.IncompleteRead(b""), RecursionError(), TimeoutError("slow"), OSError("\x1b]0;title\x07")]
)
def test_network_trouble_is_a_short_message(monkeypatch, found, capsys, error):
    def fail(*_arguments, **_options):
        raise error

    path = found("1.2.3")
    monkeypatch.setattr(updates.urllib.request, "urlopen", fail)
    updates.save_latest()
    assert path.read_text() == "1.2.3" and updates.update() == 1
    message = capsys.readouterr().err
    assert message.startswith("mdv: cannot find the latest release") and "\x1b" not in message


def test_background_program_saves_the_latest_release(monkeypatch, found):
    path = found("")
    asked = []

    def answer(request, timeout):
        asked.append((request.full_url, timeout))
        return io.BytesIO(json.dumps({"tag_name": NEWER}).encode())

    monkeypatch.setattr(updates.urllib.request, "urlopen", answer)
    monkeypatch.delitem(sys.modules, "mdv.updates")
    runpy.run_module("mdv.updates", run_name="__main__")
    assert path.read_text() == NEWER
    assert asked == [("https://api.github.com/repos/j-raghavan/mdv/releases/latest", 10)]


@pytest.fixture
def screen(monkeypatch):
    """Make the named streams of this process a terminal."""
    master, slave = pty.openpty()
    files = []

    def connect(*names):
        for name in names:
            files.append(open(os.dup(slave), "w"))
            monkeypatch.setattr(sys, name, files[-1])

    yield connect
    for file in files:
        file.close()
    os.close(master)
    os.close(slave)


@pytest.mark.parametrize(("terminals", "checks"), [(["stdout", "stderr"], 1), (["stderr"], 0)])
def test_only_a_run_in_a_terminal_checks_for_releases(monkeypatch, tmp_path, screen, capfd, terminals, checks):
    calls = []
    monkeypatch.setattr(updates, "check_in_background", lambda: calls.append(1))
    (tmp_path / "a.md").write_text("a")
    screen(*terminals)
    assert cli.main([str(tmp_path / "a.md")]) == 0
    assert len(calls) == checks


def test_notice_stays_out_of_redirected_errors(tmp_path, found, started, screen, capfd):
    found(NEWER)
    (tmp_path / "a.md").write_text("a")
    screen("stdout")
    assert cli.main([str(tmp_path / "a.md")]) == 0
    assert capfd.readouterr().err == ""


def test_ctrl_c_during_an_update_is_quiet(monkeypatch, capfd):
    def interrupt():
        raise KeyboardInterrupt

    monkeypatch.setattr(updates, "update", interrupt)
    assert cli.main(["--update"]) == 130
    assert capfd.readouterr() == ("", "")


@pytest.fixture
def installed_with_uv(monkeypatch, tmp_path):
    (tmp_path / "uv-receipt.toml").touch()
    monkeypatch.setattr(updates.sys, "prefix", str(tmp_path))
    monkeypatch.setattr(updates.shutil, "which", lambda _name: "/bin/uv")


@pytest.fixture
def ran(monkeypatch):
    commands = []

    class Result:
        returncode = 3

    monkeypatch.setattr(updates.subprocess, "run", lambda command: commands.append(command) or Result)
    return commands


def test_update_installs_the_release_and_passes_the_exit_code_on(github, installed_with_uv, ran, capsys):
    github({"tag_name": f"v{NEWER}"})
    assert cli.main(["--update"]) == 3
    assert ran == [["/bin/uv", "tool", "install", "--force", f"git+https://github.com/j-raghavan/mdv@v{NEWER}"]]
    assert capsys.readouterr().out == f"Updating mdv from {__version__} to {NEWER}.\n"


@pytest.mark.parametrize("version", [__version__, "0.0.1"])
def test_update_never_reinstalls_or_goes_back(github, installed_with_uv, ran, capsys, version):
    github({"tag_name": f"v{version}"})
    assert updates.update() == 0 and not ran
    assert capsys.readouterr().out == f"mdv {__version__} is up to date.\n"


@pytest.mark.parametrize("missing", ["uv", "receipt"])
def test_update_leaves_other_kinds_of_installation_alone(
    github, installed_with_uv, ran, capsys, monkeypatch, tmp_path, missing
):
    github({"tag_name": f"v{NEWER}"})
    if missing == "uv":
        monkeypatch.setattr(updates.shutil, "which", lambda _name: None)
    else:
        (tmp_path / "uv-receipt.toml").unlink()
    assert updates.update() == 1 and not ran
    assert "Update it the way you installed it" in capsys.readouterr().err
