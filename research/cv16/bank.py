"""Separate offline CV-16 ordinary program execution research bank.

The frozen CV-14/15 bank remains unchanged. This is not network ingress.
"""
from dataclasses import replace
import functools
import hashlib
import struct

from compiler.pda import find_program_address
from crust_sdk.app import SYSTEM_PROGRAM, address_bytes
from research.cv14.m1.bank import _RULE, ABSENT, PACKET, Account, Unsupported, _Failed
from research.cv14.m3.bank import Bank as FrozenBank
from research.cv16 import invoke, sbpf, sysvars as clocks


# Solana program-error ABI encodes Custom(0) separately from success (0).
CUSTOM_ZERO = 1 << 32
BUILTIN_UNITS, TRANSACTION_UNITS = 3_000, 1_400_000     # what a System instruction adds, and the most for a transaction
TOO_MUCH = "MaxAccountsDataAllocationsExceeded"
NATIVE, INCINERATOR = "NativeLoader1111111111111111111111111111111", "1nc1nerator11111111111111111111111111111111"


class Bank(FrozenBank):
    schema = "crust/local-bank/cv16-preview"

    def __init__(self, accounts, config, programs, sysvars=None):
        """``sysvars`` maps the addresses of Clock and Rent to what these accounts hold. Whoever runs the bank sets them for each block."""
        super().__init__(accounts, config, {})
        self.sysvars = clocks.checked(sysvars or {}, config.rent_per_byte)
        self.files = dict(programs)             # the frozen bank refuses files with read-only data
        for key, elf in self.files.items():
            address_bytes(key)
            sbpf.load(elf)
            if key == SYSTEM_PROGRAM or key in self.accounts:
                raise ValueError(f"{key} is already in use")
        self.programs = frozenset({SYSTEM_PROGRAM, *self.files})

    def digest(self):
        """The same as before for a bank without sysvars."""
        out = hashlib.sha256(bytes.fromhex(super().digest()))
        for key, data in self.sysvars.items():
            out.update(address_bytes(key) + data)
        return out.hexdigest() if self.sysvars else super().digest()

    def snapshot(self):
        return {**super().snapshot(), **({"sysvars": {k: v.hex() for k, v in self.sysvars.items()}} if self.sysvars else {})}

    @classmethod
    def restore(cls, saved):
        programs, sysvars = ({k: bytes.fromhex(v) for k, v in saved.get(what, {}).items()} for what in ("programs", "sysvars"))
        make = type("Restored", (cls,), {"__init__": lambda self, accounts, config: Bank.__init__(self, accounts, config, programs, sysvars)})
        return super(FrozenBank, make).restore(saved)

    # -- programs as accounts

    def held(self, work, key):
        """An account as programs see it. A program is an account too: it can be read, but not changed."""
        return self.shown[key] if key in self.programs else work.get(key, ABSENT)

    def get(self, key):
        return self.held(self.accounts, key)

    @functools.cached_property
    def shown(self):
        """What the accounts of the programs hold. Each is deployed with the upgradeable loader and has the least lamports for its rent."""
        rows = {SYSTEM_PROGRAM: Account(1, b"solana_system_program", NATIVE, True)}
        for key in self.files:
            place, _ = find_program_address([address_bytes(key)], address_bytes(invoke.UPGRADEABLE))
            rows[key] = Account(_RULE["exempt_minimum"](36, self.config.rent_per_byte), struct.pack("<I", 2) + place, invoke.UPGRADEABLE, True)
        return rows

    def _roles(self, tx):
        """Also takes programs as read-only accounts, which a program needs for a call."""
        named = {a.address for i in tx.instructions for a in i.accounts if a.address in self.programs}
        if any(a.address in named and (a.signer or a.writable) for i in tx.instructions for a in i.accounts):
            raise Unsupported("a program as a signer or a writable account")
        signers, writable, keys = super()._roles(replace(tx, instructions=tuple(
            replace(i, accounts=tuple(a for a in i.accounts if a.address not in named)) for i in tx.instructions)))
        called = {i.program_id for i in tx.instructions}
        size = 1 + 64 * len(signers) + 3 + 1 + 32 * (len(keys) + len(called | named)) + 32 + 1 + sum(3 + len(i.accounts) + len(i.data) for i in tx.instructions)
        if size > PACKET:
            raise Unsupported(f"a transaction of more than {PACKET} bytes")
        return signers, writable, [*keys, *sorted(named - called, key=address_bytes)]

    # -- one transaction

    def execute(self, tx):
        metas = [a.address for i in tx.instructions for a in i.accounts]
        if INCINERATOR in metas:
            raise Unsupported("the incinerator")            # no rent rule, and its lamports are burned with each block
        if any(key.endswith("1" * 16) and key != SYSTEM_PROGRAM for key in metas):
            raise Unsupported("an account of the runtime")  # a sysvar or a built-in program, which this bank does not have
        self.named = {tx.payer, *metas, *(i.program_id for i in tx.instructions)}
        self.begin(sum(BUILTIN_UNITS if i.program_id == SYSTEM_PROGRAM else sbpf.MAX_UNITS for i in tx.instructions), len(tx.instructions))
        return super().execute(tx)

    def begin(self, units, count):
        self.left = min(TRANSACTION_UNITS, units)
        self.grown = 0              # bytes that all accounts together are longer than before the transaction
        self.count = count          # instructions, also those that programs call

    def _create(self, work, target, space, owner, signers):
        super()._create(work, target, space, owner, signers)
        self.grown += space
        if self.grown > sbpf.GROWTH:
            raise _Failed(TOO_MUCH)

    def _run(self, work, ins, signers, writable):
        """One instruction. All instructions share the units of the transaction, and most faults take what is left of them."""
        try:
            units, error = self.one(work, ins, signers, writable, self.left)
        except sbpf.Fault as fault:
            units, error = self.left if fault.units is None else fault.units, fault.error
        self.left -= units
        return units, error

    def one(self, work, ins, signers, writable, left, above=None):
        """One instruction of the transaction, or one that the program in the frame ``above`` calls. Its units and its error."""
        if ins.program_id not in self.files:
            units, error = super()._run(work, ins, signers, writable)
            if units > left:                # a program stops at the limit by itself
                raise sbpf.Fault("ComputationalBudgetExceeded", "no units for a System instruction")
            return units, error
        regions = sbpf.program_input([(a.address, self.held(work, a.address), a.address in signers, a.address in writable)
                                      for a in ins.accounts], ins.data, ins.program_id)
        frame = invoke.Frame(self, work, ins, signers, writable, regions, above)
        result, units = sbpf.run(self.files[ins.program_id], regions, left, self, frame)
        if result == CUSTOM_ZERO:
            return units, "Custom(0)"
        if result >> 32:
            raise Unsupported("unsupported research return value")
        if result:
            return units, f"Custom({result})"
        return units, self._keep(frame)

    def _keep(self, frame):
        """What the program changed in its accounts, one after the other. Returns the first error, in the order of Agave."""
        total = 0
        for key in frame.accounts:
            before, (owner, lamports, length) = self.held(frame.work, key).lamports, frame.fields(key)
            error = self.change(frame, key, owner, lamports, length)
            if error:
                return error
            total += lamports - before
        return "UnbalancedInstruction" if total else None

    def refusal(self, frame, key):
        """The error if this program changes the data of this account now, or nothing if it can."""
        if key not in frame.writable:
            return "ReadonlyDataModified"
        return "" if self.held(frame.work, key).owner == frame.program else "ExternalAccountDataModified"

    def change(self, frame, key, owner, lamports, length):
        """Gives an account what a program made of it: at its end, or before it calls another one. Returns the first error."""
        old, (_, (_, data, _), first) = self.held(frame.work, key), frame.accounts[key]
        mine, can_write = old.owner == frame.program, key in frame.writable
        if lamports < old.lamports and not mine:
            return "ExternalAccountLamportSpend"
        if lamports != old.lamports and not can_write:
            return "ReadonlyLamportChange"
        if length > min(first + sbpf.SPARE, sbpf.LONGEST):
            return "InvalidRealloc"
        if length != len(data):
            if self.grown + length - len(data) > sbpf.GROWTH:
                return TOO_MUCH
            if self.refusal(frame, key):
                return self.refusal(frame, key)
            self.grown += length - len(data)
        kept = bytes(data[:length]).ljust(length, b"\0")
        if owner != old.owner and (not mine or not can_write or any(kept)):
            return "ModifiedProgramId"
        new = replace(old, lamports=lamports, data=kept, owner=owner)
        if new != old:
            frame.work[key] = new
        return None
