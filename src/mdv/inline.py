"""Turn the text inside a block, with its emphasis, links and HTML tags, into styled text."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from urllib.parse import unquote

from markdown_it.common.normalize_url import validateLink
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

_TAG = re.compile(r"""<(?P<close>/?)(?P<name>[A-Za-z][\w:-]*)(?P<attrs>(?:"[^"]*"|'[^']*'|[^'"<>])*)>""")
_ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
_HIDDEN = re.compile(r"<!--.*?-->|<\?.*?\?>|<(script|style)\b.*?</\1\s*>", re.DOTALL | re.IGNORECASE)
_HAS_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")


@dataclass(frozen=True)
class Context:
    """What the text needs to know about where it will be shown."""

    base: Path
    """The folder that relative links start from."""
    links: bool
    """Whether the output can hold clickable links. If not, addresses are written out."""


def inline_text(nodes: Sequence[SyntaxTreeNode], context: Context, style: Style | None = None) -> Text:
    """Render inline nodes."""
    writer = _Writer(context)
    writer.nodes(nodes, style or Style())
    return writer.finish()


def html_text(source: str, context: Context) -> Text:
    """Render a block of HTML: its text, with the tags that have a terminal equivalent applied."""
    writer = _Writer(context)
    writer.html(_HIDDEN.sub("", source))
    return writer.finish()


@dataclass
class _OpenTag:
    name: str
    style: Style
    change: Callable[[str], str] | None = None
    href: str = ""
    start: int = 0


class _Writer:
    def __init__(self, context: Context) -> None:
        self._context = context
        self._text = Text()
        self._open: list[_OpenTag] = []

    def finish(self) -> Text:
        self._text.rstrip()
        return self._text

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
                start = len(self._text)
                self.nodes(node.children, style + self._link_style(href))
                self._write_address(href, start)
            case "image":
                self._image(node.content, str(node.attrs.get("src", "")), style)
            case "footnote_ref":
                self._add(f"[{node.meta['id'] + 1}]", style + NOTE)
            case "html_inline":
                self.html(node.content, style, collapse=False)
            case _:
                self._add(node.content, style)

    def _add(self, text: str, style: Style) -> None:
        for tag in self._open:
            style += tag.style
            text = tag.change(text) if tag.change else text
        self._text.append(text, style)

    def _link_style(self, href: str) -> Style:
        url = self._target(href) if self._context.links else None
        return LINK + Style(link=url) if url else LINK

    def _target(self, href: str) -> str | None:
        """The full address to open, or None if there is nothing outside this page to open."""
        href = clean(href).replace("\n", "").replace("\t", "").strip()
        if not href or href.startswith("#") or not validateLink(href):
            return None
        if href.startswith("//"):
            return f"https:{href}"
        if _HAS_SCHEME.match(href):
            return href
        path, _, fragment = href.partition("#")
        url = (self._context.base / unquote(path.partition("?")[0])).absolute().as_uri()
        return f"{url}#{fragment}" if fragment else url

    def _write_address(self, href: str, start: int) -> None:
        """Without clickable links, show where a link goes unless its text already says so."""
        shown = self._text.plain[start:]
        if self._context.links or not href or href.startswith("#") or href.split("://")[-1] in shown:
            return
        if href.removeprefix("mailto:") not in shown:
            self._text.append(f" ({href})", URL)

    def _image(self, alt: str, source: str, style: Style) -> None:
        start = len(self._text)
        self._add(f"[image: {alt or source.rpartition('/')[2] or 'untitled'}]", style + self._link_style(source))
        self._write_address(source, start)

    def html(self, source: str, style: Style | None = None, *, collapse: bool = True) -> None:
        """Write HTML: text as text, known tags as styles, and anything else exactly as it is."""
        style = style or Style()
        pos = 0
        for match in _TAG.finditer(_HIDDEN.sub("", source)):
            self._html_text(match.string[pos : match.start()], style, collapse)
            pos = match.end()
            if match["name"].lower() not in _KNOWN_TAGS:
                self._add(match[0], style)  # such as the <String> in Vec<String>
            elif match["close"]:
                self._close(match["name"].lower())
            else:
                self._start(match["name"].lower(), match["attrs"], style)
        self._html_text(_HIDDEN.sub("", source)[pos:], style, collapse)

    def _html_text(self, text: str, style: Style, collapse: bool) -> None:
        if collapse and not any(tag.name == "pre" for tag in self._open):
            text = re.sub(r"\s+", " ", text)
            if self._at_line_start():
                text = text.lstrip()
        self._add(unescape(text), style)

    def _at_line_start(self) -> bool:
        return not self._text or self._text.plain.endswith(("\n", " "))

    def _new_line(self) -> None:
        self._text.rstrip()
        if self._text:
            self._text.append("\n")

    def _start(self, name: str, raw_attributes: str, style: Style) -> None:
        attributes = {
            key.lower(): unescape(double or single or bare)
            for key, double, single, bare in _ATTRIBUTE.findall(raw_attributes)
        }
        if name == "br":
            self._text.append("\n")
        elif name == "img":
            self._image(attributes.get("alt", ""), attributes.get("src", ""), style)
        elif name == "hr":
            self._new_line()
            self._text.append("───\n", URL)
        else:
            if name in _LINE_TAGS:
                self._new_line()
                self._add(_LINE_TAGS[name], style)
            self._open.append(self._tag(name, attributes))

    def _tag(self, name: str, attributes: dict[str, str]) -> _OpenTag:
        if name == "a" and (href := attributes.get("href", "")):
            return _OpenTag(name, self._link_style(href), href=href, start=len(self._text))
        if name in _TAG_SCRIPTS:
            table, marker = _TAG_SCRIPTS[name]
            return _OpenTag(name, Style(), lambda text: maths.script(text, table, marker))
        return _OpenTag(name, _TAG_STYLES.get(name, Style()))

    def _close(self, name: str) -> None:
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index].name == name:
                tag = self._open.pop(index)
                self._write_address(tag.href, tag.start)
                break
        if name in _LINE_TAGS:
            self._new_line()
        elif name in {"td", "th"}:
            self._text.append("  ")
