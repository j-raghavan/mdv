"""Turn Markdown source into a syntax tree."""

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline
from markdown_it.rules_inline.state_inline import Delimiter
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.gfm import gfm_plugin

from mdv.safety import clean

_EQUALS = ord("=")


def parse(source: str) -> SyntaxTreeNode:
    """Parse GitHub's Markdown plus highlights, maths and definition lists."""
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    return SyntaxTreeNode(_markdown().parse(clean(source)))


def _markdown() -> MarkdownIt:
    # The parser drops whatever is nested deeper than maxNesting, and its default of 20 is within reach.
    md = MarkdownIt("commonmark", {"maxNesting": 100})
    md.use(gfm_plugin, front_matter=True)
    # Strict about spaces and digits, so "$5 and $10" stays money.
    md.use(dollarmath_plugin, allow_space=False, allow_digits=False, allow_labels=False, double_inline=True)
    md.use(deflist_plugin)
    md.inline.ruler.before("emphasis", "mark", _scan_mark)
    md.inline.ruler2.before("emphasis", "mark", _pair_marks)
    md.inline.add_terminator_char("=")
    return md


def _scan_mark(state: StateInline, silent: bool) -> bool:
    """Record a == as a possible start or end of a highlight."""
    if silent or state.src[state.pos] != "=":
        return False
    run = state.scanDelims(state.pos, True)
    state.push("text", "", 0).content = "=" * run.length
    state.pos += run.length
    if run.length == 2:
        state.delimiters.append(
            Delimiter(
                marker=_EQUALS, length=0, token=len(state.tokens) - 1, end=-1, open=run.can_open, close=run.can_close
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
