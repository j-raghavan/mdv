"""The examples in the README show what mdv prints today."""

import re
from pathlib import Path

import pytest

README = Path(__file__).parents[1] / "README.md"
# A Markdown example, then one or more blocks with its output.
_EXAMPLE = re.compile(r"^(`{3,})markdown\n(.*?)^\1\n((?:\n```text\n.*?^```\n)+)", re.DOTALL | re.MULTILINE)
_OUTPUT = re.compile(r"```text\n(.*?)\n```", re.DOTALL)
WIDTHS = [72, 36]  # the first output of an example, then the narrow one if it has a second

EXAMPLES = [
    (source, output, width)
    for _, source, outputs in _EXAMPLE.findall(README.read_text())
    for output, width in zip(_OUTPUT.findall(outputs), WIDTHS)
]


def test_examples_are_found():
    assert len(EXAMPLES) == 6


@pytest.mark.parametrize(("source", "output", "width"), EXAMPLES)
def test_example_is_what_mdv_prints(plain, source, output, width):
    assert plain(source, width=width) == output


def test_demo_is_drawn_in_full(plain):
    output = plain((README.parent / "docs" / "demo.md").read_text(), width=90)
    assert "Push tag" in output and "shown as source" not in output
