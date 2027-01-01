import time
from textwrap import dedent, indent

import pytest

from mdv import diagrams

FLOW = "graph TD\n  A[Start] --> B[End]"
WIDE = "graph LR\n  A[First step] --> B[Second step] --> C[Third step]"


def fence(source):
    return f"```mermaid\n{source}\n```"


def as_source(source):
    return indent(f"mermaid diagram, shown as source\n{source}", "    ")


def test_flowchart_is_drawn(plain):
    drawing = """\
        ┌─────────┐
        │  Start  │
        └────┬────┘
             │
             │
             ▼
         ┌───────┐
         │  End  │
         └───────┘"""
    assert plain(f"before\n\n{fence(FLOW)}\n\nafter") == f"before\n\n{dedent(drawing)}\n\nafter"


@pytest.mark.parametrize(
    ("source", "words"),
    [
        ("sequenceDiagram\n  Alice->>Bob: Hello", ["Alice", "Bob", "Hello", "►"]),
        ('pie title Pets\n  "Dogs" : 3\n  "Cats" : 1', ["Pets", "Dogs", "75", "█"]),
        ("stateDiagram-v2\n  Idle --> Busy", ["Idle", "Busy"]),
        ("classDiagram\n  Animal <|-- Dog", ["Animal", "Dog"]),
        ("graph TD\n\tA[漢字] --> B", ["漢字"]),
    ],
)
def test_other_kinds_are_drawn(plain, source, words):
    output = plain(fence(source), width=80)
    assert "shown as source" not in output
    assert all(word in output for word in words)


def test_blank_lines_above_a_drawing_are_dropped():
    assert diagrams.draw("gitGraph\n  commit\n  branch x\n  commit", 80).plain.split("\n")[0].strip()


def test_tab_in_a_label_does_not_break_its_box():
    top, label, *_ = diagrams.draw("graph TD\n  A[x\ty]", 80).plain.split("\n")
    assert "\t" not in label and len(top) == len(label)


def test_gantt_chart_fits_a_terminal_of_80_columns(plain):
    source = "gantt\n  section Build\n  Walls :a1, 2026-01-01, 30d"
    assert "Walls" in plain(fence(source), width=80) and "shown as source" not in plain(fence(source), width=80)


def test_diagram_that_is_too_wide_is_tightened_then_shown_as_source(plain):
    normal, tight = plain(fence(WIDE), width=80), plain(fence(WIDE), width=50)
    assert "│  First step  ├" in normal and "│First step ├" in tight
    assert max(map(len, tight.split("\n"))) <= 50
    assert plain(fence(WIDE), width=40).startswith(as_source("graph LR"))


def test_drawing_may_fill_the_width_exactly():
    drawing = diagrams.draw(FLOW, 80)
    needed = max(map(len, drawing.plain.split("\n")))
    assert diagrams.draw(FLOW, needed) == drawing
    assert diagrams.draw(FLOW, needed - 1) != drawing


@pytest.mark.parametrize("source", ["not a diagram", "C4Context\n  title x"])
def test_unsupported_diagram_is_shown_as_source(plain, source):
    assert plain(fence(source)) == as_source(source)


def test_empty_diagram(plain):
    assert plain("```mermaid\n```") == "    mermaid diagram, shown as source"


def test_failure_while_drawing_shows_the_source(plain, monkeypatch):
    def fail(*_arguments, **_options):
        raise IndexError

    monkeypatch.setattr(diagrams.termaid, "render_styled", fail)
    assert plain(f"{fence(FLOW)}\n\nafter") == f"{as_source(FLOW)}\n\nafter"


@pytest.mark.parametrize(
    "source",
    [
        "graph TD\n" + "A --> B\n" * 151,
        "graph TD\n  A[" + "x" * 4000 + "]",
        "graph TD\n  " + " & ".join("abcdefg") + " --> " + " & ".join("hijklmn"),
    ],
)
def test_diagram_that_would_take_too_long_is_not_attempted(monkeypatch, source):
    monkeypatch.setattr(diagrams.termaid, "render_styled", lambda *_, **__: pytest.fail("tried to draw it"))
    assert diagrams.draw(source, 10_000) is None


@pytest.mark.parametrize(
    "source",
    [
        "graph TD\n" + "\n".join(f"A{i * 3 % 149} --> A{i * 7 % 149}" for i in range(149)),
        "graph TD\n  " + " & ".join("abcdef") + " --> " + " & ".join("hijklm"),
    ],
)
def test_largest_diagrams_are_quick(source):
    start = time.process_time()
    diagrams.draw(source, 10)  # too narrow, so both layouts are tried
    assert time.process_time() - start < 10  # about half a second on a laptop, without coverage


def test_diagram_cannot_send_escape_sequences(coloured):
    assert "\x1b]0" not in coloured(fence('graph TD\n  A["\x1b]0;x\x07 &#157;"] --> B'))


@pytest.mark.parametrize(
    ("source", "sequence"),
    [
        (FLOW, "\x1b[36m┌"),
        (FLOW, "\x1b[1mStart"),
        (FLOW, "\x1b[33m▼"),
        ("graph TD\n  A-->|yes|B", "\x1b[3myes"),
        ("graph TD\n  A --> B\n  style A fill:#fff,color:#000", "\x1b[1mA"),
        ("graph TD\n  A --> B\n  style A fill:#fff,color:#000", "\x1b[36m┌"),
        ("graph TD\n  A --> B\n  linkStyle 0 stroke:#f00", "\x1b[2m│"),
        ("xychart-beta\n  x-axis [a, b]\n  bar [1, 2]", "\x1b[32m█"),
    ],
)
def test_drawing_uses_the_colours_of_the_terminal(coloured, source, sequence):
    assert sequence in coloured(fence(source))
