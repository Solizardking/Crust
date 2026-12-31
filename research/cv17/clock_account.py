"""Read-only runtime Clock/Rent sysvar account lane for the CV-17 Crust bank.

Allows a transaction to pass a bank-supplied Clock or Rent sysvar as a read-only,
non-signer account to a program (e.g. SysvarC1ock11111111111111111111111111111111).
The sysvar bytes come strictly from the bank's block state (never from transaction data).
If the bank has no sysvar for that address, or the transaction requests signer/writable
access, execution fails closed with Unsupported.
"""
from crust_sdk.app import SYSTEM_PROGRAM
from research.cv14.m1.bank import _RULE, Account, Unsupported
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

    def _check_runtime_accounts(self, metas):
        if any(key.endswith("1" * 16) and key != SYSTEM_PROGRAM and key not in self.sysvars for key in metas):
            raise Unsupported("an account of the runtime")
