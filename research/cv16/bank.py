"""Separate offline CV-16 ordinary program execution research bank.

The frozen CV-14/15 bank remains unchanged. This is not network ingress.
"""
from dataclasses import replace
from crust_sdk.app import SYSTEM_PROGRAM, address_bytes
from research.cv14.m1.bank import ABSENT, Unsupported, _Failed
from research.cv14.m3.bank import Bank as FrozenBank
from research.cv16 import sbpf


# Solana program-error ABI encodes Custom(0) separately from success (0).
CUSTOM_ZERO = 1 << 32
BUILTIN_UNITS, TRANSACTION_UNITS = 3_000, 1_400_000     # what a System instruction adds, and the most for a transaction
TOO_MUCH = "MaxAccountsDataAllocationsExceeded"
INCINERATOR = "1nc1nerator11111111111111111111111111111111"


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
        if any(a.address == INCINERATOR for i in tx.instructions for a in i.accounts):
            raise Unsupported("the incinerator")            # no rent rule, and its lamports are burned with each block
        self.left = min(TRANSACTION_UNITS, sum(BUILTIN_UNITS if i.program_id == SYSTEM_PROGRAM else sbpf.MAX_UNITS for i in tx.instructions))
        self.grown = 0              # bytes that all accounts together are longer than before the transaction
        return super().execute(tx)

    def _create(self, work, target, space, owner, signers):
        super()._create(work, target, space, owner, signers)
        self.grown += space
        if self.grown > sbpf.GROWTH:
            raise _Failed(TOO_MUCH)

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
        result, units = sbpf.run(self.files[ins.program_id], regions, self.left, sbpf.GROWTH - self.grown)
        if result == CUSTOM_ZERO:
            return units, "Custom(0)"
        if result >> 32:
            raise Unsupported("unsupported research return value")
        if result:
            return units, f"Custom({result})"
        return units, self._keep(work, ins, regions, writable)

    def _keep(self, work, ins, regions, writable):
        """What the program changed in its accounts, one after the other. Returns the first error, in the order of Agave."""
        total = 0
        found = list(sbpf.changes(regions))
        lengths = {key: len(work.get(key, ABSENT).data) for key in dict.fromkeys(a.address for a in ins.accounts)}
        self.grown += sum(len(data) - size for size, (*_, data) in zip(lengths.values(), found, strict=True))    # by writing past the end
        for key, (owner, lamports, length, data) in zip(lengths, found):
            old = work.get(key, ABSENT)
            mine, can_write = old.owner == ins.program_id, key in writable
            if lamports < old.lamports and not mine:
                return "ExternalAccountLamportSpend"
            if lamports != old.lamports and not can_write:
                return "ReadonlyLamportChange"
            if length > min(len(old.data) + sbpf.SPARE, sbpf.LONGEST):
                return "InvalidRealloc"
            if self.grown + length - len(data) > sbpf.GROWTH and length != len(data):
                return TOO_MUCH
            self.grown += length - len(data)
            if length != len(old.data) and data.error:
                return data.error
            kept = bytes(data[:length]).ljust(length, b"\0")
            if owner != old.owner and (not mine or not can_write or any(kept)):
                return "ModifiedProgramId"
            total += lamports - old.lamports
            work[key] = replace(old, lamports=lamports, data=kept, owner=owner)
        return "UnbalancedInstruction" if total else None
