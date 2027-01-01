"""Show text directly when it fits on the screen, and in a pager when it does not."""

import os
import shlex
import signal
import subprocess
import sys
from collections.abc import Mapping

# How a shell reports a command that it could not execute, or not find.
_NOT_RUN = {126, 127}


def show(text: str, *, height: int) -> None:
    """Page the text if it would scroll off a screen this many rows high."""
    fits = text.count("\n") < height  # the shell prompt needs the last row
    if fits or not _page(text, _command(os.environ)):
        sys.stdout.write(text)
        sys.stdout.flush()


def _command(environ: Mapping[str, str]) -> list[str]:
    try:
        command = shlex.split(environ.get("MDV_PAGER") or environ.get("PAGER") or "less")
    except ValueError:  # an unclosed quote
        command = []
    command = command or ["less"]
    if os.path.basename(command[0]) == "less":
        command.append("-R")  # without it, less shows colours as codes
    return command


def _page(text: str, command: list[str]) -> bool:
    """Run the pager until the reader leaves it. False if it could not be run."""
    environ = {**os.environ, "LESSCHARSET": "utf-8"}
    try:
        pager = subprocess.Popen(command, stdin=subprocess.PIPE, env=environ)
    except OSError:
        return False
    # Ctrl-C belongs to the pager while it is open. Set this after starting it, or it would inherit the setting.
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        pager.communicate(text.encode())  # copes with a reader who quits before the end
    finally:
        signal.signal(signal.SIGINT, previous)
    return pager.returncode not in _NOT_RUN
