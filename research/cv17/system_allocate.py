"""Ordinary System Program Allocate (instruction 8) lane for CV-17 Crust bank.

Follows pinned Agave 4.5.2 (Apache-2.0) SystemInstruction::Allocate { space } rules;
no code is copied from Agave. Preserves frozen CV-14/15/16/17 banks and receipts.
"""
from dataclasses import replace
import struct

from crust_sdk.app import SYSTEM_PROGRAM
from research.cv14.m1.bank import ABSENT, MAX_DATA, Unsupported, _Failed
from research.cv16 import sbpf
from research.cv16.bank import TOO_MUCH
from research.cv17.compute_budget import ComputeBudgetBank


class AllocateBank(ComputeBudgetBank):
    """Opt-in CV-17 bank adding System Program Allocate (kind 8) on top of ComputeBudgetBank."""
    schema = "crust/local-bank/cv17-system-allocate-preview"

    def _system(self, work, ins, signers, writable):
        kind = struct.unpack_from("<I", ins.data)[0] if len(ins.data) >= 4 else None
        if kind == 8:
            if len(ins.data) != 12 or len(ins.accounts) != 1:
                raise Unsupported("malformed System Allocate instruction")
            target = ins.accounts[0].address
            if target not in writable:
                raise Unsupported("a read-only account in System Allocate")
            space = struct.unpack_from("<Q", ins.data, 4)[0]
            if target not in signers:
                raise _Failed("MissingRequiredSignature")
            account = work.get(target, ABSENT)
            if account.data or account.owner != SYSTEM_PROGRAM:
                raise _Failed("Custom(0)")
            if space > MAX_DATA:
                raise _Failed("Custom(3)")
            self.grown += space
            if self.grown > sbpf.GROWTH:
                raise _Failed(TOO_MUCH)
            work[target] = replace(account, data=bytes(space))
            return
        return super()._system(work, ins, signers, writable)
