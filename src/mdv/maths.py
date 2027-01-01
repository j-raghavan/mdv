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
SUBSCRIPTS = dict(zip("0123456789+-−=()aehijklmnoprstuvxβγρφχ", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓᵦᵧᵨᵩᵪ", strict=True))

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
_MATRICES = {
    "matrix": "[]",
    "smallmatrix": "[]",
    "pmatrix": "()",
    "bmatrix": "[]",
    "Bmatrix": "{}",
    "vmatrix": "||",
    "Vmatrix": "‖‖",
}
_LINES = {"equation", "align", "aligned", "alignat", "alignedat", "gather", "gathered", "split", "cases", "array"}
_WITH_ARGUMENT = {"array", "alignat", "alignedat"}
# Separators inside an environment. The parser removes control characters, so a formula cannot contain them.
_CELL, _ROW = "\x1f", "\x1e"
# What multiplies a fraction or root when it stands right before or after it.
_OPERAND_BEFORE = re.compile(rf"[\w)\]{re.escape(_SCRIPT_CHARS)}]$")
_OPERAND_AFTER = re.compile(rf"[\w(\[√^_{re.escape(_SCRIPT_CHARS)}]")


def to_unicode(tex: str) -> str:
    """Return the formula as Unicode, or the source itself if it is not well formed."""
    try:
        return _Converter(tex).convert() or tex.strip()
    except (_Malformed, RecursionError):
        return tex.strip()


def script(text: str, table: dict[str, str], marker: str) -> str:
    """Raise or lower text, or mark it with ^ or _ if Unicode lacks one of its characters."""
    if all(char in table for char in text):
        return "".join(table[char] for char in text)
    return f"{marker}{text}" if len(text) == 1 else f"{marker}({text})"


class _Malformed(Exception):
    """The formula has unbalanced braces or a missing argument."""


class _Compound(str):
    """A fraction or root, which needs brackets when something stands directly next to it."""


class _Converter:
    def __init__(self, tex: str) -> None:
        self._tokens = _TOKEN.findall(tex.strip())
        self._pos = 0

    def convert(self) -> str:
        text = self._sequence(until=None).replace(_ROW, "\n").replace(_CELL, " ")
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
        return _join(parts)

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
            if self._peek() == "[":  # extra space below the row, as in \\\\[2pt]
                self._raw_group("[", "]")
            return _ROW
        if token == "&":
            return _CELL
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
            return _Compound(f"{_bracket(top, _PRODUCT)}/{_bracket(bottom, _SINGLE)}")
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
        while True:
            following = self._tokens[self._pos : self._pos + 2]
            if following[:1] == ["["]:
                token += self._raw_group("[", "]")
            elif following[:1] == ["{"]:
                token += self._raw_group("{", "}")
            elif len(following) == 2 and following[0].isspace() and following[1] == "{":
                token += self._next()
            else:
                return token

    def _raw_group(self, opening: str, closing: str) -> str:
        """Read a bracketed argument without converting it."""
        start = self._pos
        depth = 0
        while True:
            depth += {opening: 1, closing: -1}.get(self._next(), 0)
            if not depth:
                return "".join(self._tokens[start : self._pos])

    def _root(self) -> str:
        degree = ""
        if self._peek() == "[":
            self._next()
            degree = script(self._sequence(until="]"), SUPERSCRIPTS, "^")
        return _Compound(f"{degree}√{_bracket(self._argument(), _SINGLE)}")

    def _environment(self) -> str:
        name = self._argument()
        kind = name.removesuffix("*")
        if kind not in _MATRICES and kind not in _LINES:
            raise _Malformed
        if kind in _WITH_ARGUMENT:
            self._raw_group("{", "}")
        rows = [[cell.strip() for cell in row.split(_CELL)] for row in self._sequence(until="\\end").split(_ROW)]
        if self._argument() != name:
            raise _Malformed
        rows = [row for row in rows if any(row)]
        if kind in _MATRICES:
            left, right = _MATRICES[kind]
            return f"{left}{'; '.join(', '.join(cell or '·' for cell in row) for row in rows)}{right}"
        start = "{ " if kind == "cases" else ""
        return _ROW.join(start + " ".join(filter(None, row)) for row in rows)


def _join(parts: list[str]) -> str:
    """Put a formula together, with brackets where 2 next to 1/2 would otherwise read as 21/2."""
    solid = [index for index, part in enumerate(parts) if part.strip()]
    if len(solid) == 1:
        return parts[solid[0]]  # still a compound, for whatever this group stands next to
    for place, index in enumerate(solid):
        before = parts[solid[place - 1]] if place else ""
        after = parts[solid[place + 1]] if place + 1 < len(solid) else ""
        if isinstance(parts[index], _Compound) and (_OPERAND_BEFORE.search(before) or _OPERAND_AFTER.match(after)):
            parts[index] = f"({parts[index]})"
    return "".join(parts)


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
