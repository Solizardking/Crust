"""abort, sol_panic_, and the Clock and Rent that a program asks for. The rules come from Agave 4.5.2, and this file copies no code from it.

Clock and Rent are accounts of the runtime. The bank holds what they contained at the start of the block. A transaction cannot
bring its own: a bank without them refuses a program that asks. They come from the state, so they are as good as the state is.
"""
import struct

from research.cv14.m1.bank import Unsupported
from research.cv16 import syscalls

CLOCK, RENT = "SysvarC1ock11111111111111111111111111111111", "SysvarRent111111111111111111111111111111111"
SIZES = {CLOCK: (40, 40), RENT: (17, 24)}       # bytes in the account, and in the memory of a program, where zeros follow
INPUT = 4 << 32                                 # as in sbpf.py


def clock(slot, epoch_start, epoch, leader_epoch, now):
    """What the Clock account holds. ``epoch_start`` and ``now`` are in seconds."""
    return struct.pack("<QqQQq", slot, epoch_start, epoch, leader_epoch, now)


def rent(per_byte, threshold=1.0, burn=50):
    """What the Rent account holds."""
    return struct.pack("<QdB", per_byte, threshold, burn)


def checked(sysvars, rent_per_byte):
    """The accounts, if their size is right and the rent is the one that the bank uses."""
    for key, data in sysvars.items():
        if key not in SIZES or len(data) != SIZES[key][0]:
            raise ValueError(f"{key} is not a Clock or Rent account")
    if RENT in sysvars:
        per_byte, threshold, _ = struct.unpack("<QdB", sysvars[RENT])
        if per_byte * threshold != rent_per_byte:
            raise ValueError("another rent than the bank uses")
    return {key: bytes(sysvars[key]) for key in sorted(sysvars)}


def abort(m):
    raise syscalls.Fault(syscalls.FAILED, "the program gave up")


def panic(m):
    size = m.get(2)
    m.pay(size)                                 # the message is checked, but the error is the same
    m.read(m.get(1), size)
    raise syscalls.Fault(syscalls.FAILED, "the program panicked")


def give(m, key):
    stored, size = SIZES[key]
    m.pay(syscalls.BASE + size)
    to = m.get(1)
    if to >= INPUT:
        raise syscalls.Fault(syscalls.FAILED, "a sysvar into the input")
    m.place(to, size, store=True, aligned=8)
    held = m.frame.bank.sysvars if m.frame else {}
    if key not in held:
        raise Unsupported("a program that asks for a sysvar that this bank does not have")
    m.write(to, held[key].ljust(size, b"\0"), aligned=8)


syscalls.RUN.update({syscalls.identifier(name): run for name, run in {
    "abort": abort, "sol_panic_": panic, "sol_get_clock_sysvar": lambda m: give(m, CLOCK), "sol_get_rent_sysvar": lambda m: give(m, RENT)}.items()})
