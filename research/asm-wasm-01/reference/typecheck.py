"""Narrow type gate for the checked-debit AST adapter, not Crust's type checker."""
U64_MAX = (1 << 64) - 1


def check_module(module):
    from . import ast_nodes as A
    if not isinstance(module, A.Module) or len(module.items) != 1:
        raise ValueError("only one function declaration is supported")
    fn = module.items[0]
    if not isinstance(fn, A.FnDecl) or fn.name != "checked_debit":
        raise ValueError("unsupported declaration")
    if fn.ret_type != "bool" or len(fn.params) != 3:
        raise ValueError("expected three u64 parameters and bool return")
    if [typ for _, typ in fn.params] != ["u64"] * 3:
        raise ValueError("all parameters must be u64")
    if {name for name, _ in fn.params} != {"balance", "amount", "expected"}:
        raise ValueError("unexpected parameter names")
    return module
