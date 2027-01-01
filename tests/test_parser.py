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
        ("$5 and $10", []),
        ("$x$", ["math_inline"]),
        ("a\x1b[31mb", []),
        ("A\n: b", ["dl", "dt", "dd"]),
    ],
)
def test_syntax_is_recognised(source, expected):
    assert kinds(source) == expected
