"""Turn the text inside a block, with its emphasis, links and HTML tags, into styled text."""

import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from urllib.parse import unquote

from markdown_it.tree import SyntaxTreeNode
from rich.emoji import Emoji
from rich.style import Style
from rich.text import Text

from mdv import maths
from mdv.safety import clean

CODE = Style(color="red")
LINK = Style(color="blue", underline=True)
MARK = Style(color="black", bgcolor="yellow")
MATHS = Style(color="cyan", italic=True)
NOTE = Style(color="cyan")
URL = Style(dim=True)

_STYLES = {
    "em": Style(italic=True),
    "strong": Style(bold=True),
    "s": Style(strike=True),
    "mark": MARK,
}
_TAG_STYLES = {
    **dict.fromkeys(["b", "strong", "h1", "h2", "h3", "h4", "h5", "h6", "th", "dt", "summary"], Style(bold=True)),
    **dict.fromkeys(["i", "em", "cite", "var", "dfn"], Style(italic=True)),
    **dict.fromkeys(["u", "ins"], Style(underline=True)),
    **dict.fromkeys(["s", "strike", "del"], Style(strike=True)),
    **dict.fromkeys(["code", "kbd", "samp", "tt"], CODE),
    "mark": MARK,
}
_TAG_SCRIPTS = {"sup": (maths.SUPERSCRIPTS, "^"), "sub": (maths.SUBSCRIPTS, "_")}
# Tags that start a line of their own, with what goes at the front of it.
_LINE_TAGS = {
    **dict.fromkeys("p div section article header footer center blockquote pre table tr ul ol dl dt dd".split(), ""),
    **dict.fromkeys("h1 h2 h3 h4 h5 h6 details figure figcaption hr".split(), ""),
    "li": "• ",
    "summary": "▾ ",
}
_OTHER_TAGS = set("a abbr bdo br col colgroup font img nobr picture q ruby rt rp small source span".split())
_OTHER_TAGS |= set("tbody td tfoot thead time video wbr".split())
_KNOWN_TAGS = {*_TAG_STYLES, *_TAG_SCRIPTS, *_LINE_TAGS, *_OTHER_TAGS}
_LONE_TAGS = {"br", "wbr", "hr"}
_LONE_TAGS_WITH_ATTRIBUTES = {"img", "source", "col"}
# HTML lets these be left unclosed. Each one ends when a tag listed after it starts.
_ENDED_BY = {"th": {"th", "td", "tr"}, "dt": {"dt", "dd"}}

_TAG = re.compile(r"""<(?P<close>/?)(?P<name>[A-Za-z][\w:-]*)(?P<attrs>(?:"[^"]*"|'[^']*'|[^'"<>])*)>""")
_ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
_HIDDEN = re.compile(r"<(!--|\?|script\b|style\b)", re.IGNORECASE)
_HIDDEN_ENDS = {"!--": "-->", "?": "?>", "script": "</script>", "style": "</style>"}
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
_CLICKABLE_SCHEMES = {"http", "https", "mailto"}


@dataclass(frozen=True)
class Context:
    """What the text needs to know about where it will be shown."""

    base: Path
    """The folder that relative links start from."""
    styled: bool
    """Whether the output can hold styles and clickable links. If not, text has to say what they would."""


def inline_text(nodes: Sequence[SyntaxTreeNode], context: Context, style: Style | None = None) -> Text:
    """Render inline nodes."""
    writer = _Writer(context, markup=_markup(nodes))
    writer.nodes(nodes, style or Style())
    return writer.finish()


def html_text(source: str, context: Context) -> Text:
    """Render a block of HTML: its text, with the tags that have a terminal equivalent applied."""
    writer = _Writer(context)
    writer.html(source)
    return writer.finish()


def _markup(nodes: Sequence[SyntaxTreeNode]) -> set[int]:
    """Find the tags that really are HTML, by id. The rest is text, such as Vec<String> or cp <source> <target>."""
    markup: set[int] = set()
    unclosed: dict[str, list[int]] = {}
    for node in (inner for outer in nodes for inner in outer.walk() if inner.type == "html_inline"):
        match = _TAG.fullmatch(node.content)
        if not match or not _is_html_name(match["name"]):
            continue
        name = match["name"].lower()
        if name in _LONE_TAGS or (name in _LONE_TAGS_WITH_ATTRIBUTES and "=" in match["attrs"]):
            markup.add(id(node))
        elif not match["close"]:
            unclosed.setdefault(name, []).append(id(node))
        elif unclosed.get(name):
            markup |= {unclosed[name].pop(), id(node)}
        # A link is worth keeping even if its author forgot to close it.
        if name == "a" and "href" in match["attrs"]:
            markup.add(id(node))
    return markup


def _is_html_name(name: str) -> bool:
    """Accept <b> and <BR>, but not the <T> or <Time> of a generic type."""
    return name.lower() in _KNOWN_TAGS and (name.islower() or (name.isupper() and len(name) > 1))


def _without_hidden(source: str) -> str:
    """Remove comments, scripts and style sheets. One that never ends is kept, as text."""
    lowered = source.lower()
    parts = []
    pos = 0
    endless = set()  # remembered, so that many unclosed openers do not each search to the end
    while match := _HIDDEN.search(source, pos):
        kind = match[1].lower()
        end = -1 if kind in endless else lowered.find(_HIDDEN_ENDS[kind], match.end())
        if end == -1:
            endless.add(kind)
            parts.append(source[pos : match.end()])
            pos = match.end()
        else:
            parts.append(source[pos : match.start()])
            pos = end + len(_HIDDEN_ENDS[kind])
    return "".join(parts) + source[pos:]


@dataclass
class _OpenTag:
    """A tag that changes the text inside it. Style and change include those of the tags around it."""

    name: str
    style: Style
    change: Callable[[str], str] | None
    href: str
    start: int


class _Writer:
    def __init__(self, context: Context, markup: set[int] | None = None) -> None:
        self._context = context
        self._markup = markup or set()
        self._pieces: list[tuple[str, Style]] = []
        self._open: list[_OpenTag] = []
        self._open_names: Counter[str] = Counter()  # saves searching through every open tag for each piece of text

    def finish(self) -> Text:
        self._close_down_to(0)
        self._trim()
        return Text.assemble(*self._pieces)

    def nodes(self, nodes: Sequence[SyntaxTreeNode], style: Style) -> None:
        for node in nodes:
            self._node(node, style)

    def _node(self, node: SyntaxTreeNode, style: Style) -> None:
        match node.type:
            case "text":
                self._add(Emoji.replace(node.content), style)
            case "softbreak":
                self._add(" ", style)
            case "hardbreak":
                self._add("\n", style)
            case "em" | "strong" | "s" | "mark":
                self.nodes(node.children, style + _STYLES[node.type])
            case "code_inline":
                self._add(node.content, style + CODE)
            case "math_inline" | "math_inline_double":
                # GitHub also accepts $`...`$, so that Markdown leaves the formula alone.
                formula = maths.to_unicode(node.content.strip().strip("`"))
                self._add(formula.replace("\n", "; "), style + MATHS)
            case "link":
                href = str(node.attrs.get("href", ""))
                start = len(self._pieces)
                self.nodes(node.children, style + self._link_style(href))
                self._write_address(href, start)
            case "image":
                self._image(node.content, str(node.attrs.get("src", "")), style)
            case "footnote_ref":
                self._add(f"[{node.meta['id'] + 1}]", style + NOTE)
            case "html_inline":
                self._html_inline(node, style)
            case _:  # nothing enabled today gets here, but text from a new kind of node must not go missing
                self._add(node.content, style)

    def _add(self, text: str, style: Style) -> None:
        if self._open:
            tag = self._open[-1]
            style += tag.style
            text = tag.change(text) if tag.change else text
        if text:
            self._pieces.append((text, style))

    def _trim(self) -> None:
        """Remove the spaces and line breaks at the end."""
        while self._pieces:
            text, style = self._pieces.pop()
            if text := text.rstrip():
                self._pieces.append((text, style))
                break

    def _link_style(self, href: str) -> Style:
        url = self._target(href)
        return LINK + Style(link=url) if url else LINK

    def _target(self, href: str) -> str | None:
        """The full address to open on a click, or None if it cannot or should not be opened that way."""
        href = clean(href).replace("\n", "").replace("\t", "").strip()
        if not self._context.styled or not href or href.startswith("#"):
            return None
        if href.startswith("//"):
            return f"https:{href}"
        if scheme := _SCHEME.match(href):
            return href if scheme[1].lower() in _CLICKABLE_SCHEMES else None
        path, _, fragment = href.partition("#")
        url = (self._context.base / unquote(path.partition("?")[0])).absolute().as_uri()
        return f"{url}#{fragment}" if fragment else url

    def _write_address(self, href: str, start: int) -> None:
        """Show where a link goes, unless it can be clicked or its text is the address."""
        if not href or href.startswith("#") or self._target(href):
            return
        shown = "".join(text for text, _ in self._pieces[start:])
        if _bare_address(shown) != _bare_address(href):
            self._pieces.append((f" ({href})", URL))

    def _image(self, alt: str, source: str, style: Style) -> None:
        start = len(self._pieces)
        self._add(f"[image: {alt or source.rpartition('/')[2] or 'untitled'}]", style + self._link_style(source))
        self._write_address(source, start)

    def _html_inline(self, node: SyntaxTreeNode, style: Style) -> None:
        if id(node) in self._markup:
            self._tag(_TAG.fullmatch(node.content), style)
        else:
            self._add(_without_hidden(node.content), style)

    def html(self, source: str) -> None:
        """Write a block of HTML."""
        source = _without_hidden(source)
        pos = 0
        for match in _TAG.finditer(source):
            self._html_text(source[pos : match.start()])
            pos = match.end()
            if _is_html_name(match["name"]):
                self._tag(match, Style())
            else:
                self._add(match[0], Style())
        self._html_text(source[pos:])

    def _html_text(self, text: str) -> None:
        if not self._open_names["pre"]:
            text = re.sub(r"\s+", " ", text)
            if self._at_line_start() or self._pieces[-1][0].endswith(" "):
                text = text.lstrip()
        self._add(unescape(text), Style())

    def _at_line_start(self) -> bool:
        return not self._pieces or self._pieces[-1][0].endswith("\n")

    def _new_line(self) -> None:
        self._trim()
        if self._pieces:
            self._pieces.append(("\n", Style()))

    def _tag(self, match: re.Match[str], style: Style) -> None:
        name = match["name"].lower()
        if match["close"]:
            self._end(name)
            return
        attributes = {
            key.lower(): unescape(double or single or bare)
            for key, double, single, bare in _ATTRIBUTE.findall(match["attrs"])
        }
        if name == "br":
            self._pieces.append(("\n", Style()))
        elif name == "img":
            self._image(attributes.get("alt", ""), attributes.get("src", ""), style)
        else:
            self._start(name, attributes, style)

    def _start(self, name: str, attributes: dict[str, str], style: Style) -> None:
        if self._open and name in _ENDED_BY.get(self._open[-1].name, ()):
            self._close_down_to(len(self._open) - 1)
        if name in _LINE_TAGS:
            self._new_line()
            self._add(_LINE_TAGS[name], style)
        elif name in {"td", "th"} and not self._at_line_start():
            self._pieces.append(("  ", Style()))
        if name == "hr":
            self._pieces.append(("───\n", URL))
        href = attributes.get("href", "") if name == "a" else ""
        # Tags without an effect are not remembered, or a long table with unclosed cells would pile them up.
        if href or name == "pre" or name in _TAG_STYLES or name in _TAG_SCRIPTS:
            self._open_tag(name, href)

    def _open_tag(self, name: str, href: str) -> None:
        style = self._link_style(href) if href else _TAG_STYLES.get(name, Style())
        change = None
        if self._open:
            style, change = self._open[-1].style + style, self._open[-1].change
        if name in _TAG_SCRIPTS:
            table, marker = _TAG_SCRIPTS[name]

            def change(text: str) -> str:
                return maths.script(text, table, marker)

        self._open.append(_OpenTag(name, style, change, href, len(self._pieces)))
        self._open_names[name] += 1

    def _end(self, name: str) -> None:
        if self._open_names[name]:
            while self._open[-1].name != name:
                self._close_down_to(len(self._open) - 1)
            self._close_down_to(len(self._open) - 1)
        if name in _LINE_TAGS:
            self._new_line()

    def _close_down_to(self, depth: int) -> None:
        while len(self._open) > depth:
            tag = self._open.pop()
            self._open_names[tag.name] -= 1
            self._write_address(tag.href, tag.start)


def _bare_address(text: str) -> str:
    """An address without the parts people leave out when they write one."""
    return unquote(re.sub(r"^(https?://|mailto:)", "", text.strip())).rstrip("/")
