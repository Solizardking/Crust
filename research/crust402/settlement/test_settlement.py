"""The gate after a payment: the same answers as Lean, every reason seen, and wrong rules are noticed."""
from dataclasses import replace
import json
from pathlib import Path
import shutil
import unittest

import settlement as S

HERE = Path(__file__).resolve().parent
RULES = S.Rules(1, 7, 9, 600)
BILL = S.Invoice(1, 1, 5, 7, 9, 250, 42, 111, 1_000)
SEEN = S.Evidence(1, 111, 5, 7, 9, 250, True, False)


def careless(**skip):
    """A service that leaves out one check."""
    class Careless(S.Service):
        def look(self, e):
            row = self.find(transfer=e.transfer)
            right = {} if row is None else {"network": row[0].network, "payer": row[0].payer, "service": row[0].service, "asset": row[0].asset, "amount": row[0].amount, "final": True, "failed": False}
            return super().look(replace(e, **{name: right[name] for name in skip if name in right}))
    return Careless


class Early(S.Service):
    def absent(self, network, id, height):
        return super().absent(network, id, height + 1)


class Twice(S.Service):
    def deliver(self, id):
        row = self.find(id=id)
        if row and row[1] == S.DELIVERED:
            return 0
        return super().deliver(id)


class Trusting(S.Service):
    def deliver(self, id):
        row = self.find(id=id)
        if row and row[1] == S.WAITING:
            row[1] = S.SETTLED
        return super().deliver(id)


class Reused(S.Service):
    def reserve(self, i):
        old = self.find(transfer=i.transfer)
        if old and i.id != old[0].id:
            got = super().reserve(replace(i, transfer=-i.id))
            return got
        return super().reserve(i)


class Generous(S.Service):
    def absent(self, network, id, height):
        got = super().absent(network, id, height)
        self.left += got == 0
        return got


WRONG = {**{f"does not look at the {name}": careless(**{name: 1}) for name in ("network", "payer", "service", "asset", "amount", "final", "failed")},
         "releases one height early": Early, "hands over twice": Twice, "hands over what was not paid": Trusting, "takes one transfer for two invoices": Reused, "gives back too much": Generous}


class Gate(unittest.TestCase):
    runs = [S.made_up_run(n) for n in range(S.RUNS)]
    receipt = json.loads((HERE / "receipt.json").read_text())

    def service(self, *steps):
        s = S.Service(RULES, 1_000)
        for name, *what in steps:
            self.assertEqual(getattr(s, name)(*what), 0)
        return s

    def test_every_difference_is_refused(self):
        for change in ({"network": 2}, {"payer": 6}, {"service": 8}, {"asset": 8}, {"amount": 249}, {"amount": 251}, {"final": False}, {"failed": True}):
            s = self.service(("reserve", BILL))
            self.assertEqual((s.look(replace(SEEN, **change)), s.deliver(1)), (9, 15), change)

    def test_late_money_is_not_lost_but_not_delivered(self):
        s = self.service(("reserve", BILL), ("absent", 1, 1, 1_001))
        self.assertEqual((s.left, s.look(SEEN), s.deliver(1)), (1_000, 10, 15))

    def test_every_reason_comes_up(self):
        self.assertTrue(all(n > 0 for n in self.receipt["reasons"].values()), self.receipt["reasons"])
        self.assertEqual(sum(self.receipt["reasons"].values()), self.receipt["events"])

    def test_the_receipt_is_of_these_files(self):
        answers = "\n".join(line for run in self.runs for line in S.lines(run))
        self.assertEqual(S.sha256(answers.encode()).hexdigest(), self.receipt["answers_sha256"])
        self.assertEqual({name: S.sha256((HERE / name).read_bytes()).hexdigest() for name in self.receipt["files"]}, self.receipt["files"])

    def test_wrong_rules_are_noticed(self):
        for name, kind in WRONG.items():
            with self.subTest(name):
                self.assertTrue(any(S.lines(run) != S.lines(run, kind) for run in self.runs))

    def test_the_money_is_always_all_there(self):
        for run in self.runs:
            for line in S.lines(run):
                left, held = map(int, line.split()[1:3])
                self.assertEqual(left + held, run[1])

    def test_nothing_here_can_pay(self):
        source = (HERE / "settlement.py").read_text()
        for word in ("socket", "urllib", "http", "requests", "private_key", "sendTransaction"):
            self.assertNotIn(word, source)

    @unittest.skipUnless(shutil.which("lean"), "Lean 4.36.0 is not here, and that is not a pass")
    def test_lean_again(self):
        theirs, axioms = S.lean(self.runs)
        self.assertEqual(theirs, [line for run in self.runs for line in S.lines(run)])
        self.assertEqual(axioms, self.receipt["theorems"])
        self.assertEqual(len(axioms), 7)
        self.assertLessEqual({a for used in axioms.values() for a in used}, {"propext", "Classical.choice", "Quot.sound"})


if __name__ == "__main__":
    unittest.main()
