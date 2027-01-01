"""Keep a document from sending its own commands to the terminal."""

import re

# C0 controls except tab and newline, then DEL and the C1 controls.
_CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def clean(text: str) -> str:
    """Drop control characters, so text can never form an escape sequence."""
    return _CONTROLS.sub("", text)
