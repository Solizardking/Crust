"""The Crust bank with System Program Assign (instruction 1), which `mark` uses. Opt-in: the banks and receipts of CV-14 to CV-17 stay as they are.

Only the one case that `golden.py` compares with Agave 4.5.2 runs: an empty or zeroed wallet, writable, signed for by the calling program.
Every other use of Assign stops the run as unsupported.
"""
from dataclasses import replace
import struct

from crust_sdk.app import SYSTEM_PROGRAM, address
from research.cv14.m1.bank import ABSENT, Unsupported
from research.cv17.system_allocate import AllocateBank


class AssignBank(AllocateBank):
    schema = "crust/local-bank/foundry-system-assign-preview"

    def _system(self, work, ins, signers, writable):
        if len(ins.data) < 4 or struct.unpack_from("<I", ins.data)[0] != 1:
            return super()._system(work, ins, signers, writable)
        if len(ins.data) != 36 or len(ins.accounts) != 1:
            raise Unsupported("malformed System Assign instruction")
        key, owner = ins.accounts[0].address, address(ins.data[4:])
        account = work.get(key, ABSENT)
        if key not in writable or key not in signers or any(account.data) or account.owner != SYSTEM_PROGRAM or owner == SYSTEM_PROGRAM:
            raise Unsupported("a use of System Assign that was not compared with Agave")
        work[key] = replace(account, owner=owner)
