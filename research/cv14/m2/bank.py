"""crust/local-bank/v2: the M1 bank with the rules of Agave 4.5.2.

M1 follows the older Agave code in LiteSVM (solders 0.29.0). Agave 4.5.2 differs in three ways, all
found by running the M1 cases on it and then read in its source (``svm/src`` at tag ``v4.5.2``):

* SIMD-0392. An account below the rent minimum may no longer lose lamports, unless it ends empty. It
  may keep or gain them if its owner stays the same and its data does not grow.
* That rule sees the payer after the fee was taken, not before.
* A payer that does not exist is "invalid", not "not found".
"""
from research.cv14.m1 import bank as m1


class Bank(m1.Bank):
    schema = "crust/local-bank/v2"
    no_payer = "InvalidAccountForFee"

    def _before(self, key, charged):
        return charged.get(key, m1.ABSENT)

    def _rent_ok(self, before, after):
        minimum = m1._RULE["exempt_minimum"](len(after.data), self.config.rent_per_byte)
        if not after.lamports or m1._RULE["covers"](after.lamports, minimum):
            return True
        return (before.lamports > 0 and before.owner == after.owner and len(before.data) >= len(after.data)
                and m1._RULE["covers"](after.lamports, before.lamports))
