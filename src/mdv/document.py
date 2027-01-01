"""Render a whole document to a string."""

from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Literal

from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.segment import Segment
from rich.text import Text

from mdv.blocks import BlockRenderer
from mdv.inline import Context
from mdv.parser import parse
from mdv.safety import clean

ColourSystem = Literal["auto", "standard", "256", "truecolor"]


@dataclass
class _Safe:
    """The last stop before the terminal: entities such as &#157; can bring back what the parser removed."""

    content: RenderableType

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        for segment in console.render(self.content, options):
            yield Segment(clean(segment.text), segment.style)


def render(source: str, *, width: int, base: Path, colour: ColourSystem | None = None) -> str:
    """Render Markdown at the given width. Without a colour system the result is plain text."""
    console = Console(
        file=StringIO(),
        width=width,
        force_terminal=colour is not None,
        color_system=colour,
        no_color=None if colour == "auto" else False,  # asking for colours by name outranks NO_COLOR
        legacy_windows=False,
        highlight=False,
        markup=False,
        emoji=False,
    )
    # Not every terminal that asks for colour gets it: TERM=dumb has neither colours nor links.
    context = Context(base=base, styled=console.color_system is not None)
    try:
        console.print(_Safe(BlockRenderer(context).render(parse(source).children)))
    except RecursionError:  # hundreds of nested marks: better to show the source than nothing
        console.file = StringIO()
        console.print(_Safe(Text(source)))
    return "".join(f"{line.rstrip()}\n" for line in console.file.getvalue().rstrip().split("\n"))
