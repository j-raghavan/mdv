"""Turn blocks, such as headings, lists and tables, into things Rich can lay out."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from markdown_it.tree import SyntaxTreeNode
from rich import box
from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.measure import Measurement
from rich.rule import Rule
from rich.segment import Segment
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from mdv import diagrams, maths
from mdv.inline import MATHS, NOTE, Context, html_text, inline_text

_DIM = Style(dim=True)
_BOLD = Style(bold=True)
_HEADINGS = {
    1: Style(color="magenta", bold=True),
    2: Style(color="cyan", bold=True),
    3: Style(color="blue", bold=True, underline=True),
    4: Style(color="green", bold=True),
    5: Style(color="yellow", bold=True),
    6: Style(bold=True, dim=True),
}
_ALERTS = {"NOTE": "blue", "TIP": "green", "IMPORTANT": "magenta", "WARNING": "yellow", "CAUTION": "red"}
_BULLETS = "•◦▪"
_INDENT = "    "
# Narrower than this, a list or quote gives up its indent rather than squeeze its text further.
_MIN_WIDTH = 10
# A table whose columns would need to go below this many characters, or below their longest word, becomes a list.
_MIN_COLUMN = 12


@dataclass
class _Prefixed:
    """Content with a marker before its first line and a prefix before the rest."""

    content: RenderableType
    first: str
    rest: str
    style: Style = _DIM

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        indent = Text(self.first).cell_len
        width = options.max_width - indent
        if width < _MIN_WIDTH:
            yield Text(self.first.strip(), self.style)
            yield self.content
            return
        prefix = self.first
        for line in console.render_lines(self.content, options.update(width=width), pad=False):
            yield Segment(prefix, self.style)
            yield from line
            yield Segment.line()
            prefix = self.rest


@dataclass
class _Table:
    """A table, or a list of its rows when the terminal is too narrow for the columns."""

    header: list[Text]
    rows: list[list[Text]]
    aligns: list[str]

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        columns = [
            [Measurement.get(console, options, cell) for cell in column] for column in zip(self.header, *self.rows)
        ]
        words = [max(cell.minimum for cell in column) for column in columns]
        narrowest = [min(word, _MIN_COLUMN) for word in words]
        widest = [max(cell.maximum for cell in column) for column in columns]
        room = options.max_width - 3 * len(columns) - 1  # what the borders and the padding leave
        yield self._as_table(_share(room, narrowest, words, widest)) if sum(narrowest) <= room else self._as_list()

    def _as_table(self, widths: list[int]) -> Table:
        table = Table(box=box.ROUNDED, border_style=_DIM, header_style=_BOLD)
        for title, align, width in zip(self.header, self.aligns, widths):
            table.add_column(title, justify=align, overflow="fold", width=width)
        for row in self.rows:
            table.add_row(*row)
        return table

    def _as_list(self) -> RenderableType:
        records = [
            Group(*(Text.assemble((title.plain, _BOLD), ": ", cell) for title, cell in zip(self.header, row)))
            for row in self.rows
        ]
        return Group(*_spaced(records or [Text(", ").join(self.header)]))


@dataclass
class _Diagram:
    """A Mermaid diagram, or its source when it cannot be drawn in the space there is."""

    source: str

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        drawing = diagrams.draw(self.source, options.max_width)
        if drawing:
            yield drawing
        else:
            yield Text(f"{_INDENT}mermaid diagram, shown as source", _DIM)
            yield _code(self.source, "")


class BlockRenderer:
    """Renders a tree of blocks. Every kind of node has a method named after it."""

    def __init__(self, context: Context) -> None:
        self._context = context
        self._list_depth = 0

    def render(self, nodes: Sequence[SyntaxTreeNode], *, tight: bool = False) -> Group:
        """Render blocks with a blank line between them, unless they belong to a tight list."""
        blocks = [block for node in nodes if (block := self._block(node)) is not None]
        return Group(*(blocks if tight else _spaced(blocks)))

    def _block(self, node: SyntaxTreeNode) -> RenderableType | None:
        return getattr(self, f"_{node.type}", self._unknown)(node)

    def _unknown(self, node: SyntaxTreeNode) -> RenderableType:
        """A kind of block that a newer parser may add: its text matters more than its looks."""
        if node.children and node.children[0].type == "inline":
            return self._inline(node)
        return self.render(node.children) if node.children else Text(node.content)

    def _inline(self, node: SyntaxTreeNode, style: Style | None = None) -> Text:
        """The text of a block that holds one inline node, such as a paragraph or a table cell."""
        children = node.children[0].children if node.children else []
        return inline_text(children, self._context, style)

    def _paragraph(self, node: SyntaxTreeNode) -> Text:
        return self._inline(node)

    def _heading(self, node: SyntaxTreeNode) -> RenderableType:
        level = int(node.tag[1])
        style = _HEADINGS[level]
        text = self._inline(node, style)
        if level > 2:
            # Without styles, a small heading would look like any other line.
            return text if self._context.styled else Text.assemble(f"{'#' * level} ", text)
        return Group(text, Rule(characters="━" if level == 1 else "─", style=style))

    def _hr(self, node: SyntaxTreeNode) -> Rule:
        return Rule(style=_DIM)

    def _bullet_list(self, node: SyntaxTreeNode) -> Group:
        bullet = _BULLETS[self._list_depth % len(_BULLETS)]
        return self._list(node, [f"{bullet} "] * len(node.children))

    def _ordered_list(self, node: SyntaxTreeNode) -> Group:
        start = int(node.attrs.get("start", 1))
        numbers = [f"{number}. " for number in range(start, start + len(node.children))]
        width = max(map(len, numbers))
        return self._list(node, [number.rjust(width) for number in numbers])

    def _list(self, node: SyntaxTreeNode, markers: list[str]) -> Group:
        tight = all(child.hidden for item in node.children for child in item.children if child.type == "paragraph")
        self._list_depth += 1
        items = [self._item(item, marker, tight) for item, marker in zip(node.children, markers)]
        self._list_depth -= 1
        return Group(*(items if tight else _spaced(items)))

    def _item(self, item: SyntaxTreeNode, marker: str, tight: bool) -> _Prefixed:
        if "checked" in item.meta:
            box_ = "☑ " if item.meta["checked"] else "☐ "
            marker = marker + box_ if marker.strip()[0].isdigit() else box_
        content = self.render(item.children, tight=tight) if item.children else Text()
        return _Prefixed(content, marker, " " * len(marker), NOTE)

    def _blockquote(self, node: SyntaxTreeNode) -> _Prefixed:
        return _Prefixed(self.render(node.children), "▌ ", "▌ ")

    def _alert(self, node: SyntaxTreeNode) -> _Prefixed:
        title, *body = node.children
        colour = Style(color=_ALERTS.get(node.meta["kind"].upper(), "blue"))
        heading = self._inline(title, colour + _BOLD)
        return _Prefixed(Group(heading, self.render(body)), "▌ ", "▌ ", colour)

    def _table(self, node: SyntaxTreeNode) -> _Table:
        rows = [row for section in node.children for row in section.children]
        header, *body = ([self._inline(cell) for cell in row.children] for row in rows)
        aligns = [str(cell.attrs.get("style", "")).removeprefix("text-align:") or "left" for cell in rows[0].children]
        return _Table(header, body, aligns)

    def _fence(self, node: SyntaxTreeNode) -> RenderableType:
        language = node.info.split()[0].lower() if node.info.strip() else ""
        if language == "math":
            return self._math_block(node)
        if language == "mermaid":
            return _Diagram(node.content)
        return _code(node.content, language)

    def _code_block(self, node: SyntaxTreeNode) -> RenderableType:
        return _code(node.content, "")

    def _front_matter(self, node: SyntaxTreeNode) -> RenderableType:
        return _code(node.content, "yaml")

    def _math_block(self, node: SyntaxTreeNode) -> RenderableType:
        return _Prefixed(Text(maths.to_unicode(node.content), MATHS), _INDENT, _INDENT)

    def _html_block(self, node: SyntaxTreeNode) -> Text | None:
        return html_text(node.content, self._context) or None

    def _dl(self, node: SyntaxTreeNode) -> Group:
        return Group(*(self._block(child) for child in node.children))

    def _dt(self, node: SyntaxTreeNode) -> Text:
        return self._inline(node, _BOLD)

    def _dd(self, node: SyntaxTreeNode) -> _Prefixed:
        return _Prefixed(self.render(node.children), _INDENT, _INDENT)

    def _footnote_block(self, node: SyntaxTreeNode) -> Group:
        return Group(Rule(style=_DIM), *(self._block(note) for note in node.children))

    def _footnote_anchor(self, node: SyntaxTreeNode) -> None:
        """The way back to the text. It is a block of its own when a note ends in, say, a list."""

    def _footnote(self, node: SyntaxTreeNode) -> _Prefixed:
        marker = f"[{node.meta['id'] + 1}] "
        return _Prefixed(self.render(node.children), marker, " " * len(marker), NOTE)


def _share(room: int, narrowest: list[int], words: list[int], widest: list[int]) -> list[int]:
    """Share the room between columns: first to keep words whole, then to avoid line breaks. Rich would split words."""
    widths = list(narrowest)
    for wanted in (words, widest):
        for _ in range(min(room, sum(wanted)) - sum(widths)):
            _, index = min((width, index) for index, width in enumerate(widths) if width < wanted[index])
            widths[index] += 1
    return widths


def _code(source: str, language: str) -> _Prefixed:
    # The ANSI theme uses the terminal's own palette, so code matches whatever theme is active.
    if "\u200d" in source:
        language = ""  # the highlighter splits joined emoji, and Rich then misjudges the width and cuts the line
    syntax = Syntax("", language or "text", theme="ansi_dark", background_color="default")
    text = syntax.highlight(source.rstrip("\n").expandtabs(4))
    text.rstrip()
    text.no_wrap, text.overflow = False, "fold"  # the highlighter would cut long lines off
    return _Prefixed(text, _INDENT, _INDENT)


def _spaced(blocks: Sequence[RenderableType]) -> Iterator[RenderableType]:
    for index, block in enumerate(blocks):
        if index:
            yield Text()
        yield block
