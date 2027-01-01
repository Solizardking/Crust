import copy
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

import look
import lookup

HERE = Path(__file__).resolve().parent
RAW = (HERE / "recording.json").read_bytes()


def lean(lists):
    """The answers of Holders.say itself."""
    with tempfile.TemporaryDirectory() as folder:
        for name in ("Holders.lean", "Replay.lean"):
            shutil.copy(HERE / name, folder)
        subprocess.run(["lean", "-DwarningAsError=true", "-o", "Holders.olean", "Holders.lean"], cwd=folder, check=True, capture_output=True, timeout=100)
        lines = "\n".join(" ".join(map(str, [supply, *(n for pair in found for n in pair)])) for supply, found in lists)
        done = subprocess.run(["sh", "-c", "LEAN_PATH=. lean --run Replay.lean"], cwd=folder, input=lines, capture_output=True, text=True, timeout=100, check=True)
    return done.stdout.splitlines()


def base64_of(data):
    return look.base64.b64encode(bytes(data)).decode()


class Look(unittest.TestCase):
    def setUp(self):
        self.recording = json.loads(RAW)
        self.token = self.recording["tokens"][0]

    def verdict(self):
        return look.holders(self.token)[0]

    def test_the_receipt_is_what_the_recording_says(self):
        self.assertEqual(look.check(RAW), json.loads((HERE / "receipt.json").read_text()))

    def test_everybody_here_and_then_one_is_missing(self):
        self.assertEqual(self.verdict()["verdict"], "everybody")
        gone = max(self.token["holders"]["accounts"], key=lambda a: int.from_bytes(look.base64.b64decode(a[2])[64:72], "little"))
        self.token["holders"]["accounts"].remove(gone)
        had = int.from_bytes(look.base64.b64decode(gone[2])[64:72], "little")
        self.assertGreater(had, 0)
        self.assertEqual(self.verdict()["verdict"], f"at most {had}")

    def test_twice_or_too_much(self):
        accounts = self.token["holders"]["accounts"]
        accounts.append(accounts[0])
        self.assertEqual(self.verdict()["verdict"], "unknown")
        data = bytearray(look.base64.b64decode(accounts.pop()[2]))
        data[70] = 1
        accounts[0][2] = base64_of(data)
        self.assertEqual(self.verdict()["verdict"], "impossible")

    def test_what_cannot_be_known_stays_unknown(self):
        def changed_mint(t): data = bytearray(look.base64.b64decode(t["after"]["data"])); data[36] ^= 1; t["after"]["data"] = base64_of(data)
        def older(t): t["after"]["slot"] = t["before"]["slot"] - 1
        def other_program(t): t["before"]["owner"] = t["after"]["owner"] = look.TOKEN_2022
        def wrapped(t): t["mint"] = look.WRAPPED_SOL
        def other_mint(t): data = bytearray(look.base64.b64decode(t["holders"]["accounts"][0][2])); data[0] ^= 1; t["holders"]["accounts"][0][2] = base64_of(data)
        def not_a_mint(t): t["before"]["data"] = t["after"]["data"] = base64_of(b"\0" * 81)
        for change in (changed_mint, older, other_program, wrapped, other_mint, not_a_mint):
            self.token = copy.deepcopy(json.loads(RAW)["tokens"][0])
            change(self.token)
            self.assertEqual(self.verdict()["verdict"], "unknown", change.__name__)

    def test_a_changed_transaction_is_refused(self):
        row = self.recording["block"]["transactions"][0]["transaction"]
        data = bytearray(look.base64.b64decode(row[0]))
        data[5] ^= 1
        row[0] = base64_of(data)
        got = look.check(json.dumps(self.recording).encode())["rows"][len(self.recording["tokens"])]
        self.assertEqual((got["status"], got["signatures_invalid"]), ("refused", 1))

    def test_nothing_is_ever_called_final(self):
        receipt = look.check(RAW)
        self.assertFalse(receipt["final"])
        self.assertLessEqual({r["status"] for r in receipt["rows"]}, set(receipt["status_words"]))
        for words in (json.dumps(receipt), look.screen(receipt)):
            self.assertNotRegex(words.lower(), r"verified|trustless|guarantee|is final\b")
        self.recording["commitment"] = "final, I promise"
        self.assertFalse(look.check(json.dumps(self.recording).encode())["final"])

    def test_another_network_is_refused(self):
        self.recording["genesis"] = look.GENESIS[look.MAINNET]
        self.assertRaises(SystemExit, look.check, json.dumps(self.recording).encode())

    def test_every_field_that_differs_is_noticed(self):
        address, owner, data = self.token["holders"]["accounts"][0]
        fields = look.classify_account(address, owner, look.base64.b64decode(data), False)[1]
        info = {"mint": fields["mint"], "owner": fields["owner"], "state": fields["state"], "isNative": False, "tokenAmount": {"amount": str(fields["public_amount"])}}
        self.assertEqual(look.differences(fields, {"type": "account", "info": info}), [])
        for key, wrong, name in (("mint", "x", "mint"), ("owner", "x", "owner"), ("state", "frozen", "state"), ("isNative", True, "is_native"), ("tokenAmount", {"amount": "7"}, "public_amount"), ("delegate", "x", "delegate"),
                                 ("delegatedAmount", {"amount": "1"}, "delegated_amount"), ("closeAuthority", "x", "close_authority"), ("extensions", [{"extension": "immutableOwner"}], "extensions")):
            self.assertEqual(look.differences(fields, {"type": "account", "info": {**info, key: wrong}}), [name])
        self.assertEqual(look.differences(fields, {"type": "mint", "info": info}), ["type"])


class Compared(unittest.TestCase):
    def test_the_totals_on_the_page(self):
        page = (HERE / "README.md").read_text()
        for name in ("mainnet", "devnet"):
            got = json.loads((HERE / f"compare-{name}.json").read_text())
            kinds = {k: n for k, n in got["compared"].items() if k.startswith("Token")}
            self.assertLessEqual(set(kinds), {"Token account", "Token mint", "Token-2022 account", "Token-2022 mint"})       # a difference would have a name of its own
            self.assertIn(f"| {name.capitalize()} | {sum(kinds.values()):,} | 0 |", page)
            self.assertEqual(sum(got["compared"].values()), got["asked"])


class Lookup(unittest.TestCase):
    """One asset and the transaction that made it, against the receipt of another day."""
    def setUp(self):
        self.raw, self.known = (HERE / "lookup.json").read_bytes(), lookup.KNOWN.read_bytes()
        self.taken = json.loads(self.raw)

    def words(self, taken):
        got = lookup.check(json.dumps(taken).encode(), self.known)
        self.assertFalse(got["final"])
        return [r["status"] for r in got["rows"]]

    def test_both_are_what_the_receipt_says(self):
        self.assertEqual(lookup.check(self.raw, self.known), json.loads((HERE / "lookup-receipt.json").read_text()))
        self.assertEqual(self.words(self.taken), ["recomputed", "recomputed", "observed", "unsupported"])

    def test_a_changed_answer_is_refused_and_a_missing_one_is_not_a_no(self):
        flipped = lambda text: base64_of(bytes([*look.base64.b64decode(text)[:-1], look.base64.b64decode(text)[-1] ^ 1]))
        self.taken["asset"]["account"]["data"] = flipped(self.taken["asset"]["account"]["data"])
        self.taken["transaction"]["bytes"] = flipped(self.taken["transaction"]["bytes"])
        self.assertEqual(self.words(self.taken), ["refused", "refused", "observed", "unsupported"])
        self.taken["asset"]["account"] = self.taken["transaction"] = None
        self.assertEqual(self.words(self.taken), ["unsupported"] * 3)
        self.taken["genesis"] = look.GENESIS[look.MAINNET]
        self.assertRaises(SystemExit, self.words, self.taken)


class Proof(unittest.TestCase):
    def test_the_same_verdicts_as_lean(self):
        rng, lists = random.Random(1), [look.holders(t)[1] for t in json.loads(RAW)["tokens"]]
        for _ in range(4000):
            found = [(rng.randrange(1, 12), rng.choice((0, 1, rng.randrange(2**20), rng.randrange(2**64)))) for _ in range(rng.randrange(7))]
            lists.append((max(0, sum(a for _, a in found) + rng.choice((0, 0, 1, -1, rng.randrange(2**40), -rng.randrange(2**40)))), found))
        mine = [look.say(*one) for one in lists]
        self.assertEqual(mine, lean(lists))
        self.assertEqual({m.split(" ")[0] for m in mine}, {"everybody", "at", "impossible", "unknown"})

    def test_only_the_usual_axioms(self):
        done = subprocess.run(["lean", "-DwarningAsError=true", "Holders.lean"], cwd=HERE, capture_output=True, text=True, timeout=100, check=True)
        used = {a.strip() for line in done.stdout.splitlines() for a in line.split("[")[1].rstrip("]").split(",")}
        self.assertEqual((len(done.stdout.splitlines()), used), (5, {"propext", "Classical.choice", "Quot.sound"}))


if __name__ == "__main__":
    unittest.main()
