from pathlib import Path

import pytest

from mdv.document import render


@pytest.fixture(autouse=True)
def no_update_check(monkeypatch, tmp_path):
    """Keep every test, and the programs it starts, off the network and out of the real cache."""
    monkeypatch.setenv("MDV_NO_UPDATE_CHECK", "1")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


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
