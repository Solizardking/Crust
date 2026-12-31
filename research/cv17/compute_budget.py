"""Ordinary Compute Budget builtin lane for the CV-17 Crust bank (finishes #1222 on top of #1253/#1259).

Preserves the frozen CV-16/CV-17 banks and receipts. Rules follow pinned Agave 4.5.2 (Apache-2.0);
no code is copied from Agave.

Supported ordinary ComputeBudget111111111111111111111111111111 instructions (empty account list only):
  - tag 1: RequestHeapFrame(u32 bytes)        -- 32 KiB .. 256 KiB, multiple of 1024
  - tag 2: SetComputeUnitLimit(u32 units)     -- caps transaction CU limit (min with 1,400,000)
  - tag 3: SetComputeUnitPrice(u64 micro_lamports) -- priority fee = ceil(limit * price / 1_000_000)
  - tag 4: SetLoadedAccountsDataSizeLimit(u32 bytes) -- 1 .. 64 MiB

Duplicate settings, nonempty account lists, malformed data, or unknown tags raise Unsupported.
Each Compute Budget instruction consumes 150 CU (same as Agave 4.5.2 builtin).
"""
from dataclasses import replace
import struct

from crust_sdk.app import SYSTEM_PROGRAM
from research.cv14.m1.bank import _RULE, ABSENT, Outcome, Unsupported
from research.cv16 import sbpf
from research.cv16.bank import Bank as Cv16Bank, BUILTIN_UNITS, TRANSACTION_UNITS

COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
COMPUTE_BUDGET_UNITS = 150
MIN_HEAP, MAX_HEAP = 32 * 1024, 256 * 1024
MAX_LOADED_DATA = 64 * 1024 * 1024
MICRO_LAMPORTS_PER_LAMPORT = 1_000_000


def parse_budget(instructions):
    """Parse ordinary Compute Budget instructions; return (unit_limit, priority_fee_lamports)."""
    limit = None
    price = None
    heap = None
    loaded = None
    default = 0
    for ins in instructions:
        if ins.program_id == COMPUTE_BUDGET:
            default += BUILTIN_UNITS
            if ins.accounts or not ins.data:
                raise Unsupported("Compute Budget instruction with accounts or empty data")
            tag = ins.data[0]
            if tag == 1:
                if len(ins.data) < 5 or heap is not None:
                    raise Unsupported("malformed or duplicate RequestHeapFrame")
                val = struct.unpack_from("<I", ins.data, 1)[0]
                if val < MIN_HEAP or val > MAX_HEAP or val % 1024 != 0:
                    raise Unsupported("out-of-range RequestHeapFrame")
                heap = val
            elif tag == 2:
                if len(ins.data) < 5 or limit is not None:
                    raise Unsupported("malformed or duplicate SetComputeUnitLimit")
                limit = struct.unpack_from("<I", ins.data, 1)[0]
            elif tag == 3:
                if len(ins.data) < 9 or price is not None:
                    raise Unsupported("malformed or duplicate SetComputeUnitPrice")
                price = struct.unpack_from("<Q", ins.data, 1)[0]
            elif tag == 4:
                if len(ins.data) < 5 or loaded is not None:
                    raise Unsupported("malformed or duplicate SetLoadedAccountsDataSizeLimit")
                val = struct.unpack_from("<I", ins.data, 1)[0]
                if val == 0 or val > MAX_LOADED_DATA:
                    raise Unsupported("out-of-range SetLoadedAccountsDataSizeLimit")
                loaded = val
            else:
                raise Unsupported(f"unsupported Compute Budget instruction tag {tag}")
        else:
            default += BUILTIN_UNITS if ins.program_id == SYSTEM_PROGRAM else sbpf.MAX_UNITS

    effective_limit = min(TRANSACTION_UNITS, default if limit is None else limit)
    if price is None or price == 0:
        priority_fee = 0
    else:
        priority_fee = (effective_limit * price + MICRO_LAMPORTS_PER_LAMPORT - 1) // MICRO_LAMPORTS_PER_LAMPORT
    return effective_limit, priority_fee


class ComputeBudgetBank(Cv16Bank):
    """Opt-in CV-17 bank with ordinary Compute Budget support, preserving #1253 sysvars and #1259 snapshots."""
    schema = "crust/local-bank/cv17-compute-budget-preview"

    def __init__(self, accounts, config, programs, sysvars=None):
        if COMPUTE_BUDGET in accounts or COMPUTE_BUDGET in programs:
            raise Unsupported("compute-budget builtin address reserved")
        super().__init__(accounts, config, programs, sysvars)
        self.programs = frozenset({*self.programs, COMPUTE_BUDGET})

    def _check_runtime_accounts(self, metas):
        if any(key.endswith("1" * 16) and key != SYSTEM_PROGRAM for key in metas):
            raise Unsupported("an account of the runtime")

    def execute(self, tx):
        metas = [a.address for i in tx.instructions for a in i.accounts]
        if "1nc1nerator11111111111111111111111111111111" in metas:
            raise Unsupported("the incinerator")
        self._check_runtime_accounts(metas)
        limit, priority_fee = parse_budget(tx.instructions)
        self.named = {tx.payer, *metas, *(i.program_id for i in tx.instructions)}
        self.begin(limit, len(tx.instructions))
        if priority_fee == 0:
            return super(Cv16Bank, self).execute(tx)
        # Charge base fee + priority fee using the exact admission/rent rules of FrozenBank.
        signers, writable, keys = self._roles(tx)
        payer = self.get(tx.payer)
        fee = len(signers) * self.config.lamports_per_signature + priority_fee
        if not payer.lamports or payer.data or payer.owner != SYSTEM_PROGRAM:
            return Outcome("rejected", "InvalidAccountForFee", 0, 0)
        if not _RULE["covers"](payer.lamports, fee):
            return Outcome("rejected", "InsufficientFundsForFee", 0, 0)
        charged = replace(payer, lamports=_RULE["debit"](payer.lamports, fee))
        if not self._rent_ok(payer, charged):
            return Outcome("rejected", "InsufficientFundsForRent(0)", 0, 0)
        base = {**self.accounts, tx.payer: charged}
        work, units, error = dict(base), 0, None
        for index, ins in enumerate(tx.instructions):
            used, failed = self._run(work, ins, signers, writable)
            units += used
            if failed:
                error = f"InstructionError({index}, {failed})"
                break
        if error is None:
            for index, key in enumerate(keys):
                if key in writable and not self._rent_ok(self._before(key, base), work.get(key, ABSENT)):
                    error = f"InsufficientFundsForRent({index})"
                    break
        final = base if error else work
        self.accounts = {k: a for k, a in final.items() if a.lamports}
        return Outcome("failed" if error else "processed", error, fee, units)

    def one(self, work, ins, signers, writable, left, above=None):
        if ins.program_id == COMPUTE_BUDGET:
            if above is not None:
                raise Unsupported("Compute Budget called via CPI")
            if COMPUTE_BUDGET_UNITS > left:
                raise sbpf.Fault("ComputationalBudgetExceeded", "no units for Compute Budget")
            return COMPUTE_BUDGET_UNITS, None
        return super().one(work, ins, signers, writable, left, above)
