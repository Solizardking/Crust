"""The whole bank over the end of an epoch. Agave is not needed here: the receipt says what it gave, and Crust must give the same again."""
import json
from pathlib import Path
import struct
import types
import unittest

from crust_sdk.app import address
from research.cv17 import epoch_bank, epoch_boundary as boundary
from research.cv17.epoch_bank import NEVER, Refused, Stake, Vote, activation, siphash13

RECEIPT = json.loads(Path(boundary.__file__).with_name("epoch-boundary-receipt.json").read_text())
SHORT, STAKES, VALIDATORS = "epochs of 32", "many stake accounts", "many validators"
FIRST = {}
#: One line of the rules, and what stands there instead.
WRONG = {
    "stake starts by 25% in an epoch": (SHORT, "TOP) * 900, TOP)", "TOP) * 2500, TOP)"),
    "stake starts without its first lamport": (SHORT, "working + max(1, ", "working + max(0, "),
    "stake that stops in an epoch does not work in it": (SHORT, "return working, 0, working\n    at =", "return 0, 0, working\n    at ="),
    "the old epoch is not in the history yet": (SHORT, "chosen = self.choose(self.stake_of_votes(new)", "chosen = self.choose(self.stake_of_votes(old)"),
    "a validator without a consensus key takes part": (SHORT, "if vote.key and stake", "if stake"),
    "lamports of delegators count for the fee": (SHORT, "account.lamports - vote.pending >=", "account.lamports >="),
    "no rent besides the fee": (SHORT, ">= rent(3762) + fee", ">= fee"),
    "the fee is the one of the first epoch": (SHORT, "self.more(key, -OTHERS.fee)", "self.more(key, -self.slots.fee)"),
    "the fee is not burned": (SHORT, "        self.change(INCINERATOR, None)\n", ""),
    "the last places go to validators with the same stake": (VALIDATORS, "if v[1] > last}", "if v[1] >= last}"),
    "a validator's part as it is now": (SHORT, "for e in (old, old + 1) if", "for e in () if"),
    "the part is rounded for the validator": (SHORT, "own = reward * (10_000 - min(part, 10_000)) // 10_000", "own = reward - reward * min(part, 10_000) // 10_000"),
    "a part for another validator is paid": (SHORT, "have[0 if have[2] == is_vote else 1] += lamports", "have[0] += lamports"),
    "a part below the rent is paid": (SHORT, "account.lamports > 0 or", "True or"),
    "credits are paid twice": (SHORT, "last - first if stake.seen < first else last - stake.seen", "last - first"),
    "credits of an earlier epoch are paid": (SHORT, "if credits > stake.seen and vote.credits[-1][0] == old:", "if credits > stake.seen:"),
    "credits that went down are kept": (SHORT, "return 0, credits\n", "return None\n"),
    "stake below the rent stays as it is": (SHORT, "min(due.amount, max(0, lamports - rent(200)))", "due.amount"),
    "stake that is gone does not stop": (SHORT, "stop=old if not amount and due.amount else stake.stop", "stop=stake.stop"),
    "the leader's fees are not owed to delegators": (SHORT, "Vote.read(account.data).pending + fees - own", "Vote.read(account.data).pending"),
    "what is owed stays owed": (SHORT, "account.data[:136] + bytes(8) + account.data[144:]", "account.data"),
    "a validator without stake gives it up": (SHORT, "out = 0 if share.get(key) == 0 else pending", "out = pending"),
    "shares are not sorted": (SHORT, "sorted(share, key=address_bytes)", "share"),
    "all stake accounts are paid at once": (STAKES, "most = 1 if new <", "most = 1 if True or new <"),
    "one block pays as many as before": (STAKES, "-(-len(self.due) // OTHERS.stakes)", "-(-len(self.due) // self.slots.stakes)"),
    "other stake accounts in each block": (STAKES, "v2 ^= 255", "v2 ^= 254"),
    "the plan is for this block": (SHORT, "self.starts = self.height + 1", "self.starts = self.height"),
    "lamports stay in the account of the plan": (SHORT, "None if active else 1)", "None)"),
    "inflation without its yearly loss": (SHORT, "left = left * base >> 64", "pass"),
    "inflation with the slots of 200 ms from the start": (SHORT, "80 * 10**12, self.slots.nanoseconds", "80 * 10**12, OTHERS.nanoseconds"),
    "inflation without the rewards just paid": (SHORT, "self.may_pay(capital + kept, new)", "self.may_pay(capital, new)"),
    "the slot before is not in the hashes": (SHORT, "slot_hashes((self.accounts.get(SLOT_HASHES) or empty).data, self.slot, self.hash)", "slot_hashes((self.accounts.get(SLOT_HASHES) or empty).data, slot, self.hash)"),
}


def hashes(title, kind):
    """The hash of every bank of a chain, from the first one on."""
    if title not in FIRST:
        FIRST[title] = boundary.first_bank(title)
    for _, _, bank in boundary.run(title, FIRST[title], kind):
        yield address(bank.hash)


class Boundary(unittest.TestCase):
    def test_crust_gives_again_what_the_receipt_says(self):
        self.assertEqual(set(RECEIPT["chains"]), set(boundary.CHAINS))
        for title in boundary.CHAINS:
            self.assertEqual(boundary.compare(title), RECEIPT["chains"][title], title)
        self.assertEqual((RECEIPT["different"], RECEIPT["together"]["ends_of_epochs"]), (0, 22))

    def test_a_wrong_rule_gives_another_hash(self):
        """Each of these changes one line of the rules. The block that finds it must be one that the chains have."""
        source, right = Path(epoch_bank.__file__).read_text(), {}
        for what, (title, line, wrong) in WRONG.items():
            with self.subTest(what):
                self.assertEqual(source.count(line), 1, line)
                module = types.ModuleType("epoch_bank_wrong")
                exec(compile(source.replace(line, wrong), "wrong", "exec"), module.__dict__)
                if title not in right:
                    right[title] = list(hashes(title, epoch_bank.EpochBank))
                found = False
                try:
                    found = any(a != b for a, b in zip(right[title], hashes(title, module.EpochBank)))
                except (module.Refused, struct.error):          # an account below zero cannot be written
                    found = True
                self.assertTrue(found)

    def test_siphash(self):
        """Vectors of SipHash-1-3 with a key of zeros, from Rust's own ``DefaultHasher``."""
        for data, want in SIPHASH.items():
            self.assertEqual(siphash13(data), want)

    def test_how_stake_starts_and_stops(self):
        history = {0: (1000, 500, 0), 1: (1090, 410, 0), 2: (1188, 312, 400)}
        stake = Stake("v", 250, 0, NEVER, 0)
        self.assertEqual([activation(stake, e, history) for e in (0, 1, 2)], [(0, 250, 0), (45, 205, 0), (94, 156, 0)])
        stopping = Stake("v", 400, NEVER, 2, 0)
        self.assertEqual([activation(stopping, e, history) for e in (1, 2, 3)], [(400, 0, 0), (400, 0, 400), (294, 0, 294)])
        self.assertEqual(activation(Stake("v", 5, 1, 1, 0), 2, history), (0, 0, 0))
        for stake, epoch in ((Stake("v", 5, 3, NEVER, 0), 2), (Stake("v", 5, 3, NEVER, 0), 4)):
            with self.assertRaises(Refused):
                activation(stake, epoch, history)

    def test_what_crust_does_not_know_it_refuses(self):
        def bank():
            return epoch_bank.EpochBank(boundary.first_bank(SHORT), boundary.blockhash(SHORT, 0), boundary.CHAINS[SHORT][0], 400)
        with self.assertRaisesRegex(Refused, "without a block"):
            bank().open(64)
        tower, key = bank(), boundary.who("five percent")
        tower.data(key, Vote.with_entries(tower.accounts[key].data, [(0, 5, 0)]))
        with self.assertRaisesRegex(Refused, "before Alpenglow"):
            tower.open(32)
        with self.assertRaisesRegex(Refused, "another version"):
            Vote.read(b"\1" + bytes(3761))
        data = bank().accounts[key].data
        with self.assertRaisesRegex(Refused, "more credits"):
            Vote.with_entries(data, [(1, 2, 3)] * 200)
        rich = bank()
        for slot in (1, 32, 33):
            rich.open(slot)
            rich.finish(key, boundary.blockhash("other", slot), 0, boundary.BORN * 10**9 + slot)
        rich.data(key, Vote.with_entries(rich.accounts[key].data, [(1, 10**15, 0)]))
        with self.assertRaisesRegex(Refused, "more rewards"):
            rich.open(64)

    def test_it_promises_no_more_than_it_shows(self):
        self.assertEqual({k for k, v in RECEIPT["claims"].items() if v}, {"whole_bank_hash_over_an_epoch", "stake_rewards_and_fee_of_validators"})


SIPHASH = {bytes(range(0)): 0xd1fba762150c532c, bytes(range(1)): 0x68a914128e01e473, bytes(range(7)): 0x2f098ab0c751325a, bytes(range(8)): 0xead411e67ebe2eea, bytes(range(9)): 0x75927f9d95124362, bytes(range(64)): 0x75e05fd5bbc870c6, }

if __name__ == "__main__":
    unittest.main()
