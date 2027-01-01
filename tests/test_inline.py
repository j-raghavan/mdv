import pytest


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("**a** *b* ~~c~~ ~d~ ==e== `f`", "a b c d e f"),
        ("a == b === c ==d", "a == b === c ==d"),
        ("[==k==](#here)", "k"),
        ("==a *b* c==", "a b c"),
        ("one\ntwo  \nthree", "one two\nthree"),
        (":rocket: 10:30:45 :nope:", "🚀 10:30:45 :nope:"),
        ("$5 and $10", "$5 and $10"),
        ("$x^2$ and $`y^2`$ and $$z$$", "x² and y² and z"),
        ("$\\begin{aligned}a\\\\b\\end{aligned}$", "a; b"),
        ("Vec<String> and </Foo>", "Vec<String> and </Foo>"),
        ("H<sub>2</sub>O x<sup>2</sup> y<sup>Q!</sup>", "H₂O x² y^(Q!)"),
        ("a<br>b", "a\nb"),
        ("a <!-- secret --> b", "a  b"),
        ("&copy; &lt;b&gt; \\*", "© <b> *"),
        ("stray </b> and <kbd> tags", "stray </b> and <kbd> tags"),
        ("cp <source> <target> <img> <A>", "cp <source> <target> <img> <A>"),
        ("Vec<Time>, Map<A, B>, List<Span></Span>", "Vec<Time>, Map<A, B>, List<Span></Span>"),
        ("<EM>x</EM><BR>y", "x\ny"),
        ("*<sub>2</sub>* <b>*x*</b>", "₂ x"),
        ("a==b or b==c", "a==b or b==c"),
        ("PATH=$HOME/bin:$PATH", "PATH=$HOME/bin:$PATH"),
    ],
)
def test_plain_text(plain, source, expected):
    assert plain(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("[site](https://e.org)", "site (https://e.org)"),
        ("[e.org](https://e.org)", "e.org"),
        ("https://e.org", "https://e.org"),
        ("www.e.org", "www.e.org"),
        ("me@e.org", "me@e.org"),
        ("[up](#top)", "up"),
        ("[Change log](log)", "Change log (log)"),
        ("[https://evil.com.bank.org](https://evil.com)", "https://evil.com.bank.org (https://evil.com)"),
        ('see <a href="https://u.co/p">unclosed', "see unclosed (https://u.co/p)"),
        ("[none]()", "none"),
        ("![logo](a.png)", "[image: logo] (a.png)"),
        ("![](dir/a.png)", "[image: a.png] (dir/a.png)"),
        ("![]()", "[image: untitled]"),
        ('<a href="https://e.org">site</a>', "site (https://e.org)"),
        ("<a name=x>anchor</a>", "anchor"),
        ("<img src=a.png alt='pic'>", "[image: pic] (a.png)"),
    ],
)
def test_plain_text_writes_addresses_out(plain, source, expected):
    assert plain(source) == expected


@pytest.mark.parametrize(
    ("source", "address"),
    [
        ("[a](https://e.org/x?y#z)", "https://e.org/x?y#z"),
        ("[a](//e.org)", "https://e.org"),
        ("[a](other.md)", "file:///docs/other.md"),
        ("[a](<my file.md#part>)", "file:///docs/my%20file.md#part"),
        ("[a](../up.md?raw=1)", "file:///docs/../up.md"),
        ("me@e.org", "mailto:me@e.org"),
        ('<a href="https://e.org">a</a>', "https://e.org"),
        ("![a](i.png)", "file:///docs/i.png"),
    ],
)
def test_terminal_links_are_clickable(coloured, source, address):
    assert f";{address}\x1b\\" in coloured(source)


@pytest.mark.parametrize(
    "source", ["[a](#top)", '<a href="javascript:alert(1)">a</a>', '<a href="file:///etc/passwd">a</a>']
)
def test_unsafe_and_internal_links_are_not_clickable(coloured, source):
    assert "\x1b]8" not in coloured(source)


def test_address_that_cannot_be_clicked_is_written_out(coloured):
    assert "ssh://-oProxyCommand=x" in coloured("[a](ssh://-oProxyCommand=x)")


def test_link_target_cannot_hold_control_characters(coloured):
    assert ";https://e.org/0;x\x1b\\" in coloured("<a href='https://e.org/&#157;0;x'>a</a>")


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("**a**", "1"),
        ("*a*", "3"),
        ("~~a~~", "9"),
        ("==a==", "30;43"),
        ("`a`", "31"),
        ("***a***", "1;3"),
        ("<b>a</b>", "1"),
        ("<kbd>a</kbd>", "31"),
        ("<u>a</u>", "4"),
        ("$a$", "3;36"),
        ("<b>x<i>a</i></b>", "1;3"),
    ],
)
def test_terminal_styles(coloured, source, code):
    assert f"\x1b[{code}ma\x1b[0m" in coloured(source)


def test_style_ends_where_its_tag_does(coloured):
    assert coloured("<b>a</b> c").endswith("\x1b[0m c")
