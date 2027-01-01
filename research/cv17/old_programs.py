"""The joined CV-17 bank for the programs that Devnet still runs in the old sBPF v0 format, and sol_get_last_restart_slot.

`block_replay.FullReplayBank` took v0 files only from the loader that Memo uses. Most v0 programs on Devnet, SPL Token among them, belong to the upgradeable
loader and carry another machine number in their header. Agave 4.5.2 takes both numbers (solana-sbpf 0.27.0, `EM_BPF` and `EM_SBPF`).
The rules come from Agave, and this file copies no code from it. Receipts and tables of the other banks stay as they are.
"""
from compiler.pda import find_program_address
from crust_sdk.app import address, address_bytes
from research.cv14.m1.bank import _RULE, Account, Unsupported
from research.cv16 import invoke, sbpf, syscalls
from research.cv16.sysvars import INPUT
from research.cv17.block_replay import FullReplayBank
from research.cv17 import sbpf_v0
from research.cv17.syscalls_parity import cv17_syscall_table, v3_interpreter

LAST_RESTART = "SysvarLastRestartS1ot1111111111111111111111"
#: What a program means with a number whose lower half is zero: the upper half counts these, from 1. Numbers are fixed in solana-program-error 3.0.1.
ERRORS = ("Custom(0)", "InvalidArgument", "InvalidInstructionData", "InvalidAccountData", "AccountDataTooSmall", "InsufficientFunds", "IncorrectProgramId", "MissingRequiredSignature",
          "AccountAlreadyInitialized", "UninitializedAccount", "NotEnoughAccountKeys", "AccountBorrowFailed", "MaxSeedLengthExceeded", "InvalidSeeds", "BorshIoError",
          "AccountNotRentExempt", "UnsupportedSysvar", "IllegalOwner", "MaxAccountsDataAllocationsExceeded", "InvalidRealloc", "MaxInstructionTraceLengthExceeded",
          "BuiltinProgramsMustConsumeComputeUnits", "InvalidAccountOwner", "ArithmeticOverflow", "Immutable", "IncorrectAuthority")


def error(result):
    """The error that a program's result means, or None."""
    upper, lower = result >> 32, result & 0xFFFFFFFF
    if not upper:
        return f"Custom({lower})" if lower else None
    return ERRORS[upper - 1] if not lower and upper <= len(ERRORS) else "InvalidError"


def last_restart_slot(m):
    """The slot of the last restart of the cluster. Like the Clock it is the bank's own, and a bank that was not told it refuses the program."""
    m.pay(syscalls.BASE + 8)
    to = m.get(1)
    if to >= INPUT:
        raise syscalls.Fault(syscalls.FAILED, "a sysvar into the input")
    memory, start = m.place(to, 8, store=True, aligned=8)
    slot = getattr(m.frame.bank, "last_restart_slot", None) if m.frame else None
    if slot is None:
        raise Unsupported("a program that asks for a sysvar that this bank does not have")
    memory[start:start + 8] = slot.to_bytes(8, "little")


def table():
    return cv17_syscall_table() | {syscalls.identifier("sol_get_last_restart_slot"): last_restart_slot}


_V3 = v3_interpreter(table())


class OldProgramBank(FullReplayBank):
    """``v0_programs``: files of the loader BPFLoader2. ``upgradeable_v0``: v0 files of the upgradeable loader."""
    schema = "crust/local-bank/cv17-old-programs-preview"

    def __init__(self, accounts, config, programs, sysvars_map=None, v0_programs=None, upgradeable_v0=None, last_restart_slot=None):
        both = {**(v0_programs or {}), **(upgradeable_v0 or {})}
        super().__init__(accounts, config, programs, sysvars_map, both, table())
        if last_restart_slot is not None and not 0 <= last_restart_slot < 1 << 64:
            raise ValueError("not a slot")
        self.last_restart_slot = last_restart_slot
        self.upgradeable = {key: self._program_account(key) for key in upgradeable_v0 or {}}

    def _program_account(self, key):
        place, _ = find_program_address([address_bytes(key)], address_bytes(invoke.UPGRADEABLE))
        data = b"\2\0\0\0" + (place if isinstance(place, bytes) else address_bytes(place))
        return Account(_RULE["exempt_minimum"](len(data), self.config.rent_per_byte), data, address(address_bytes(invoke.UPGRADEABLE)), True)

    def held(self, work, key):
        return self.upgradeable[key] if key in self.upgradeable else super().held(work, key)

    def one(self, work, ins, signers, writable, left, above=None):
        """As in the banks below, but a result can also be one of the errors that Solana's programs share."""
        key = ins.program_id
        if key not in self.files and key not in self.v0_files:
            return super().one(work, ins, signers, writable, left, above)
        regions = sbpf.program_input([(a.address, self.held(work, a.address), a.address in signers, a.address in writable) for a in ins.accounts], ins.data, key)
        frame = invoke.Frame(self, work, ins, signers, writable, regions, above)
        if key in self.v0_files:
            result, units = sbpf_v0.run_v0(self.v0_files[key], regions, left, self, frame, syscall_table=self._cv17_syscall_table)
        else:
            result, units = _V3.run(self.files[key], regions, left, self, frame)
        return units, error(result) or self._keep(frame)

    def snapshot(self):
        raise Unsupported("saving a bank of old programs")
