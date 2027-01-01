"""The clock over epochs. Agave is not needed here: the receipt says what it gave, and Crust must give the same again."""
import json
from pathlib import Path
import struct
import unittest

from crust_sdk.app import AccountMeta, Instruction, address_bytes
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv16 import sysvars
from research.cv16.syscalls_reference import FINISH, STACK, START, call, file, keep
from research.cv17 import clock_epochs as epochs, whole_bank
from research.cv17.epoch_clock import CLOCK, Refused, Schedule, closed, opened
from research.cv17.syscalls_parity import OTHER_SYSVARS, CV17SyscallBank
from research.cv_state_01 import pilot


class Clock(unittest.TestCase):
    def test_crust_gives_again_what_the_receipt_says(self):
        receipt = json.loads((Path(epochs.__file__).parent / "clock-epochs-receipt.json").read_text())
        self.assertEqual(set(receipt["chains"]), set(epochs.CHAINS))
        for title, schedule in epochs.CHAINS.items():
            genesis, blocks = epochs.chain(title, schedule)
            self.assertEqual(epochs.summary(schedule, blocks, epochs.run(genesis, blocks, schedule)), receipt["chains"][title], title)
        self.assertEqual((receipt["different"], receipt["together"]["epochs"]), (0, 27))

    def test_a_wrong_clock_gives_other_results(self):
        def changed(at, how):
            def see(parent, slot, schedule):
                fields = list(CLOCK.unpack(opened(parent, slot, schedule)))
                fields[at] = how(CLOCK.unpack(parent), fields)
                return sysvars.clock(*fields)
            return see
        title, schedule = next(iter(epochs.CHAINS.items()))
        genesis, blocks = epochs.chain(title, schedule)
        right = list(epochs.run(genesis, blocks, schedule))
        for what, see, locks in (("the parent's clock", lambda parent, *_: parent, True), ("one second later", changed(4, lambda old, new: new[4] + 1), True),
                                 ("the epoch starts as the last one did", changed(1, lambda old, new: old[1]), False)):
            wrong = list(epochs.run(genesis, blocks, schedule, see))
            self.assertTrue(any(a[3] != b[3] for a, b in zip(right, wrong)), what)
            self.assertEqual(any(a[2] != b[2] for a, b in zip(right, wrong)), locks, what)

    def test_the_first_block_of_an_epoch(self):
        schedule, parent = Schedule(32, 32), sysvars.clock(31, 1000, 0, 1, 1015)
        self.assertEqual(CLOCK.unpack(opened(parent, 32, schedule)), (32, 1015, 1, 2, 1015))                    # the parent's time
        left = closed(parent, 32, 1016_999_999_999, schedule)
        self.assertEqual(CLOCK.unpack(left), (32, 1016, 1, 2, 1016))                                            # its own time
        self.assertEqual(CLOCK.unpack(opened(left, 33, schedule)), (33, 1016, 1, 2, 1016))

    def test_the_recorded_chain(self):
        """For Agave's 68 recorded blocks these rules leave the clocks that gave the 68 bank hashes."""
        evidence = pilot.Evidence()
        before, after, times = evidence.snapshot("before"), evidence.snapshot("after"), json.loads(whole_bank.TIMES.read_text())
        schedule = Schedule.read(before.accounts[epochs.SCHEDULE].data)
        clock = before.accounts[sysvars.CLOCK].data
        for slot, time in sorted((int(s), t) for s, t in times.items()):
            self.assertEqual(opened(clock, slot, schedule), struct.pack("<Q", slot) + clock[8:])
            clock, old = closed(clock, slot, time, schedule), clock
            self.assertEqual(clock, whole_bank.clock(old, slot, time))
        self.assertEqual(clock, after.accounts[sysvars.CLOCK].data)

    def test_epochs_follow_each_other(self):
        for schedule in (Schedule(32, 32), Schedule(45, 45), Schedule(256, 256, True), Schedule(100, 100, True), Schedule(33, 33, True)):
            want, slot, size = [], 0, 32 if schedule.warmup else schedule.slots
            while len(want) < 1500:
                want += [slot] * size
                slot, size = slot + 1, size * 2 if size * 2 < schedule.slots else schedule.slots
            self.assertEqual([schedule.epoch(s) for s in range(1500)], want[:1500], schedule)
            self.assertTrue(all(schedule.leaders(s) == want[s] + 1 for s in range(1500)), schedule)
            self.assertEqual(Schedule.read(schedule.data), schedule)

    def test_what_is_refused(self):
        schedule, parent = Schedule(32, 32), sysvars.clock(31, 1000, 0, 1, 1015)
        for bad in (lambda: opened(parent, 31, schedule), lambda: opened(parent, (1 << 64) - 1, schedule), lambda: opened(parent[:-1], 32, schedule),
                    lambda: opened(parent, 32, Schedule(64, 32)), lambda: opened(sysvars.clock(31, 1000, 1, 1, 1015), 32, schedule),
                    lambda: closed(parent, 32, -1, schedule), lambda: closed(parent, 32, 1 << 63, schedule), lambda: Schedule(31, 31),
                    lambda: Schedule.read(schedule.data[:-1]), lambda: Schedule.read(schedule.data[:16] + b"\2" + schedule.data[17:]),
                    lambda: Schedule.read(schedule.data[:17] + b"\1" + schedule.data[18:])):
            self.assertRaises(Refused, bad)


class SysvarByName(unittest.TestCase):
    def test_a_sysvar_that_the_bank_does_not_have_is_never_called_unknown(self):
        """Agave gives a program these five. This bank said "not found" before, which is another result."""
        payer, key = name("epochs payer"), name("epochs key")
        for wanted in sorted(OTHER_SYSVARS):
            pid = name(wanted)
            elf = file([[*START, *call("sol_get_sysvar", 0, STACK, 0, 8), *keep(0, 0), *FINISH]], address_bytes(wanted))
            bank = CV17SyscallBank({payer: Account(SOL), key: Account(SOL, bytes(8), pid)}, m4.CONFIG, {pid: elf}, {sysvars.CLOCK: sysvars.clock(1, 2, 3, 4, 5)})
            with self.assertRaisesRegex(Unsupported, "does not have"):
                bank.execute(Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),)))


if __name__ == "__main__":
    unittest.main()
