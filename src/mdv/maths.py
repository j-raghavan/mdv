"""Show TeX maths as Unicode text.

Nothing is dropped silently: a command this module does not know stays as it was written,
and a formula it cannot follow comes back unchanged.
"""

import re
from functools import cache

from pylatexenc.latex2text import LatexNodes2Text, get_default_latex_context_db

SUPERSCRIPTS = dict(
    zip(
        "0123456789+-−=()abcdefghijklmnoprstuvwxyzABDEGHIJKLMNOPRTUVWβγδθφχ∘′",
        "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂᵝᵞᵟᶿᵠᵡ°′",
        strict=True,
    )
)
SUBSCRIPTS = dict(
    zip("0123456789+-−=()aehijklmnoprstuvxβγρφχ", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓᵦᵧᵨᵩᵪ", strict=True)
)

_TOKEN = re.compile(r"\\[A-Za-z]+\*?|\\.|\s+|.", re.DOTALL)
_SCRIPT_CHARS = "".join({*SUPERSCRIPTS.values(), *SUBSCRIPTS.values()})
# One number, or one symbol with its scripts: safe to divide by or take a root of without brackets.
_SINGLE = re.compile(rf"[\d.]+|\w[{re.escape(_SCRIPT_CHARS)}]*|[∞∂∇]")
_PRODUCT = re.compile(rf"[\w.{re.escape(_SCRIPT_CHARS)}]+")

_SPACES = {
    **dict.fromkeys(["\\,", "\\:", "\\;", "\\ ", "\\quad", "\\qquad", "~"], " "),
    **dict.fromkeys(["\\!", "\\left", "\\right", "\\middle", "\\displaystyle", "\\textstyle"], ""),
    **dict.fromkeys(["\\limits", "\\nolimits", "\\big", "\\Big", "\\bigg", "\\Bigg"], ""),
}
_ESCAPES = {"\\{": "{", "\\}": "}", "\\%": "%", "\\$": "$", "\\#": "#", "\\&": "&", "\\_": "_", "\\|": "‖"}
_PLAIN = {
    f"\\{name}"
    for name in "text textrm textbf textit mathrm mathbf mathit mathsf mathtt boldsymbol operatorname operatorname*".split()
}
_LETTERS = {"\\mathbb", "\\mathcal", "\\mathfrak", "\\mathscr"}
_FRACTIONS = {"\\frac", "\\dfrac", "\\tfrac", "\\cfrac"}
_ACCENTS = {
    "\\hat": "\u0302",
    "\\widehat": "\u0302",
    "\\tilde": "\u0303",
    "\\widetilde": "\u0303",
    "\\bar": "\u0304",
    "\\overline": "\u0305",
    "\\underline": "\u0332",
    "\\dot": "\u0307",
    "\\ddot": "\u0308",
    "\\vec": "\u20d7",
}
# Common names that the symbol table of pylatexenc lacks.
_NAMES = {"colon": ":", "iff": "⟺", "implies": "⟹", "Re": "ℜ", "Im": "ℑ", "mod": "mod", "bmod": "mod"}
_NAMES |= {name: name for name in "det gcd lcm deg dim ker hom arg Pr".split()}
_MATRICES = {"matrix": "[]", "pmatrix": "()", "bmatrix": "[]", "Bmatrix": "{}", "vmatrix": "||", "Vmatrix": "‖‖"}


def to_unicode(tex: str) -> str:
    """Return the formula as Unicode, or the source itself if it is not well formed."""
    try:
        return _Converter(tex).convert()
    except (_Malformed, RecursionError):
        return tex.strip()


def script(text: str, table: dict[str, str], marker: str) -> str:
    """Raise or lower text, or mark it with ^ or _ if Unicode lacks one of its characters."""
    if all(char in table for char in text):
        return "".join(table[char] for char in text)
    return f"{marker}{text}" if len(text) == 1 else f"{marker}({text})"


class _Malformed(Exception):
    """The formula has unbalanced braces or a missing argument."""


class _Converter:
    def __init__(self, tex: str) -> None:
        self._tokens = _TOKEN.findall(tex.strip())
        self._pos = 0

    def convert(self) -> str:
        text = self._sequence(until=None)
        lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n"))
        return "\n".join(line for line in lines if line)

    def _next(self) -> str:
        if self._pos == len(self._tokens):
            raise _Malformed
        self._pos += 1
        return self._tokens[self._pos - 1]

    def _peek(self) -> str | None:
        return self._tokens[self._pos] if self._pos < len(self._tokens) else None

    def _sequence(self, until: str | None) -> str:
        """Convert up to the closing token, or to the end when there is none."""
        parts = []
        while until is not None or self._peek() is not None:
            token = self._next()
            if token == until:
                break
            parts.append(self._convert(token))
        return "".join(parts)

    def _argument(self) -> str:
        token = self._next()
        while token.isspace():
            token = self._next()
        return self._convert(token)

    def _convert(self, token: str) -> str:
        if token == "{":
            return self._sequence(until="}")
        if token == "}" or token == "\\end":
            raise _Malformed
        if token == "^":
            return script(self._argument().strip(), SUPERSCRIPTS, "^")
        if token == "_":
            return script(self._argument().strip(), SUBSCRIPTS, "_")
        if token.isspace():
            return " "
        if token == "\\\\":
            return "\n"
        if token in _ESCAPES:
            return _ESCAPES[token]
        if token in _SPACES:
            return self._space(token)
        return self._command(token) if token.startswith("\\") else token

    def _space(self, token: str) -> str:
        if token in {"\\left", "\\right", "\\middle"} and self._peek() == ".":
            self._next()  # \left. is an invisible bracket
        return _SPACES[token]

    def _command(self, token: str) -> str:
        if token in _FRACTIONS:
            top, bottom = self._argument(), self._argument()
            return f"{_bracket(top, _PRODUCT)}/{_bracket(bottom, _SINGLE)}"
        if token == "\\sqrt":
            return self._root()
        if token == "\\binom":
            return f"C({self._argument()}, {self._argument()})"
        if token == "\\not":
            return self._argument() + "\u0338"
        if token == "\\begin":
            return self._environment()
        if token in _PLAIN:
            return self._argument()
        if token in _LETTERS:
            return _library(f"{token}{{{self._argument()}}}")
        if token in _ACCENTS:
            body = self._argument()
            return body + _ACCENTS[token] if len(body) == 1 else f"{token[1:]}({body})"
        return _symbol(token[1:]) or self._unknown(token)

    def _unknown(self, token: str) -> str:
        """Keep the command and its arguments as they were written."""
        while self._peek() == "{":
            token += f"{{{self._argument()}}}"
        return token

    def _root(self) -> str:
        degree = ""
        if self._peek() == "[":
            self._next()
            degree = script(self._sequence(until="]"), SUPERSCRIPTS, "^")
        return f"{degree}√{_bracket(self._argument(), _SINGLE)}"

    def _environment(self) -> str:
        name = self._argument()
        start = self._pos
        depth = 1
        while depth:
            depth += {"\\begin": 1, "\\end": -1}.get(self._next(), 0)
        body = _Converter("".join(self._tokens[start : self._pos - 1])).convert()
        self._argument()
        rows = [re.sub(r"\s*&\s*", " ", row).strip() for row in body.split("\n")]
        if name in _MATRICES:
            left, right = _MATRICES[name]
            return f"{left}{'; '.join(rows)}{right}"
        return "\n".join(f"{{ {row}" for row in rows) if name == "cases" else "\n".join(rows)


def _bracket(text: str, safe: re.Pattern[str]) -> str:
    return text if safe.fullmatch(text) else f"({text})"


@cache
def _library(tex: str) -> str:
    return LatexNodes2Text().latex_to_text(tex)


@cache
def _symbol(name: str) -> str:
    """Look up a command that stands for a fixed piece of text, such as alpha or sum. Empty if it is unknown."""
    if name in _NAMES:
        return _NAMES[name]
    spec = get_default_latex_context_db().get_macro_spec(name)
    text = spec.simplify_repl if spec else None
    return text.strip() if isinstance(text, str) and "%" not in text else ""
