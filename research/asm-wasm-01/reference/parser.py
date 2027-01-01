"""Fail-closed parser adapter for the pinned checked_debit example only.

It accepts one function, exactly three u64 parameters named balance, amount,
and expected (in any parameter order), and the pinned if/else expression.
This is intentionally not a general-purpose Crust parser.
"""
import re
from . import ast_nodes as A


class UnsupportedSource(ValueError):
    pass


HEADER = re.compile(
    r"\A\s*(?://[^\n]*\n\s*)*fn\s+checked_debit\s*\(\s*"
    r"([A-Za-z_]\w*)\s*:\s*u64\s*,\s*"
    r"([A-Za-z_]\w*)\s*:\s*u64\s*,\s*"
    r"([A-Za-z_]\w*)\s*:\s*u64\s*\)\s*->\s*bool\s*\{(.*)\}\s*\Z",
    re.S,
)


def parse_source(source: str):
    if not isinstance(source, str):
        raise UnsupportedSource("source must be text")
    match = HEADER.fullmatch(source)
    if not match:
        raise UnsupportedSource("source is outside the pinned checked-debit grammar")
    names = match.group(1, 2, 3)
    if set(names) != {"balance", "amount", "expected"} or len(set(names)) != 3:
        raise UnsupportedSource("parameters must be balance, amount, expected")
    body = re.sub(r"//[^\n]*", "", match.group(4))
    body = re.sub(r"\s+", "", body)
    b, a, e = "balance", "amount", "expected"
    expected_body = f"if{b}<{a}{{false}}else{{{b}-{a}=={e}}}"
    if body != expected_body:
        raise UnsupportedSource("function body is not the pinned checked-debit expression")

    cond = A.Compare(first=A.Ident(name=b), ops=[("<", A.Ident(name=a))])
    then_block = A.Block(tail=A.BoolLit(value=False))
    else_block = A.Block(tail=A.Compare(
        first=A.BinOp(op="-", left=A.Ident(name=b), right=A.Ident(name=a)),
        ops=[("==", A.Ident(name=e))],
    ))
    fn = A.FnDecl(
        name="checked_debit",
        params=[(name, "u64") for name in names],
        ret_type="bool",
        body=A.Block(tail=A.If(cond=cond, then=then_block, otherwise=else_block)),
    )
    return A.Module(items=[fn])
