import random
import re
import time
from pathlib import Path

import pytest

from mdv.document import render

_ANSI = re.compile(r"\x1b\[[\d;]*m|\x1b\]8;[^\x1b]*\x1b\\")
PIECES = [
    "# ",
    "- ",
    "> ",
    "1. ",
    "|",
    "a|b\n-|-\n",
    "```",
    "$",
    "$$",
    "==",
    "**",
    "_",
    "~",
    "<b>",
    "</b>",
    "<x",
    "&#157;",
    "<td>",
    "<a href=b>",
    "$x$",
    "<i>",
    "\x1b[31m",
    "[^1]",
    "[^1]: ",
    "[a](b)",
    "![",
    "](",
    "\n",
    "\n\n",
    "    ",
    "word ",
    "\\",
    "{",
    "^",
    "---\n",
    "\x9b",
    "漢字",
    ":+1:",
    "[!NOTE]\n",
    "- [ ] ",
    ": ",
    "<!--",
    "<a href='",
    "'>",
]


def test_empty_document():
    assert render("", width=40, base=Path()) == "\n"


def test_windows_line_endings(plain):
    assert plain("a\r\n\r\nb\rc") == "a\n\nb c"


@pytest.mark.parametrize(
    "source",
    [
        "\x1b[31mred",
        "\x9b31mred",
        "`\x1b]0;title\x07`",
        "<p>&#157;0;title&#144;x</p>",
        "<a href='https://e.org/&#27;[31m'>x</a>",
        "```\n\x1b[2J\n```",
        "$\x1b[2J$",
        "---\na: \x1b[2J\n---",
    ],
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


@pytest.mark.parametrize(
    ("start", "repeated", "end"),
    [
        ("<div>", "<script>", ""),
        ("<div>", "<!--", ""),
        ("<div>", "<script ", ""),
        ("<div>", "<b>x ", ""),
        ("<div>" + "<b>" * 2000, "</i>", ""),
        ("<table>\n", "<tr><td>a<td>b\n", "</table>"),
        ("<ul>", "<li>x", ""),
        ("", "$a ", ""),
        ("", "==a ", ""),
    ],
)
def test_time_grows_in_line_with_the_input(start, repeated, end):
    def seconds(count):
        source = start + repeated * count + end
        begin = time.process_time()
        render(source, width=80, base=Path())
        return time.process_time() - begin

    # Eight times the input takes about 8 times as long, or 64 times if the work is quadratic.
    small = min(seconds(1000) for _ in range(3))
    assert seconds(8000) < 24 * max(small, 0.002)


@pytest.mark.parametrize("depth", [49, 50, 99, 100, 150, 400, 2000])
@pytest.mark.parametrize("marker", ["> ", "- ", "1. ", "> - "])
def test_nesting_never_loses_text(plain, marker, depth):
    assert "inner" in plain(marker * depth + "inner")


@pytest.mark.parametrize("depth", [50, 120, 400])
def test_every_level_of_a_deep_list_is_shown(plain, depth):
    words = plain("\n".join(f"{'  ' * level}- word{level}" for level in range(depth)), width=100).split()
    assert [word for word in words if word.startswith("word")] == [f"word{level}" for level in range(depth)]


def test_hopelessly_nested_document_is_shown_as_source(plain):
    source = "**a " * 2000 + "\x1b" + "b**" * 2000
    assert "".join(plain(source).split()) == "".join(source.replace("\x1b", "").split())
