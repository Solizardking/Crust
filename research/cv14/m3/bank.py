"""crust/local-bank/v3: the M2 bank, which can also run Crust programs in its own interpreter."""
from dataclasses import replace
import hashlib

from crust_sdk.app import SYSTEM_PROGRAM, address_bytes
from research.cv14.m1.bank import ABSENT, Config, Unsupported
from research.cv14.m2 import bank as m2
from . import sbpf


class Bank(m2.Bank):
    """``programs`` maps a program address to its file. They cannot change while the bank runs."""
    schema = "crust/local-bank/v3"

    def __init__(self, accounts, config: Config, programs: dict[str, bytes]):
        super().__init__(accounts, config)
        self.files = dict(programs)
        for key, elf in self.files.items():
            address_bytes(key)
            sbpf.load(elf)
            if key == SYSTEM_PROGRAM or key in self.accounts:
                raise ValueError(f"{key} is already in use")
        self.programs = frozenset({SYSTEM_PROGRAM, *self.files})

    def digest(self):
        out = hashlib.sha256(bytes.fromhex(super().digest()))
        for key in sorted(self.files, key=address_bytes):
            out.update(address_bytes(key) + hashlib.sha256(self.files[key]).digest())
        return out.hexdigest()

    def snapshot(self):
        return {**super().snapshot(), "programs": {k: elf.hex() for k, elf in sorted(self.files.items())}}

    @classmethod
    def restore(cls, saved):
        programs = {k: bytes.fromhex(elf) for k, elf in saved.get("programs", {}).items()}
        make = type("Restored", (cls,), {"__init__": lambda self, accounts, config: Bank.__init__(self, accounts, config, programs)})
        return super(Bank, make).restore(saved)

    def _run(self, work, ins, signers, writable):
        if ins.program_id not in self.files:
            return super()._run(work, ins, signers, writable)
        regions = sbpf.program_input([(a.address, work.get(a.address, ABSENT), a.address in signers, a.address in writable)
                                      for a in ins.accounts], ins.data, ins.program_id)
        code, units = sbpf.run(self.files[ins.program_id], regions)
        if code >> 32:
            raise Unsupported(f"a program that returns {code:#x}")
        if code:
            return units, f"Custom({code})"
        for _, data, key in regions:
            if key is not None:
                work[key] = replace(work[key], data=bytes(data))
        return units, None
