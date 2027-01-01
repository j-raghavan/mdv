import re
from textwrap import dedent

import pytest

from mdv.blocks import BlockRenderer


def test_headings(plain):
    assert plain("# One\n## *Two*\n### Three\n###### Six", width=20).split("\n\n") == [
        "One\n" + "━" * 20,
        "Two\n" + "─" * 20,
        "### Three",
        "###### Six",
    ]


@pytest.mark.parametrize(
    "heading", ["Registers", "What an instruction looks like", "From text to program"]
)
def test_headings_keep_every_letter(coloured, heading):
    assert heading in coloured(f"### {heading}")


def test_heading_styles(coloured):
    assert coloured("## A", width=20) == "\x1b[1;36mA\x1b[0m\n\x1b[1;36m" + "─" * 20 + "\x1b[0m"


@pytest.mark.parametrize(("level", "codes"), [(3, "1;4;34"), (4, "1;32"), (5, "1;33"), (6, "1;2")])
def test_small_headings_show_their_level_by_style_and_not_by_marker(coloured, plain, level, codes):
    source = f"{'#' * level} A"
    assert coloured(source) == f"\x1b[{codes}mA\x1b[0m"
    assert plain(source) == source


@pytest.mark.parametrize(
    ("kind", "colour"), [("NOTE", 34), ("TIP", 32), ("IMPORTANT", 35), ("WARNING", 33), ("CAUTION", 31)]
)
def test_alert_colours(coloured, kind, colour):
    assert coloured(f"> [!{kind}]\n> x").startswith(f"\x1b[{colour}m▌ \x1b[0m\x1b[1;{colour}m{kind.capitalize()}")


def test_table_header_is_bold(coloured):
    assert "\x1b[1ma" in coloured("| a |\n|---|\n| b |")


def test_tight_and_loose_lists(plain):
    assert plain("- a\n- b") == "• a\n• b"
    assert plain("- a\n\n- b") == "• a\n\n• b"


def test_nested_lists(plain):
    assert plain("- a\n  - b\n    - c\n      1. d\n- e") == "• a\n  ◦ b\n    ▪ c\n      1. d\n• e"


def test_ordered_list_lines_its_numbers_up(plain):
    assert plain("9. a\n10. b") == " 9. a\n10. b"


def test_task_list(plain):
    assert plain("- [ ] a\n- [x] b\n- c\n\n1. [x] d") == "☐ a\n☑ b\n• c\n\n1. ☑ d"


def test_empty_list_item(plain):
    assert plain("- a\n-\n- c") == "• a\n•\n• c"


def test_wrapped_item_keeps_its_indent(plain):
    assert plain("- aaaa bbbb cccc dddd", width=20) == "• aaaa bbbb cccc\n  dddd"


def test_quotes(plain):
    assert plain("> a\n>\n> > b") == "▌ a\n▌\n▌ ▌ b"


@pytest.mark.parametrize("kind", ["Note", "Tip", "Important", "Warning", "Caution"])
def test_alerts(plain, kind):
    assert plain(f"> [!{kind.upper()}]\n> Text") == f"▌ {kind}\n▌ Text"


def test_table(plain):
    source = "| a | b | c |\n|:--|:-:|--:|\n| `1` | 2 | 3 |\n| long | long | long |"
    assert plain(source) == dedent("""\
        ╭──────┬──────┬──────╮
        │ a    │  b   │    c │
        ├──────┼──────┼──────┤
        │ 1    │  2   │    3 │
        │ long │ long │ long │
        ╰──────┴──────┴──────╯""")


def test_table_wraps_without_losing_text(plain):
    output = plain("| a | b |\n|---|---|\n| x | " + "word " * 20 + "|", width=40)
    assert output.count("word") == 20
    assert max(map(len, output.split("\n"))) <= 40


@pytest.mark.parametrize("width", range(39, 53))
def test_table_never_splits_a_word_that_could_fit(plain, width):
    output = plain("| Register | Purpose |Saved by|Size|\n|--|--|--|--|\n| x0 | First argument | Caller | 64 bits |", width=width)
    assert output.startswith("╭") and max(map(len, output.split("\n"))) <= width
    for word in ("Register", "Purpose", "argument", "Caller", "Saved", "bits"):
        assert word in output


def test_table_keeps_a_long_word_whole_before_it_widens_other_columns(plain):
    output = plain("| a | b |\n|---|---|\n| internationalisation | " + "word " * 30 + "|", width=40)
    assert output.startswith("╭") and "internationalisation" in output


def test_table_shares_its_room_out(plain):
    wide = plain("| a | b |\n|---|---|\n| x | " + "word " * 30 + "|", width=40)
    assert wide.split("\n")[0] == "╭───┬" + "─" * 34 + "╮"


def test_table_with_a_long_address_is_still_a_table(plain):
    output = plain(f"| a | b | c |\n|---|---|---|\n| x | {'u' * 60} | y |", width=40)
    assert output.startswith("╭") and output.count("u") == 60


def test_table_too_wide_for_the_terminal_becomes_a_list(plain):
    header = "| one | two | three | four |\n|---|---|---|---|\n"
    assert plain(header + "| a | b | c | d |\n| e | f | g | h |", width=20) == (
        "one: a\ntwo: b\nthree: c\nfour: d\n\none: e\ntwo: f\nthree: g\nfour: h"
    )
    assert plain(header, width=20) == "one, two, three,\nfour"


def test_code_keeps_its_layout(plain):
    assert plain("```python\ndef f():\n\treturn 1\n\n\nx\n```") == (
        "    def f():\n        return 1\n\n\n    x"
    )
    assert plain("    indented\n      more") == "    indented\n      more"
    assert plain("```nosuchlanguage\na\n```") == "    a"


def test_code_is_highlighted(coloured):
    assert re.search(r"\x1b\[[\d;]*[39][1-6][\d;]*mdef\x1b", coloured("```python\ndef f(): pass\n```"))
    assert re.search(r"\x1b\[[\d;]*mdef f", coloured("```\ndef f(): pass\n```"))


def test_joined_emoji_in_code_are_all_shown(plain):
    assert plain("```py\n" + "👨\u200d👩\u200d👧" * 7 + "\n```", width=40).count("👧") == 7


def test_long_code_line_wraps_without_losing_text(plain):
    assert plain("```\n" + "x" * 50 + "\n```", width=30).replace(" ", "").replace("\n", "") == "x" * 50


@pytest.mark.parametrize("source", ["$$\nx^2\n$$", "```math\nx^2\n```"])
def test_maths_blocks(plain, source):
    assert plain(source) == "    x²"


def test_front_matter(plain):
    assert plain("---\ntitle: T\n---\n\ntext") == "    title: T\n\ntext"


def test_definition_list(plain):
    assert plain("Term\n: One\n: Two") == "Term\n    One\n    Two"


def test_footnotes_go_to_the_end(plain):
    assert plain("a[^x] b[^y]\n\n[^y]: Why\n[^x]: Ex\n\nend", width=20) == (
        "a[1] b[2]\n\nend\n\n" + "─" * 20 + "\n[1] Ex\n[2] Why"
    )


def test_footnote_that_ends_in_a_list(plain):
    assert plain("a[^x]\n\n[^x]:\n    - b", width=20) == "a[1]\n\n" + "─" * 20 + "\n[1] • b"


@pytest.mark.parametrize("quote", ["", "> "])
def test_footnote_inside_a_footnote_is_text(plain, quote):
    output = plain(f"a[^x]\n\n[^x]: {quote}[^y]: inner\n\n[^z]: unused", width=20)
    assert "[^y]: inner" in output and "unused" not in output


def test_rule(plain):
    assert plain("a\n\n***\n\nb", width=20) == "a\n\n" + "─" * 20 + "\n\nb"


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("<details><summary>More</summary>\n\n*in*\n\n</details>", "▾ More\n\nin"),
        ("<!-- gone -->\n\nkept", "kept"),
        ("<style>p { x }</style>\n\nkept", "kept"),
        ('<p align="center">\n  <b>a</b>\n  b\n</p>', "a b"),
        ("<ul><li>a</li><li>b</li></ul>", "• a\n• b"),
        ("<table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>2</td></tr></table>", "a  b\n1  2"),
        ("<pre>a\n  b</pre>", "a\n  b"),
        ("<div>a<hr>b</div>", "a\n───\nb"),
        ("<h1>a &amp; b</h1>", "a & b"),
        ("<table><tr><th>a<th>b<tr><td>1<td>2</table>", "a  b\n1  2"),
        ("<div>List<String> x</div>", "List<String> x"),
        ("<div>a<script>x()</script>b<SCRIPT>y</SCRIPT> <!-- c --> d", "ab d"),
        ("<div>a <!-- never ends", "a <!-- never ends"),
        ("<div><b>x<sup>2</sup></b> y", "x² y"),
    ],
)
def test_html_blocks(plain, source, expected):
    assert plain(source) == expected


def test_deep_nesting_keeps_its_text(plain):
    assert "bottom" in plain("> " * 40 + "bottom", width=30)


def test_unclosed_cells_do_not_inherit_the_header_style(coloured):
    assert coloured("<table><tr><th>a<tr><td>b</table>") == "\x1b[1ma\x1b[0m\nb"


def test_block_of_an_unknown_kind_still_shows_its_text(plain, monkeypatch):
    monkeypatch.delattr(BlockRenderer, "_blockquote")
    monkeypatch.delattr(BlockRenderer, "_heading")
    monkeypatch.delattr(BlockRenderer, "_code_block")
    assert plain("> quote\n\n# A **title**\n\n    code") == "quote\n\nA title\n\ncode"
