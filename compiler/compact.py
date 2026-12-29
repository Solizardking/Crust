"""Lossless over the Crust token stream; does not optimize execution."""
from functools import lru_cache

from .errors import CompileError
from .lexer import tokenize


def _signature(tokens):
    return [(t.kind, t.text, t.value) for t in tokens if t.kind != "EOF"]


@lru_cache(maxsize=4096)
def _needs_space(left, right):
    try:
        return _signature(tokenize(left[1] + right[1])) != [left, right]
    except CompileError:
        return True


def compact_source(source):
    """Preserve exact token spellings, including quoted Lean text."""
    original = _signature(tokenize(source))
    parts = []
    prev = None
    for token in original:
        if prev is not None and _needs_space(prev, token):
            parts.append(" ")
        parts.append(token[1])
        prev = token
    compacted = "".join(parts)
    if _signature(tokenize(compacted)) != original:
        raise CompileError("compaction refused: token stream changed")
    return compacted
