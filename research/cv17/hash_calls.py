"""sol_keccak256 and sol_sha512 for the CV-17 bank: 25 of the 44 system calls. The rules come from Agave 4.5.2, and this file copies no code from it.

Both take the same steps and cost the same as sol_sha256. The hashes themselves come from pycryptodome 3.23.0 and Python's hashlib.
sol_blake3 takes these steps too, but it is switched off on Devnet and on Mainnet. So a program that names it is still refused here.
"""
import hashlib

from research.cv16 import syscalls
from research.cv16.bank import Bank
from research.cv17.syscalls_parity import cv17_syscall_table, one_with, v3_interpreter


def keccak256():
    from Crypto.Hash import keccak              # here, so that everything else runs without this package
    return keccak.new(digest_bits=256)


def hashing(make, length):
    def run(m):
        pieces, count, result = m.get(1), m.get(2), m.get(3)
        if count > syscalls.PIECES:
            raise m.failed("too many pieces")
        m.pay(syscalls.HASH)
        m.place(result, length, store=True)     # before any piece is read: it decides the error if both are wrong
        total = make()
        for at, size in m.ranges(pieces, count):
            data = m.read(at, size)
            m.pay(max(syscalls.MEMORY, size // 2))
            total.update(data)
        m.write(result, total.digest())
    return run


CALLS = {"sol_keccak256": (keccak256, 32), "sol_sha512": (hashlib.sha512, 64)}


def table():
    """The 23 system calls of the CV-17 profile and these two. No other table is changed."""
    return cv17_syscall_table() | {syscalls.identifier(name): hashing(*how) for name, how in CALLS.items()}


class HashBank(Bank):
    """A bank whose v3 programs can use these calls. A CV-16 or CV-17 bank next to it still refuses them."""
    _v3_one = staticmethod(one_with(v3_interpreter(table())))

    def one(self, work, ins, signers, writable, left, above=None):
        return self._v3_one(self, work, ins, signers, writable, left, above)
