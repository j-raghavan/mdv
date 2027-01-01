import pytest

from mdv.maths import to_unicode


@pytest.mark.parametrize(
    ("tex", "expected"),
    [
        ("x^2 + y_1", "x² + y₁"),
        ("x^{10}", "x¹⁰"),
        ("e^{i\\pi}", "e^(iπ)"),
        ("x^*", "x^*"),
        ("90^\\circ", "90°"),
        ("\\alpha \\le \\infty", "α ≤ ∞"),
        ("\\sum_{i=1}^n i", "∑ᵢ₌₁ⁿ i"),
        ("\\sin x", "sin x"),
        ("A \\iff \\det B", "A ⟺ det B"),
        ("\\frac{a}{b}", "a/b"),
        ("\\dfrac{a+b}{c}", "(a+b)/c"),
        ("\\frac{1}{2a}", "1/(2a)"),
        ("\\frac12", "1/2"),
        ("\\frac {a^2} {b_1}", "a²/b₁"),
        ("\\sqrt{2}", "√2"),
        ("\\sqrt{x+1}", "√(x+1)"),
        ("\\sqrt[3]{x}", "³√x"),
        ("\\binom{n}{k}", "C(n, k)"),
        ("x \\in \\mathbb{R}", "x ∈ ℝ"),
        ("\\text{if } x", "if x"),
        ("\\hat{x}", "x\u0302"),
        ("\\overline{AB}", "overline(AB)"),
        ("a \\not= b", "a =\u0338 b"),
        ("\\left( x \\right.", "( x"),
        ("\\{a, b\\}", "{a, b}"),
        ("a\\,b\\!c", "a bc"),
        ("\\begin{pmatrix}1 & 2\\\\3 & 4\\end{pmatrix}", "(1 2; 3 4)"),
        ("\\begin{aligned}a &= b\\\\c &= d\\end{aligned}", "a = b\nc = d"),
        ("\\begin{cases}1 & x\\\\2 & y\\end{cases}", "{ 1 x\n{ 2 y"),
        ("\\begin{bmatrix}\\begin{matrix}1\\end{matrix}\\end{bmatrix}", "[[1]]"),
    ],
)
def test_formula_becomes_unicode(tex, expected):
    assert to_unicode(tex) == expected


def test_unknown_command_is_kept():
    assert to_unicode("\\mystery{x} + 1") == "\\mystery{x} + 1"


@pytest.mark.parametrize("tex", ["\\frac{a}", "x}", "{x", "x^", "\\begin{matrix}1", "\\end{x}", "\\sqrt[3"])
def test_malformed_formula_comes_back_unchanged(tex):
    assert to_unicode(tex) == tex


def test_very_deep_formula_comes_back_unchanged():
    tex = "{" * 5000 + "x" + "}" * 5000
    assert to_unicode(tex) == tex
