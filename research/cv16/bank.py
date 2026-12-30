"""Separate offline CV-16 ordinary program execution research bank.

The frozen CV-14/15 bank remains unchanged. This is not network ingress.
"""
from dataclasses import replace
from crust_sdk.app import SYSTEM_PROGRAM, address_bytes
from research.cv14.m1.bank import ABSENT, Unsupported
from research.cv14.m3.bank import Bank as FrozenBank
from research.cv16 import sbpf


# Solana program-error ABI encodes Custom(0) separately from success (0).
CUSTOM_ZERO = 1 << 32
BUILTIN_UNITS, TRANSACTION_UNITS = 3_000, 1_400_000     # what a System instruction adds, and the most for a transaction


class Bank(FrozenBank):
    schema = "crust/local-bank/cv16-preview"

    def __init__(self, accounts, config, programs):
        super().__init__(accounts, config, {})
        self.files = dict(programs)             # the frozen bank refuses files with read-only data
        for key, elf in self.files.items():
            address_bytes(key)
            sbpf.load(elf)
            if key == SYSTEM_PROGRAM or key in self.accounts:
                raise ValueError(f"{key} is already in use")
        self.programs = frozenset({SYSTEM_PROGRAM, *self.files})

    @classmethod
    def restore(cls, saved):
        programs = {k: bytes.fromhex(elf) for k, elf in saved.get("programs", {}).items()}
        make = type("Restored", (cls,), {"__init__": lambda self, accounts, config: Bank.__init__(self, accounts, config, programs)})
        return super(FrozenBank, make).restore(saved)

    def execute(self, tx):
        self.left = min(TRANSACTION_UNITS, sum(BUILTIN_UNITS if i.program_id == SYSTEM_PROGRAM else sbpf.MAX_UNITS for i in tx.instructions))
        return super().execute(tx)

    def _run(self, work, ins, signers, writable):
        """One instruction. All instructions share the units of the transaction, and most faults take what is left of them."""
        try:
            units, error = self._one(work, ins, signers, writable)
            if units > self.left:           # only a System instruction: a program stops at the limit by itself
                raise sbpf.Fault("ComputationalBudgetExceeded", "no units for a System instruction")
        except sbpf.Fault as fault:
            units, error = self.left if fault.units is None else fault.units, fault.error
        self.left -= units
        return units, error

    def _one(self, work, ins, signers, writable):
        if ins.program_id not in self.files:
            return super()._run(work, ins, signers, writable)
        regions = sbpf.program_input([(a.address, work.get(a.address, ABSENT),
                                       a.address in signers, a.address in writable)
                                      for a in ins.accounts], ins.data, ins.program_id)
        result, units = sbpf.run(self.files[ins.program_id], regions, self.left)
        if result == CUSTOM_ZERO:
            return units, "Custom(0)"
        if result >> 32:
            raise Unsupported("unsupported research return value")
        if result:
            return units, f"Custom({result})"
        for _, data, key in regions:
            if key is not None:
                work[key] = replace(work[key], data=bytes(data))
        return units, None
