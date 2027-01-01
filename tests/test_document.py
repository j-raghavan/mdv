import random
import re
from pathlib import Path

import pytest

from mdv.document import render

_ANSI = re.compile(r"\x1b\[[\d;]*m|\x1b\]8;[^\x1b]*\x1b\\")
PIECES = ["# ", "- ", "> ", "1. ", "|", "a|b\n-|-\n", "```", "$", "$$", "==", "**", "_", "~", "<b>", "</b>", "<x", "&#27;",
          "\x1b[31m", "[^1]", "[^1]: ", "[a](b)", "![", "](", "\n", "\n\n", "    ", "word ", "\\", "{", "^", "---\n", "\x9b", "漢字", ":+1:",
          "[!NOTE]\n", "- [ ] ", ": ", "<!--", "<a href='", "'>"]


def test_empty_document():
    assert render("", width=40, base=Path()) == "\n"


def test_windows_line_endings(plain):
    assert plain("a\r\n\r\nb\rc") == "a\n\nb c"


@pytest.mark.parametrize(
    "source",
    ["\x1b[31mred", "\x9b31mred", "`\x1b]0;title\x07`", "<p>&#27;[31mred</p>", "<a href='https://e.org/&#27;[31m'>x</a>",
     "```\n\x1b[2J\n```", "$\x1b[2J$", "---\na: \x1b[2J\n---"],
)
def test_document_cannot_send_escape_sequences(plain, coloured, source):
    assert not re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", plain(source))
    assert not re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", _ANSI.sub("", coloured(source)))


@pytest.mark.parametrize("seed", range(300))
def test_any_input_renders_safely(seed):
    pick = random.Random(seed)
    source = "".join(pick.choices(PIECES, k=pick.randint(1, 40)))
    for colour in (None, "standard"):
        output = render(source, width=pick.choice([20, 40, 80]), base=Path("/docs"), colour=colour)
        assert output.endswith("\n")
        assert not re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", _ANSI.sub("", output)), source
