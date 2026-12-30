"""CV-16 opt-in ordinary SetComputeUnitLimit research bank.

Preserves the #1220 bank and its historical receipts. Other budget settings,
malformed instructions, and nonempty budget account lists are outside this lane.
"""
import struct

from crust_sdk.app import SYSTEM_PROGRAM
from research.cv14.m1.bank import Unsupported
from research.cv16 import sbpf
from research.cv16.bank import Bank as FaultBank, BUILTIN_UNITS, TRANSACTION_UNITS

COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
COMPUTE_BUDGET_UNITS = 150


def transaction_limit(instructions):
    limit = None
    default = 0
    for ins in instructions:
        if ins.program_id == COMPUTE_BUDGET:
            default += BUILTIN_UNITS
            if ins.accounts or len(ins.data) < 5 or ins.data[0] != 2:
                raise Unsupported("outside ordinary SetComputeUnitLimit scope")
            if limit is not None:
                raise Unsupported("duplicate SetComputeUnitLimit")
            # Pinned Agave uses try_from_slice_unchecked; trailing bytes are ignored.
            limit = struct.unpack_from("<I", ins.data, 1)[0]
        else:
            default += BUILTIN_UNITS if ins.program_id == SYSTEM_PROGRAM else sbpf.MAX_UNITS
    return min(TRANSACTION_UNITS, default if limit is None else limit)


class Bank(FaultBank):
    schema = "crust/local-bank/cv16-compute-limit-preview"

    def __init__(self, accounts, config, programs):
        if COMPUTE_BUDGET in accounts or COMPUTE_BUDGET in programs:
            raise Unsupported("compute-budget builtin address reserved")
        super().__init__(accounts, config, programs)
        self.programs |= {COMPUTE_BUDGET}

    @classmethod
    def restore(cls, saved):
        # FrozenBank.restore dispatches through a constructor adapter. Use this
        # lane's constructor, not FaultBank's explicit constructor.
        if saved.get("schema") != cls.schema:
            raise ValueError("wrong compute-limit snapshot schema")
        from research.cv14.m1.bank import Account, Config
        bank = cls({k: Account(int(a["lamports"]), bytes.fromhex(a["data"]), a["owner"], a["executable"])
                    for k, a in saved["accounts"].items()}, Config(**saved["config"]),
                   {k: bytes.fromhex(v) for k, v in saved["programs"].items()})
        if bank.digest() != saved["state_sha256"]:
            raise ValueError("the snapshot does not match its digest")
        return bank

    def execute(self, tx):
        self.left = transaction_limit(tx.instructions)
        # Skip the legacy preview's default-only reset; use the frozen
        # transaction admission / execution loop with our metered _run.
        return super(FaultBank, self).execute(tx)

    def _one(self, work, ins, signers, writable):
        if ins.program_id == COMPUTE_BUDGET:
            return COMPUTE_BUDGET_UNITS, None
        return super()._one(work, ins, signers, writable)
