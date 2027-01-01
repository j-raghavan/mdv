from pathlib import Path

import pytest

from mdv.document import render


@pytest.fixture
def plain():
    """Render Markdown as plain text, without the final newline."""

    def run(source: str, width: int = 60) -> str:
        return render(source, width=width, base=Path("/docs")).removesuffix("\n")

    return run


@pytest.fixture
def coloured():
    """Render Markdown with the escape sequences a terminal gets."""

    def run(source: str, width: int = 60) -> str:
        return render(source, width=width, base=Path("/docs"), colour="standard").removesuffix("\n")

    return run
