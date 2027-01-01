"""Runs the real command: through pipes, and in a pseudo-terminal where the screen size matters."""

import fcntl
import os
import pty
import signal
import struct
import subprocess
import sys
import termios

import pytest

from mdv import cli, pager

MDV = [sys.executable, "-m", "mdv"]
LONG = "\n\n".join(f"line {number}" for number in range(100))


@pytest.fixture
def note(tmp_path):
    def write(text):
        path = tmp_path / "note.md"
        path.write_bytes(text if isinstance(text, bytes) else text.encode())
        return str(path)

    return write


def run(*arguments, **options):
    return subprocess.run([*MDV, *arguments], capture_output=True, timeout=20, **options)


def run_in_terminal(*arguments, rows=24, columns=80, **environ):
    """Run mdv in a terminal of the given size and return everything it printed."""
    settings = {
        key: value for key, value in os.environ.items() if key not in {"PAGER", "MDV_PAGER", "LESS", "NO_COLOR"}
    }
    settings |= {"TERM": "xterm-256color", **environ}
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
    process = subprocess.Popen([*MDV, *arguments], stdin=slave, stdout=slave, stderr=slave, env=settings)
    os.close(slave)
    output = b""
    try:
        while chunk := os.read(master, 65536):
            output += chunk
    except OSError:  # how Linux reports that the other end closed
        pass
    os.close(master)
    return process.wait(timeout=20), output.decode()


def test_piped_output_is_plain(note):
    result = run(note("**a** [b](https://e.org)"))
    assert (result.returncode, result.stdout) == (0, b"a b (https://e.org)\n")


@pytest.mark.parametrize("arguments", [[], ["-"]])
def test_reads_a_pipe(arguments):
    assert run(*arguments, input=b"# a").stdout.startswith(b"a\n")


def test_colour_choices(note):
    assert b"\x1b[1m" in run("--color", "always", note("**a**")).stdout
    assert "\x1b[1m" in run_in_terminal(note("**a**"))[1]
    assert "\x1b[1m" not in run_in_terminal("--color", "never", note("**a**"))[1]


def test_asking_for_colour_outranks_no_color(note):
    environ = os.environ | {"NO_COLOR": "1"}
    assert b"\x1b[31ma" in run("--color", "always", note("`a`"), env=environ).stdout
    assert "\x1b[31ma" in run_in_terminal("--color", "always", note("`a`"), NO_COLOR="1")[1]


def test_width(note):
    assert run(note("***")).stdout.decode() == "─" * 80 + "\n"
    assert run("-w", "20", note("***")).stdout.decode() == "─" * 20 + "\n"
    assert "─" * 50 + "\r\n" in run_in_terminal("--color=never", note("***"), columns=50)[1]
    assert "─" * 100 + "\r\n" in run_in_terminal("--color=never", note("***"), columns=200)[1]


@pytest.mark.parametrize("width", ["5", "-3", "wide"])
def test_bad_width(width):
    result = run(f"--width={width}", "x.md")
    assert result.returncode == 2 and b"20 or more" in result.stderr


def test_width_never_exceeds_the_terminal(note):
    assert "─" * 50 + "\r\n" in run_in_terminal("-w", "90", "--color=never", note("***"), columns=50)[1]
    assert "\n" + "─" * 10 + "\r\n" in "\n" + run_in_terminal("--color=never", note("***"), columns=10)[1]


def test_relative_links_start_from_the_folder_of_the_file(note, tmp_path):
    assert f";{tmp_path.as_uri()}/other.md\x1b" in run("--color", "always", note("[a](other.md)")).stdout.decode()


def test_terminal_without_links_gets_addresses(note):
    path = note("**a** [b](https://e.org)")
    assert run_in_terminal(path, TERM="dumb")[1] == "a b (https://e.org)\r\n"


def test_no_color(note):
    output = run_in_terminal(note("**a** `b` [c](https://e.org)"), NO_COLOR="1")[1]
    assert "\x1b[1ma" in output and "\x1b[31m" not in output and ";https://e.org\x1b" in output


def test_odd_encodings(note):
    assert run(note(b"\xef\xbb\xbf# a")).stdout.startswith(b"a\n")
    assert run(note(b"caf\xe9")).stdout.decode() == "caf\ufffd\n"
    assert run(note("é"), env={**os.environ, "LC_ALL": "C", "PYTHONIOENCODING": "ascii"}).stdout.decode() == "é\n"


def test_unreadable_files(tmp_path):
    missing = run(str(tmp_path / "missing.md"))
    assert missing.returncode == 1 and missing.stderr.endswith(b"missing.md: No such file or directory\n")
    assert run(str(tmp_path)).stderr.endswith(b"Is a directory\n")


@pytest.mark.parametrize("arguments", [["\x1b]0;x\x07.md"], ["a", "\x1b[31m"]])
def test_error_messages_cannot_send_escape_sequences(arguments):
    result = run(*arguments)
    assert result.returncode and result.stderr and not set(b"\x1b\x07") & set(result.stderr)


def shell(command):
    return subprocess.run(["bash", "-c", command], capture_output=True, timeout=20)


@pytest.mark.parametrize(
    ("redirection", "code", "message"),
    [
        ("<&-", 2, b"give a file to read"),
        ("- <&-", 2, b"give a file to read"),
        ("{note} >&-", 1, b"mdv: standard output is closed"),
        ("{note} >/dev/full", 1, b"mdv: cannot write: No space left on device"),
    ],
)
def test_broken_streams_give_a_short_message(note, redirection, code, message):
    result = shell(f"{sys.executable} -m mdv {redirection.format(note=note('a'))}")
    assert result.returncode == code and message in result.stderr and b"Traceback" not in result.stderr


@pytest.mark.parametrize("moment", ["_read", "render"])
def test_ctrl_c_is_quiet(note, monkeypatch, capfd, moment):
    def interrupt(*_arguments, **_options):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, moment, interrupt)
    assert cli.main([note("a")]) == 130
    assert capfd.readouterr() == ("", "")


def test_no_file_and_no_pipe():
    code, output = run_in_terminal()
    assert code == 2 and "give a file to read" in output


def test_reader_that_closes_early_is_not_an_error(note):
    command = f"{sys.executable} -m mdv {note(LONG * 50)} | head -1"
    result = subprocess.run(["bash", "-o", "pipefail", "-c", command], capture_output=True, timeout=20)
    assert (result.returncode, result.stdout, result.stderr) == (0, b"line 0\n", b"")
    short = subprocess.run(
        ["bash", "-o", "pipefail", "-c", f"(sleep 0.5; {sys.executable} -m mdv {note('a')}) | true"],
        capture_output=True,
        timeout=20,
    )
    assert (short.returncode, short.stderr) == (0, b"")


PAGER = "sed s/^/paged:/"


def test_pages_only_what_does_not_fit(note):
    path = note("a\n\nb\n\nc")  # five lines
    assert "paged:" not in run_in_terminal(path, rows=6, PAGER=PAGER)[1]
    assert "paged:" in run_in_terminal(path, rows=5, PAGER=PAGER)[1]


def test_pager_can_be_turned_off(note):
    path = note(LONG)
    assert "paged:" not in run_in_terminal("-P", path, PAGER=PAGER)[1]
    assert "paged:" in run_in_terminal(path, PAGER="cat", MDV_PAGER=PAGER)[1]


@pytest.mark.parametrize("command", ["/no/such/pager", "sh -c nope", "true"])
def test_pager_that_fails_or_quits_early(note, command):
    code, output = run_in_terminal(note(LONG), PAGER=command)
    assert code == 0 and "Traceback" not in output
    assert ("line 99" in output) == (command != "true")


def known_release(tmp_path, version):
    """Settings for a run that finds this version in its cache, checked just now."""
    path = tmp_path / "known" / "mdv" / "latest-version"
    path.parent.mkdir(parents=True)
    path.write_text(version)
    return {"XDG_CACHE_HOME": str(tmp_path / "known"), "MDV_NO_UPDATE_CHECK": ""}


def test_new_release_is_mentioned_after_the_document(note, tmp_path):
    path, settings = note("a\n\nb\n\nc"), known_release(tmp_path, "99.0.0")  # five lines, then two for the notice
    output = run_in_terminal(path, rows=8, PAGER=PAGER, **settings)[1]
    assert output.startswith("a\r\n") and "c\r\n\r\nmdv 99.0.0 is available" in output
    assert run_in_terminal(path, rows=7, PAGER=PAGER, **settings)[1].startswith("paged:a")
    # At 40 columns the notice takes two rows itself.
    assert run_in_terminal(path, rows=9, columns=40, PAGER=PAGER, **settings)[1].startswith("a")
    assert run_in_terminal(path, rows=8, columns=40, PAGER=PAGER, **settings)[1].startswith("paged:a")
    assert "available" not in run_in_terminal(path, PAGER=PAGER)[1]


def test_piped_output_never_mentions_a_release(note, tmp_path):
    result = run(note("a"), env={**os.environ, **known_release(tmp_path, "99.0.0")})
    assert (result.stdout, result.stderr) == (b"a\n", b"")


@pytest.mark.parametrize(
    ("environ", "command"),
    [
        ({}, ["less", "-R"]),
        ({"PAGER": ""}, ["less", "-R"]),
        ({"PAGER": "  "}, ["less", "-R"]),
        ({"PAGER": "/usr/bin/less -i"}, ["/usr/bin/less", "-i", "-R"]),
        ({"PAGER": "most"}, ["most"]),
        ({"PAGER": "most", "MDV_PAGER": "bat -p"}, ["bat", "-p"]),
        ({"PAGER": "'unclosed"}, ["less", "-R"]),
    ],
)
def test_pager_command(environ, command):
    assert pager._command(environ) == command


def test_ctrl_c_goes_to_the_pager_and_is_restored(monkeypatch, capfd):
    before = signal.getsignal(signal.SIGINT)
    script = "import os,signal,sys; os.kill(os.getppid(), signal.SIGINT); sys.stdout.write(sys.stdin.read())"
    assert pager._page("text\n", [sys.executable, "-c", script])
    assert capfd.readouterr().out == "text\n"
    assert signal.getsignal(signal.SIGINT) is before


def test_main_in_process(note, capsysbinary, monkeypatch, tmp_path):
    assert cli.main([note("*a*")]) == 0
    assert cli.main([str(tmp_path / "none")]) == 1
    assert capsysbinary.readouterr().out == b"a\n"
