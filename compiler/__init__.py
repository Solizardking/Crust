"""Crust compiler: .crust source -> typed IR -> Python / IR-JSON.

Pipeline: lexer -> parser (AST) -> type checker -> IR lowering -> backend.
The policy-declaration grammar is exactly the P0 grammar in crust.py;
function declarations are the additive Crust core-language layer used
by the standard library. Semantics of policies are core.py's, unchanged.
"""
from .errors import CompileError

__all__ = ["CompileError"]
