"""Draw Mermaid diagrams with text characters."""

import termaid
from rich.style import Style
from rich.text import Text

_STYLES = {
    "node": Style(color="cyan"),
    "label": Style(bold=True),
    "bold_label": Style(bold=True),
    "italic_label": Style(italic=True),
    "edge": Style(dim=True),
    "arrow": Style(color="yellow"),
    "edge_label": Style(italic=True),
    "subgraph": Style(dim=True),
    "subgraph_label": Style(color="magenta"),
}
# For what belongs to a numbered series, such as the bars of a chart.
_SERIES = [Style(color=name) for name in ("blue", "green", "magenta", "yellow", "red", "cyan")]
# The normal layout, then a tighter one for diagrams that are too wide.
_LAYOUTS = ({}, {"gap": 2, "padding_x": 1, "max_label_width": 12})
# Drawing time grows much faster than the source. At these sizes it stays well under a second.
_MAX_LINES = 150
_MAX_CHARACTERS = 4000
# "a & b --> c & d" links every node on the left to every node on the right, so a short line can hold hundreds of links.
_MAX_AMPERSANDS = 10


def draw(source: str, width: int) -> Text | None:
    """Draw the diagram, or return None if it is not valid, not supported, too large or too wide."""
    if (
        source.count("\n") > _MAX_LINES
        or len(source) > _MAX_CHARACTERS
        or source.count("&") > _MAX_AMPERSANDS
    ):
        return None
    for layout in _LAYOUTS:
        try:
            document = termaid.render_styled(source.expandtabs(4), **layout)
        except Exception:  # whatever goes wrong in one drawing, the rest of the document must still be shown
            return None
        text = _text(document["lines"])
        if text and max(line.cell_len for line in text.split("\n")) <= width:
            return text
    return None


def _text(lines: list[list[dict[str, str]]]) -> Text:
    rows = [Text.assemble(*((chunk["text"], _style(chunk["style"])) for chunk in line)) for line in lines]
    while rows and not rows[0].plain.strip():
        rows.pop(0)
    return Text("\n", no_wrap=True, overflow="ignore").join(rows)


def _style(key: str) -> Style:
    """Map the role of a piece of the drawing to the terminal's own colours."""
    kind, _, detail = key.partition(":")
    if kind in {"section", "sectionfg"}:
        return _SERIES[int(detail.partition(":")[0]) % len(_SERIES)]
    if kind in {"class", "nodestyle", "subgraphstyle"}:
        # Colours set by the diagram itself assume a white page, so its parts look like all others.
        kind = "label" if detail.endswith(":text") else "node"
    return _STYLES.get("edge" if kind == "linkstyle" else kind, Style())
