"""What the Geyser source refuses, forks, a lost line anywhere, and a killed process.

    PYTHONPATH=.:sdk/python python -B -m unittest discover -s research/crust-index-handoff/tests -v

The lines are the ones of the real node in captures/, changed by the tests. That node was alone, so the forks are made up from its blocks.
"""
import copy
import json
from pathlib import Path
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import handoff as h  # noqa: E402
import run_geyser as g  # noqa: E402
from geyser_source import Source, lines  # noqa: E402

MANIFEST, FILES = g.load()
RUN = {name: list(lines(FILES[f"{name}.jsonl"].splitlines(keepends=True))) for name in g.RUNS}
FEW = 600                                       # lines of the first run: genesis and a few slots with transactions


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="crust-geyser-test-"))
        self.addCleanup(shutil.rmtree, self.tmp)

    def play(self, some, folder="a", handoff=None, **options):
        if handoff is None:
            handoff = h.Handoff(self.tmp / folder)
            self.addCleanup(handoff.close)
        source = Source(handoff, MANIFEST["genesis"], "0" * 64, **options)
        for line in copy.deepcopy(some):
            source.take(line)
        return handoff

    def refuses(self, why, some, folder, **more):
        with self.assertRaisesRegex(h.Refused, why):
            self.play(some, folder, **more)


class Lines(Case):
    def test_receipt(self):
        out = g.run(self.tmp)
        self.assertEqual(json.dumps(out, indent=1, sort_keys=True) + "\n", (HERE / "geyser-receipt.json").read_text())

    def test_no_lost_line_goes_unseen(self):
        """Each line of one kind left out alone. Writes that nothing counts are found by the bank hash."""
        run = RUN["first"][:FEW]
        whole = self.play(run, "whole")
        signatures = {line["signature"]: len(g.parse(g.base64.b64decode(line["wire"])).signatures) for line in run if line["e"] == "transaction"}
        want, last = g.bank_hashes(whole, signatures, bytes(32)), whole.envelope()
        dice, found = random.Random(1), {}
        newest = max(whole.state.rooted)
        for kind in ("write", "transaction", "block", "status"):
            at = [n for n, line in enumerate(run) if line["e"] == kind and line["slot"] <= newest]
            for n in dice.sample(at, min(len(at), 7)):
                handoff = h.Handoff(self.tmp / f"{kind}{n}")
                try:
                    self.play(run[:n] + run[n + 1:], handoff=handoff)
                except h.Refused:
                    seen = "refused"
                else:
                    if handoff.envelope()["assets"] == last["assets"] and handoff.envelope()["chain"] == last["chain"]:
                        seen = "nothing missing"
                        self.assertEqual(kind, "status")
                    elif not handoff.envelope()["coverage"]["complete_for_its_scope"] or handoff.envelope()["slot"] < last["slot"]:
                        seen = "gap or behind"
                    else:
                        self.assertNotEqual(g.bank_hashes(handoff, signatures, bytes(32)), want)
                        seen = "another bank hash"
                found.setdefault(kind, set()).add(seen)
                handoff.close()
        self.assertEqual(found["write"] - {"refused"}, {"another bank hash"})
        self.assertEqual(found["transaction"], {"refused"})
        self.assertLessEqual(found["block"], {"refused", "gap or behind"})

    def test_what_is_refused(self):
        run = RUN["first"][:FEW]
        block = next(n for n, line in enumerate(run) if line["e"] == "block" and line["transactions"])
        slot = run[block]["slot"]
        write = max(n for n in range(block) if run[n]["e"] == "write")
        tx = max(n for n in range(block) if run[n]["e"] == "transaction")
        self.refuses("goes on after its block", run[:write] + run[write + 1:block + 1] + [run[write]], "late")
        self.refuses("transactions and", run[:block] + [{**run[tx], "index": 1}] + run[block:], "two")
        self.refuses("another signature", run[:tx] + [{**run[tx], "signature": "1" * 88}] + run[tx + 1:block + 1], "name")
        self.refuses("of another version", run[:5] + [{"e": "unknown", "what": "account of another version", "slot": 0}], "unknown")
        self.refuses("begins with its session", run[1:5], "headless")
        self.refuses("neither a snapshot nor", [run[0], *(line for line in run[1:] if line.get("slot") != 0)], "nothing")
        self.assertGreater(slot, 0)
        third = RUN["third"]
        self.refuses("did not come to their end", [line for line in third if line["e"] != "started"], "unfinished", replayed_slots=True)
        self.refuses("without naming their blocks", third, "replayed")
        end = next(n for n, line in enumerate(third) if line["e"] == "started")
        self.refuses("after its end", third[:end + 1] + third[1:2], "again")

    def test_a_restart_with_other_accounts(self):
        """The second run begins at genesis again and has to come to the same accounts as the index."""
        before = self.play(RUN["first"])
        before.close()
        second = RUN["second"]
        at = max(n for n, line in enumerate(second) if line["e"] == "write" and line["slot"] <= 25)      # nothing writes over it
        for name, some in (("bytes", second[:at] + [{**second[at], "lamports": second[at]["lamports"] + 1}] + second[at + 1:]),
                           ("missing", [line for line in second if not (line["e"] == "write" and line["pubkey"] == second[1]["pubkey"])])):
            shutil.copytree(self.tmp / "a", self.tmp / name)
            self.refuses("after the restart the node has another", some, name)
        ledger = {line["slot"]: line for line in second if line["e"] == "block"}
        first = min(ledger)
        other = [line if line is not ledger[first] else {**line, "previous_blockhash": ledger[first]["blockhash"]} for line in second]
        shutil.copytree(self.tmp / "a", self.tmp / "fork")
        self.refuses("another fork", other, "fork")

    def test_a_run_that_was_not_seen(self):
        """The third run goes on where the second ended. An index without the second has a gap, for good."""
        self.play(RUN["first"]).close()
        handoff = self.play(RUN["third"])
        self.assertFalse(handoff.envelope()["coverage"]["complete_for_its_scope"])
        self.assertEqual([(gap["from_slot"], gap["to_slot"]) for gap in handoff.state.gaps], [(26, 136)])

    def test_forks(self):
        """Two children of one slot. The node roots a later slot only; what is before it on its fork is rooted, and the other child is not."""
        run = RUN["first"][:FEW]
        rooted = [n for n, line in enumerate(run) if line["e"] == "status" and line["status"] == "rooted"]
        slots = [run[n]["slot"] for n in rooted if run[n]["slot"]]
        a, b, c = slots[-3:]
        without = [line for n, line in enumerate(run[:rooted[-1] + 1]) if line.get("slot", 0) <= c and not (n in rooted and line["slot"] in (a, b))]
        want = self.play(run, "want").envelope()
        got = self.play(without, "later").envelope()
        self.assertEqual((want["assets"], want["chain"], want["slot"]), (got["assets"], got["chain"], c))

        # Slot b on another bank that is a second child of slot a's parent, and dies or loses
        at = next(n for n, line in enumerate(without) if line["e"] == "block" and line["slot"] == c)
        ghost = {**next(line for line in run if line["e"] == "block" and line["slot"] == a), "slot": c + 1, "bank": 999, "transactions": 0}
        ghost["blockhash"] = MANIFEST["genesis"]
        lost = {**next(line for line in run if line["e"] == "write" and line["slot"] == a), "slot": c + 1, "bank": 999, "lamports": 1}
        dead = {"e": "status", "slot": c + 1, "parent": a - 1, "status": "dead", "bank": 999}
        handoff = self.play(without[:at] + [lost, ghost, dead] + without[at:], "dead")
        self.assertEqual(handoff.envelope()["assets"], want["assets"])
        self.assertEqual(handoff.state.abandoned, {c + 1: MANIFEST["genesis"]})
        handoff = self.play([*without, lost, ghost, {**dead, "status": "rooted"}][:-1], "open")
        self.assertEqual(handoff.envelope()["assets"], want["assets"])
        with self.assertRaisesRegex(h.Refused, "another fork"):
            handoff.accept({"kind": "status", "slot": c + 1, "blockhash": ghost["blockhash"], "status": "rooted"})

    def test_a_killed_process(self):
        """SIGKILL while it indexes the first run, then the same file again."""
        path = self.tmp / "first.jsonl"
        path.write_bytes(FILES["first.jsonl"])
        command = [sys.executable, "-B", str(HERE / "geyser_source.py"), str(path), "--genesis", MANIFEST["genesis"], "--folder"]
        subprocess.run([*command, str(self.tmp / "whole")], check=True, stdout=subprocess.DEVNULL)
        whole = h.Handoff(self.tmp / "whole")
        self.addCleanup(whole.close)
        killed = 0
        for seed in range(6):
            dice, folder = random.Random(seed), self.tmp / f"kill{seed}"
            child = subprocess.Popen([*command, str(folder)], stdout=subprocess.PIPE)
            try:
                if seed:
                    for _ in range(dice.randrange(1, 20)):
                        child.stdout.readline()
                    child.wait(dice.random() * 0.03)
                else:                               # while it takes the genesis accounts
                    while not (folder / "source.jsonl").exists() or (folder / "source.jsonl").stat().st_size < 100_000:
                        self.assertIsNone(child.poll())
            except subprocess.TimeoutExpired:
                pass
            child.send_signal(signal.SIGKILL)
            killed += child.wait() == -signal.SIGKILL
            child.stdout.close()
            subprocess.run([*command, str(folder)], check=True, stdout=subprocess.DEVNULL)
            again = h.Handoff(folder)
            self.assertEqual(again.envelopes, whole.envelopes, seed)
            again.close()
        self.assertGreater(killed, 4)


if __name__ == "__main__":
    unittest.main()
