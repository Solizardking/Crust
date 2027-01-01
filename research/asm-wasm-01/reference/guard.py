"""Checked u64 call boundary for the narrow reference comparison harness."""
from .typecheck import U64_MAX
from .interp import CrustTrap, call


def checked_call(module, name, *args):
    fn = next((x for x in module.items if getattr(x, "name", None) == name), None)
    if fn is None:
        raise KeyError(name)
    if len(args) != len(fn.params):
        raise CrustTrap("wrong arity")
    for value in args:
        if type(value) is not int or value < 0 or value > U64_MAX:
            raise CrustTrap("invalid u64 ABI value")
    return call(module, name, *args)
