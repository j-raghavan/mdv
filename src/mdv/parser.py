"""Turn Markdown source into a syntax tree."""

import re

from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock
from markdown_it.rules_inline import StateInline
from markdown_it.rules_inline.state_inline import Delimiter
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote.index import footnote_def
from mdit_py_plugins.gfm import gfm_plugin

from mdv.safety import clean

_EQUALS = ord("=")
# The parser drops whatever is nested deeper than its limit. Python's recursion limit has to come first: that raises an
# error, and the document is then shown as source.
_NO_LIMIT = 1_000_000
# A dollar next to a space, a letter or a digit does not delimit maths: think of $5 and $10, or $HOME/bin:$PATH.
_MATHS = re.compile(
    r"(?<![\w$])(?:\$\$(?P<display>(?:\\.|[^\\$])+)\$\$|\$(?!\s)(?P<text>(?:\\.|[^\\$])+)(?<!\s)\$(?![\w$]))", re.DOTALL
)


def parse(source: str) -> SyntaxTreeNode:
    """Parse GitHub's Markdown plus highlights, maths and definition lists."""
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    return SyntaxTreeNode(_markdown().parse(clean(source)))


def _markdown() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"maxNesting": _NO_LIMIT})
    md.use(gfm_plugin, front_matter=True)
    md.use(dollarmath_plugin, allow_labels=False)
    md.inline.ruler.at("math_inline", _scan_maths)  # the plugin's own rule takes shell variables for maths
    md.use(deflist_plugin)
    md.block.ruler.at("footnote_def", _define_footnote, {"alt": ["paragraph", "reference"]})
    md.inline.ruler.before("emphasis", "mark", _scan_mark)
    md.inline.ruler2.before("emphasis", "mark", _pair_marks)
    md.inline.add_terminator_char("=")
    return md


def _define_footnote(state: StateBlock, start_line: int, end_line: int, silent: bool) -> bool:
    """Read a footnote. One inside another stays text, as the plugin would mix up where each of them ends."""
    if silent or not state.env.get("in_footnote"):
        outer = state.env.get("in_footnote", False)
        state.env["in_footnote"] = True
        try:
            return footnote_def(state, start_line, end_line, silent)
        finally:
            state.env["in_footnote"] = outer
    if not footnote_def(state, start_line, end_line, True):
        return False
    state.push("paragraph_open", "p", 1).map = [start_line, start_line + 1]
    text = state.push("inline", "", 0)
    text.content = state.getLines(start_line, start_line + 1, state.blkIndent, False).strip()
    text.children = []
    state.push("paragraph_close", "p", -1)
    state.line = start_line + 1
    return True


def _scan_maths(state: StateInline, silent: bool) -> bool:
    """Read $...$ or $$...$$."""
    match = _MATHS.match(state.src, state.pos, state.posMax)
    if not match:
        return False
    if not silent:
        kind = "math_inline_double" if match["display"] else "math_inline"
        state.push(kind, "math", 0).content = match["display"] or match["text"]
    state.pos = match.end()
    return True


def _scan_mark(state: StateInline, silent: bool) -> bool:
    """Record a == as a possible start or end of a highlight."""
    if silent or state.src[state.pos] != "=":
        return False
    start = state.pos
    run = state.scanDelims(start, True)
    state.push("text", "", 0).content = "=" * run.length
    state.pos += run.length
    before, after = state.src[start - 1 : start], state.src[state.pos : state.pos + 1]
    if run.length == 2:
        # Only at the edge of a word, or "a==b or b==c" would become a highlight.
        state.delimiters.append(
            Delimiter(
                marker=_EQUALS,
                length=0,
                token=len(state.tokens) - 1,
                end=-1,
                open=run.can_open and not before.isalnum(),
                close=run.can_close and not after.isalnum(),
            )
        )
    return True


def _pair_marks(state: StateInline) -> None:
    """Turn each matched pair of == into an opening and a closing token."""
    nested = [meta["delimiters"] for meta in state.tokens_meta if meta and "delimiters" in meta]
    for delimiters in [state.delimiters, *nested]:
        for start in delimiters:
            if start.marker == _EQUALS and start.end != -1:
                _retag(state, start.token, "mark_open", 1)
                _retag(state, delimiters[start.end].token, "mark_close", -1)


def _retag(state: StateInline, index: int, kind: str, nesting: int) -> None:
    token = state.tokens[index]
    token.type, token.tag, token.nesting, token.content = kind, "mark", nesting, ""
