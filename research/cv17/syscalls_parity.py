"""CV-17 syscall parity lane: sol_get_sysvar, sol_set_return_data, sol_get_return_data.

Adds 3 Agave 4.5.2 syscalls (bringing CV-16/17 coverage from 20/44 to 23/44) without
modifying frozen CV-16/17 receipts or mutating research.cv16.syscalls.RUN at import time.
Rules follow pinned Agave 4.5.2 (Apache-2.0); no code copied.

Also provides restore_compute_budget reconciling #1222 snapshot restore & trailing-byte
semantics into the canonical research.cv17.compute_budget.ComputeBudgetBank.
"""
from contextlib import contextmanager
import importlib.util
import threading
from types import FunctionType, MappingProxyType, SimpleNamespace

from crust_sdk.app import address, address_bytes
from research.cv14.m1.bank import Account, Config, Unsupported
from research.cv16 import bank as cv16_bank, instructions, sbpf, syscalls, sysvars
from research.cv16.bank import Bank

MAX_RETURN_DATA = 1024
SYSVAR_OK, SYSVAR_OOB, SYSVAR_NOT_FOUND = 0, 1, 2
KNOWN_SYSVARS = frozenset(sysvars.SIZES)
#: Agave gives a program these too. This bank does not hold them, so it refuses a program that asks, and never says "not found".
OTHER_SYSVARS = frozenset({
    "SysvarEpochSchedu1e111111111111111111111111", "SysvarEpochRewards1111111111111111111111111", "SysvarS1otHashes111111111111111111111111111",
    "SysvarStakeHistory1111111111111111111111111", "SysvarLastRestartS1ot1111111111111111111111"})


def _sysvar_cost(length):
    return syscalls.BASE + max(length // syscalls.PER_UNIT, syscalls.MEMORY)


def sol_get_sysvar(m):
    """sol_get_sysvar(sysvar_id_addr, result_addr, offset, length) -> u64."""
    sysvar_id_addr, result_addr, offset, length = m.get(1), m.get(2), m.get(3), m.get(4)
    m.pay(_sysvar_cost(length))
    if result_addr >= sysvars.INPUT:
        raise syscalls.Fault(syscalls.FAILED, "a sysvar into the input")
    if length:
        m.place(result_addr, length, store=True)
    sysvar_id = address(m.read(sysvar_id_addr, 32))
    if offset + length >= 1 << 64:
        raise syscalls.Fault("ArithmeticOverflow", "a part of a sysvar past the end of all numbers")
    if sysvar_id in OTHER_SYSVARS:
        raise Unsupported(f"a program that asks for a sysvar that this bank does not have: {sysvar_id}")
    if sysvar_id not in KNOWN_SYSVARS:
        return SYSVAR_NOT_FOUND
    held = m.frame.bank.sysvars if m.frame else {}
    if sysvar_id not in held:
        raise Unsupported(f"a program that asks for a sysvar that this bank does not have: {sysvar_id}")
    data = held[sysvar_id]
    if offset + length > len(data):
        return SYSVAR_OOB
    if length:
        m.write(result_addr, data[offset : offset + length])
    return SYSVAR_OK


def sol_set_return_data(m):
    """sol_set_return_data(addr, length) -> u64."""
    addr, length = m.get(1), m.get(2)
    m.pay(syscalls.BASE + length // syscalls.PER_UNIT)
    if length > MAX_RETURN_DATA:
        raise m.failed("return data exceeds 1024 bytes")
    data = m.read(addr, length) if length else b""
    if m.frame is not None:
        m.frame.bank.return_data = (m.frame.program, data)
    return 0


def sol_get_return_data(m):
    """sol_get_return_data(addr, length, program_id_addr) -> u64."""
    addr, length, prog_addr = m.get(1), m.get(2), m.get(3)
    m.pay(syscalls.BASE)
    ret = getattr(m.frame.bank, "return_data", None) if m.frame else None
    if not ret:
        return 0
    prog_id, data = ret
    actual = len(data)
    if actual == 0:
        return 0
    copy_len = min(length, actual)
    if copy_len > 0:
        m.pay((copy_len + 32) // syscalls.PER_UNIT)
        m.write(addr, data[:copy_len])
        m.write(prog_addr, address_bytes(prog_id))
    return actual


CV17_EXTRA_SYSCALLS = {
    "sol_get_sysvar": sol_get_sysvar,
    "sol_set_return_data": sol_set_return_data,
    "sol_get_return_data": sol_get_return_data,
}

_CV17_EXTRA_BY_ID = {syscalls.identifier(name): fn for name, fn in CV17_EXTRA_SYSCALLS.items()}
_PROFILE_LOCK = threading.RLock()


def cv17_syscall_table():
    """Return a fresh 23-syscall profile mapping without mutating cv16.syscalls.RUN."""
    table = dict(syscalls.RUN)
    table.update(_CV17_EXTRA_BY_ID)
    return table


@contextmanager
def cv17_syscall_profile():
    """Temporarily expose the 3 CV-17 syscalls to CV-16's frozen v3 interpreter, restoring exact prior state on exit.

    This changes the table of the whole process: a CV-16 bank in another thread sees it too. So no bank uses it. It is for
    looking at one program in one thread. Banks use ``v3_interpreter``.
    """
    with _PROFILE_LOCK:
        saved = {k: syscalls.RUN.get(k) for k in _CV17_EXTRA_BY_ID}
        missing = [k for k in _CV17_EXTRA_BY_ID if k not in syscalls.RUN]
        syscalls.RUN.update(_CV17_EXTRA_BY_ID)
        try:
            yield tuple(CV17_EXTRA_SYSCALLS)
        finally:
            for k in missing:
                syscalls.RUN.pop(k, None)
            for k, v in saved.items():
                if v is not None:
                    syscalls.RUN[k] = v


def v3_interpreter(table):
    """CV-16's frozen v3 interpreter as a private copy that finds its syscalls in ``table`` and nowhere else.

    The files of CV-16 are read again and not changed. Both copies share the classes of the first one, because the bank and
    ``invoke`` compare them. Nothing that a CV-16 bank uses is touched, so both can run at the same time.
    """
    def copy(module, **names):
        spec = importlib.util.spec_from_file_location(f"research.cv17.private_{module.__name__.rpartition('.')[2]}", module.__file__)
        private = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(private)
        vars(private).update({name: value for name, value in vars(module).items() if isinstance(value, type)}, **names)
        return private
    known = SimpleNamespace(**{**vars(syscalls), "RUN": MappingProxyType(dict(table))})
    return copy(sbpf, isa=copy(instructions, known=known), syscalls=known)


def one_with(interpreter):
    """CV-16's own ``Bank.one``, which finds ``interpreter`` where it looks for ``sbpf``."""
    one = Bank.one
    return FunctionType(one.__code__, {**vars(cv16_bank), "sbpf": interpreter}, one.__name__, one.__defaults__, one.__closure__)


class CV17SyscallBank(Bank):
    """A CV-17 bank with 23 syscalls. The table of CV-16 stays as it is, also while this bank runs.

    Another CV-17 bank can name this one as its last parent. Then everything that it adds to ``one`` still comes first.
    """
    _v3_one = staticmethod(one_with(v3_interpreter(cv17_syscall_table())))

    def one(self, work, ins, signers, writable, left, above=None):
        return self._v3_one(self, work, ins, signers, writable, left, above)


def register_syscalls():
    """Return the three CV-17 syscall names without mutating cv16.syscalls.RUN.

    Use cv17_syscall_table(), v3_interpreter(), or CV17SyscallBank to run
    under the 23-syscall CV-17 profile without affecting CV-16 runtime isolation.
    """
    return tuple(CV17_EXTRA_SYSCALLS)


def restore_compute_budget(cls, saved):
    """Reconciled snapshot restore for ComputeBudgetBank (preserves #1222 schema check + #1253 sysvars)."""
    if saved.get("schema") != cls.schema:
        raise ValueError(f"wrong snapshot schema: expected {cls.schema}, got {saved.get('schema')}")
    accounts = {k: Account(int(a["lamports"]), bytes.fromhex(a["data"]), a["owner"], a["executable"])
                for k, a in saved["accounts"].items()}
    programs = {k: bytes.fromhex(v) for k, v in saved.get("programs", {}).items()}
    sv = {k: bytes.fromhex(v) for k, v in saved.get("sysvars", {}).items()}
    bank = cls(accounts, Config(**saved["config"]), programs, sv)
    if bank.digest() != saved["state_sha256"]:
        raise ValueError("the snapshot does not match its digest")
    return bank
