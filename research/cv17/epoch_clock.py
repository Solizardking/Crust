"""Which clock a program sees in a block, and which one the block leaves, also when an epoch ends. For a chain that runs Alpenglow.

The rules come from Agave 4.5.2, ``runtime/src/bank.rs`` (``update_clock_slot_for_alpenglow`` and ``update_clock_from_footer``) and
solana-epoch-schedule 3.4.0. This file copies no code from them.

* While a block runs, programs see its own slot and epoch, but the time at which its parent ended.
* When it ends, its own time goes in.
* In the first block of an epoch, the start of the epoch is the parent's time while the block runs, and its own time when it ends. So two
  programs in two blocks of one epoch can see two different starts of it.

A chain that still runs Tower takes its time from votes. That is another rule, and this file does not have it.
"""
from dataclasses import dataclass
import struct

from research.cv16 import sysvars

SECOND, FIRST, TOP = 10**9, 32, 1 << 64           # an epoch is never shorter than 32 slots
ACCOUNT = struct.Struct("<QQ?QQ")                 # what the EpochSchedule account holds
CLOCK = struct.Struct("<QqQQq")


class Refused(ValueError):
    """Not a state that these rules cover."""


@dataclass(frozen=True)
class Schedule:
    """How slots make epochs. With ``warmup`` the first epochs have 32, 64, 128, ... slots until they reach ``slots``."""
    slots: int
    offset: int                                   # how many slots ahead the leaders are chosen
    warmup: bool = False

    def __post_init__(self):
        if not FIRST <= self.slots < 1 << 32 or not 0 <= self.offset < 1 << 32:
            raise Refused("a schedule of epochs that is too short or too long")

    @classmethod
    def read(cls, data):
        """From the account of the chain. The two numbers that follow from the others must fit."""
        if len(data) != ACCOUNT.size or data[16] > 1:
            raise Refused("not an EpochSchedule account")
        slots, offset, warmup, *rest = ACCOUNT.unpack(data)
        found = cls(slots, offset, warmup)
        if tuple(rest) != found.normal:
            raise Refused("an EpochSchedule account that does not fit together")
        return found

    @property
    def data(self):
        return ACCOUNT.pack(self.slots, self.offset, self.warmup, *self.normal)

    @property
    def normal(self):
        """The first epoch of full length, and its first slot."""
        if not self.warmup:
            return 0, 0
        whole = 1 << (self.slots - 1).bit_length()
        return whole.bit_length() - FIRST.bit_length(), whole - FIRST

    def epoch(self, slot):
        epoch, first = self.normal
        return (slot + FIRST).bit_length() - FIRST.bit_length() if slot < first else epoch + (slot - first) // self.slots

    def leaders(self, slot):
        """The last epoch whose leaders are known in this slot."""
        epoch, first = self.normal
        return self.epoch(slot) + 1 if slot < first else epoch + (slot - first + self.offset) // self.slots


def _next(parent, slot, schedule):
    if len(parent) != CLOCK.size:
        raise Refused("not a Clock account")
    old, start, epoch, leaders, time = CLOCK.unpack(parent)
    if (epoch, leaders) != (schedule.epoch(old), schedule.leaders(old)):
        raise Refused("the parent's clock is from another schedule")
    if not old < slot < TOP - (1 << 33):
        raise Refused("a block that does not come after its parent")
    return start, time, epoch != schedule.epoch(slot)


def opened(parent, slot, schedule):
    """What programs see in the block at ``slot``. ``parent`` is what the Clock account held when the parent ended."""
    start, time, first = _next(parent, slot, schedule)
    return sysvars.clock(slot, time if first else start, schedule.epoch(slot), schedule.leaders(slot), time)


def closed(parent, slot, nanoseconds, schedule):
    """What the block at ``slot`` leaves. ``nanoseconds`` is the time that the block itself says."""
    start, _, first = _next(parent, slot, schedule)
    if not 0 <= nanoseconds < 1 << 63:
        raise Refused("a time before 1970, or one that does not fit")
    now = nanoseconds // SECOND
    return sysvars.clock(slot, now if first else start, schedule.epoch(slot), schedule.leaders(slot), now)
