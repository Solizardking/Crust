"""CV-17 syscall parity lane: sol_get_sysvar, sol_set_return_data, sol_get_return_data.

Provides an explicit, immutable per-runtime syscall registry adding 3 Agave 4.5.2 syscalls
(bringing CV-17 coverage from 20/44 to 23/44) without mutating research.cv16.syscalls.RUN
or frozen CV-16 receipts. Rules follow pinned Agave 4.5.2 (Apache-2.0); no code copied.

Also provides restore_compute_budget reconciling #1222 snapshot restore & trailing-byte
semantics into the canonical research.cv17.compute_budget.ComputeBudgetBank.
"""
from contextlib import contextmanager
from types import MappingProxyType

from crust_sdk.app import address, address_bytes
from research.cv14.m1.bank import Account, Config, Unsupported
from research.cv16 import invoke as _cv16_invoke, syscalls, sysvars
from research.cv16.bank import Bank as CV16Bank

MAX_RETURN_DATA = 1024
SYSVAR_OK, SYSVAR_OOB, SYSVAR_NOT_FOUND = 0, 1, 2
KNOWN_SYSVARS = frozenset(sysvars.SIZES)


def _sysvar_cost(length):
    return syscalls.BASE + max(length // syscalls.PER_UNIT, syscalls.MEMORY)


def sol_get_sysvar(m):
    """sol_get_sysvar(sysvar_id_addr, result_addr, offset, length) -> u64."""
    sysvar_id_addr, result_addr, offset, length = m.get(1), m.get(2), m.get(3), m.get(4)
    m.pay(_sysvar_cost(length))
    sysvar_id = address(m.read(sysvar_id_addr, 32))
    if length:
        m.place(result_addr, length, store=True)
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


CV17_EXTRA_SYSCALL_NAMES = (
    "sol_get_sysvar",
    "sol_set_return_data",
    "sol_get_return_data",
)

CV17_EXTRA_SYSCALLS = MappingProxyType({
    syscalls.identifier("sol_get_sysvar"): sol_get_sysvar,
    syscalls.identifier("sol_set_return_data"): sol_set_return_data,
    syscalls.identifier("sol_get_return_data"): sol_get_return_data,
})

# Explicit immutable CV-17 runtime syscall registry (20 CV-16 + 3 CV-17 = 23/44).
CV17_SYSCALL_REGISTRY = MappingProxyType({**syscalls.RUN, **CV17_EXTRA_SYSCALLS})


def cv17_syscall_registry():
    """Return the immutable CV-17 syscall registry without mutating cv16.syscalls.RUN."""
    return CV17_SYSCALL_REGISTRY


def register_syscalls():
    """Return the CV-17 parity syscall names (no longer mutates cv16.syscalls.RUN)."""
    return CV17_EXTRA_SYSCALL_NAMES


@contextmanager
def use_cv17_syscalls():
    """Temporarily bind the immutable CV-17 syscall registry for a single execution scope."""
    prev = syscalls.RUN
    syscalls.RUN = CV17_SYSCALL_REGISTRY
    try:
        yield CV17_SYSCALL_REGISTRY
    finally:
        syscalls.RUN = prev


class CV17ParityBank(CV16Bank):
    """CV-17 bank executing under the explicit immutable 23-syscall registry."""

    def one(self, work, ins, signers, writable, left, above=None):
        with use_cv17_syscalls():
            return super().one(work, ins, signers, writable, left, above)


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
