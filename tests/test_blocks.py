from textwrap import dedent

import pytest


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
def test_headings_keep_every_letter_and_never_use_scaled_text(coloured, heading):
    output = coloured(f"### {heading}")
    assert heading in output
    assert "\x1b]66" not in output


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
    assert "\x1b[" in coloured("```python\ndef f(): pass\n```")


def test_long_code_line_wraps_without_losing_text(plain):
    assert plain("```\n" + "x" * 50 + "\n```", width=30).replace(" ", "").replace("\n", "") == "x" * 50


def test_mermaid_is_labelled(plain):
    assert plain("```mermaid\ngraph TD\n```") == "    mermaid diagram, shown as source\n    graph TD"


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
    ],
)
def test_html_blocks(plain, source, expected):
    assert plain(source) == expected


def test_deep_nesting_keeps_its_text(plain):
    assert "bottom" in plain("> " * 40 + "bottom", width=30)
