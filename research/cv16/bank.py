"""Separate offline CV-16 ordinary program execution research bank.

The frozen CV-14/15 bank remains unchanged. This is not network ingress.
"""
from dataclasses import replace
from research.cv14.m1.bank import ABSENT, Unsupported
from research.cv14.m3.bank import Bank as FrozenBank
from research.cv16 import sbpf


# Solana program-error ABI encodes Custom(0) separately from success (0).
CUSTOM_ZERO = 1 << 32


class Bank(FrozenBank):
    schema = "crust/local-bank/cv16-preview"

    def _run(self, work, ins, signers, writable):
        if ins.program_id not in self.files:
            return super()._run(work, ins, signers, writable)
        regions = sbpf.program_input([(a.address, work.get(a.address, ABSENT),
                                       a.address in signers, a.address in writable)
                                      for a in ins.accounts], ins.data, ins.program_id)
        result, units = sbpf.run(self.files[ins.program_id], regions)
        if result == CUSTOM_ZERO:
            return units, "Custom(0)"
        if result >> 32:
            raise Unsupported("unsupported research return value")
        if result:
            return units, f"Custom({result})"
        for _, data, key in regions:
            if key is not None:
                work[key] = replace(work[key], data=bytes(data))
        return units, None
