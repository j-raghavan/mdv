"""The mdv command."""

import argparse
import math
import os
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from mdv import __version__, pager, updates
from mdv.document import render
from mdv.safety import clean

# Longer lines than this are hard to read, however wide the terminal is.
_MAX_WIDTH = 100
_MIN_WIDTH = 20
_INTERRUPTED = 130  # what shells expect after Ctrl-C


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command and return its exit code."""
    parser = _parser()
    options = parser.parse_args(argv)
    if options.update:
        try:
            return updates.update()
        except KeyboardInterrupt:
            return _INTERRUPTED
    if sys.stdin is None and options.file in {None, "-"} or options.file is None and sys.stdin.isatty():
        parser.error("give a file to read, or pipe Markdown in")
    if sys.stdout is None:
        return _fail("standard output is closed")
    try:
        source, base = _read(options.file)
    except OSError as error:
        return _fail(f"{options.file}: {error.strerror}")
    except KeyboardInterrupt:
        return _INTERRUPTED
    try:
        _show(source, base, options)
    except BrokenPipeError:
        _abandon_output()  # the reader closed early, as `mdv notes.md | head` does
    except OSError as error:
        _abandon_output()
        return _fail(f"cannot write: {error.strerror}")
    except KeyboardInterrupt:
        return _INTERRUPTED
    return 0


def _fail(message: str) -> int:
    # A file name can hold escape sequences too.
    print(f"mdv: {clean(message)}", file=sys.stderr)
    return 1


def _abandon_output() -> None:
    """Send what is still buffered nowhere, or Python would try to write it again on exit and complain."""
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        super().error(clean(message))


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="mdv", description="Read Markdown in the terminal.")
    parser.add_argument("file", nargs="?", help="the file to read; leave it out, or use -, to read a pipe")
    parser.add_argument(
        "-w", "--width", type=_width, help=f"columns to use, if the terminal has them (default: up to {_MAX_WIDTH})"
    )
    parser.add_argument("-P", "--no-pager", action="store_true", help="never open a pager")
    parser.add_argument(
        "--color", choices=["auto", "always", "never"], default="auto", help="when to use colour (default: auto)"
    )
    parser.add_argument("--update", action="store_true", help="install the latest release, then exit")
    parser.add_argument("--version", action="version", version=f"mdv {__version__}")
    return parser


def _width(value: str) -> int:
    if not value.isdecimal() or int(value) < _MIN_WIDTH:
        raise argparse.ArgumentTypeError(f"must be a number, {_MIN_WIDTH} or more")
    return int(value)


def _read(file: str | None) -> tuple[str, Path]:
    """Return the source and the folder its relative links start from."""
    if file is None or file == "-":
        data, base = sys.stdin.buffer.read(), Path.cwd()
    else:
        data, base = Path(file).read_bytes(), Path(file).parent
    return data.decode("utf-8-sig", errors="replace"), base


def _show(source: str, base: Path, options: argparse.Namespace) -> None:
    terminal = sys.stdout.isatty()
    columns, rows = shutil.get_terminal_size()
    width = options.width or _MAX_WIDTH
    if terminal or not options.width:
        width = min(width, columns)
    colour = None
    if options.color == "always":
        colour = "standard"
    elif options.color == "auto" and terminal:
        colour = "auto"
    text = render(source, width=width, base=base, colour=colour)
    sys.stdout.reconfigure(encoding="utf-8")
    news = updates.notice() if terminal and sys.stderr and sys.stderr.isatty() else None
    below = 1 + math.ceil(len(news) / columns) if news else 0  # a blank line and the notice, which may wrap
    if terminal and not options.no_pager:
        pager.show(text, height=rows - below)
    else:
        sys.stdout.write(text)
        sys.stdout.flush()
    if news:
        print(f"\n{news}", file=sys.stderr)
    if terminal:
        updates.check_in_background()
