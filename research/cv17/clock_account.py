"""Read-only runtime Clock/Rent sysvar account lane for the CV-17 Crust bank.

Allows a transaction to pass a bank-supplied Clock or Rent sysvar as a read-only,
non-signer account to a program (e.g. SysvarC1ock11111111111111111111111111111111).
The sysvar bytes come strictly from the bank's block state (never from transaction data).
If the bank has no sysvar for that address, or the transaction requests signer/writable
access, execution fails closed with Unsupported.
"""
from dataclasses import replace

from crust_sdk.app import SYSTEM_PROGRAM
from research.cv14.m1.bank import _RULE, Account, Unsupported
from research.cv16.bank import Bank as Cv16Bank
from research.cv17.compute_budget import parse_budget
from research.cv17.system_allocate import AllocateBank

SYSVAR_OWNER = "Sysvar1111111111111111111111111111111111111"


class ClockAccountBank(AllocateBank):
    """Opt-in CV-17 bank exposing bank-held Clock/Rent sysvars as read-only accounts."""
    schema = "crust/local-bank/cv17-clock-account-preview"

    def held(self, work, key):
        if key in self.sysvars:
            data = self.sysvars[key]
            return Account(_RULE["exempt_minimum"](len(data), self.config.rent_per_byte), data, SYSVAR_OWNER, False)
        return super().held(work, key)

    def _roles(self, tx):
        for ins in tx.instructions:
            for a in ins.accounts:
                if a.address in self.sysvars and (a.signer or a.writable):
                    raise Unsupported("a sysvar as a signer or a writable account")
        return super()._roles(tx)

    def execute(self, tx):
        metas = [a.address for i in tx.instructions for a in i.accounts]
        if "1nc1nerator11111111111111111111111111111111" in metas:
            raise Unsupported("the incinerator")
        if any(key.endswith("1" * 16) and key != SYSTEM_PROGRAM and key not in self.sysvars for key in metas):
            raise Unsupported("an account of the runtime")
        limit, priority_fee = parse_budget(tx.instructions)
        self.named = {tx.payer, *metas, *(i.program_id for i in tx.instructions)}
        self.begin(limit, len(tx.instructions))
        if priority_fee == 0:
            return super(Cv16Bank, self).execute(tx)
        return super().execute(tx)
