import pytest

from mdv.parser import parse


def kinds(source):
    return [node.type for node in parse(source).walk() if node.type not in {"root", "paragraph", "inline", "text"}]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("==a==", ["mark"]),
        ("==a **b** c==", ["mark", "strong"]),
        ("**==a==**", ["strong", "mark"]),
        ("== a == b ===c=== d==", []),
        ("a==b or b==c", []),
        ("a==b c== d", []),
        ("==a b==c d", []),
        ("(==a==)", ["mark"]),
        ("$5 and $10, or $5/$6", []),
        ("PATH=$HOME/bin:$PATH and $A_$B", []),
        ("$a$b", []),
        ("$ a$ and $a $", []),
        ("($x$), $\\$5$", ["math_inline", "math_inline"]),
        ("a $$x$$", ["math_inline_double"]),
        ("**$x$**", ["strong", "math_inline"]),
        ("$x$", ["math_inline"]),
        ("A\n: b", ["dl", "dt", "dd"]),
    ],
)
def test_syntax_is_recognised(source, expected):
    assert kinds(source) == expected


def test_control_characters_are_removed():
    assert parse("a\x1b\x1fb").children[0].children[0].content == "ab"
