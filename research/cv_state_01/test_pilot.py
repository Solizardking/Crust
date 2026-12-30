"""The saved capture, the import, and what must be refused. No Agave and no network.

    PYTHONPATH=.:sdk/python python -B -m unittest research.cv_state_01.test_pilot
"""
import base64
import copy
from dataclasses import replace
import functools
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import tarfile
import tempfile
import unittest
from unittest import mock

import zstandard

from crust_sdk.app import address
from research.cv14.m1.bank import ABSENT, Account, Config
from research.cv17 import message
from research.cv_state_01 import capture, corpus, pilot, snapshot, state

HERE = Path(__file__).resolve().parent
EVIDENCE = pilot.Evidence()
RECEIPT = json.loads((HERE / "receipt.json").read_text())
NAME = EVIDENCE.manifest["snapshots"]["before"].split("/")[-1]


@functools.cache
def archive():
    return EVIDENCE.raw(EVIDENCE.manifest["snapshots"]["before"])


@functools.cache
def files():
    return snapshot._files(archive())


@functools.cache
def before():
    return EVIDENCE.snapshot("before")


@functools.cache
def events():
    return EVIDENCE.events()


@functools.cache
def lines():
    return list(pilot.execute(EVIDENCE.start(), events()))


def pack(parts, kind=tarfile.REGTYPE):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as tar:
        for name, data in parts:
            info = tarfile.TarInfo(name)
            info.size, info.type = len(data) if kind == tarfile.REGTYPE else 0, kind
            tar.addfile(info, io.BytesIO(data))
    return zstandard.ZstdCompressor().compress(out.getvalue())


class Snapshots(unittest.TestCase):
    def refused(self, raw, name=NAME, why=""):
        with self.assertRaisesRegex(snapshot.Refused, why):
            snapshot.read(raw, name)

    def test_packing_the_same_files_again_gives_the_same_state(self):
        self.assertEqual(snapshot.read(pack(files().items()), NAME), before())

    def test_every_field_of_an_account_counts(self):
        store = next(n for n in files() if n.startswith("accounts/0."))
        for place in (48, 64, 96, 136):                 # lamports, owner, executable, data of the first account
            changed = bytearray(files()[store])
            changed[place] ^= 1
            with self.subTest(place=place):
                self.refused(pack({**files(), store: bytes(changed)}.items()), why="not the ones that the bank was hashed with")
        changed = bytearray(files()[store])
        changed[16] ^= 1                                # its address
        self.refused(pack({**files(), store: bytes(changed)}.items()), why="not the ones")

    def test_a_missing_account_file_is_noticed(self):
        for name in [n for n in files() if n.startswith("accounts/")]:
            with self.subTest(name=name):
                self.refused(pack((n, d) for n, d in files().items() if n != name), why="not the ones")

    def test_the_bank_file(self):
        body = f"snapshots/{before().slot}/{before().slot}"
        raw, r = files()[body], before()
        for what, value in (("bank hash", r.bank_hash), ("parent hash", r.context["parent_bank_hash"])):
            at = raw.index(state.address_bytes(value))
            with self.subTest(what=what):
                self.refused(pack({**files(), body: raw[:at] + bytes([raw[at] ^ 1]) + raw[at + 1:]}.items()), why="bank hash does not follow")
        at = raw.index(struct.pack("<Q", r.context["capitalization"]))
        self.refused(pack({**files(), body: raw[:at] + bytes([raw[at] ^ 1]) + raw[at + 1:]}.items()), why="capitalization")
        for size in (0, 8, 100, len(raw) - 1):
            with self.subTest(size=size):
                self.refused(pack({**files(), body: raw[:size]}.items()))

    def test_the_name_must_fit(self):
        self.refused(archive(), NAME.replace("snapshot-", "incremental-snapshot-"), "not the name")
        self.refused(archive(), NAME.replace(f"-{before().slot}-", f"-{before().slot + 1}-"), "other files")
        self.refused(archive(), f"snapshot-{before().slot}-{address(bytes(range(32)))}.tar.zst", "another accounts hash")

    def test_wrong_archives(self):
        self.refused(archive()[:-1000])
        self.refused(archive()[1:])
        self.refused(b"")
        self.refused(pack({**files(), "version": b"1.3.0"}.items()), why="version")
        self.refused(pack([*files().items(), ("../outside", b"x")]), why="other files")
        self.refused(pack([*files().items(), ("accounts/0.9", b"")]), why="unexpected account file")
        self.refused(pack([*files().items(), ("version", b"1.2.0")]), why="unexpected part")
        self.refused(pack([("accounts/link", b"")], tarfile.SYMTYPE), why="unexpected part")
        with mock.patch.object(snapshot, "LARGEST", 1000):
            self.refused(archive(), why="unexpected part")


class Import(unittest.TestCase):
    def scope(self, **changes):
        return {**EVIDENCE.manifest["scope"], **changes}

    def test_the_bank_starts_with_the_accounts_of_the_snapshot(self):
        run, (accounts, files, absent, _) = EVIDENCE.start(), corpus.build()
        self.assertEqual(run.bank.accounts, accounts)
        self.assertEqual(run.bank.files, files)
        self.assertEqual(run.bank.config, Config(5000, corpus.RENT))
        self.assertTrue(all(run.bank.get(k) == ABSENT for k in absent))

    def test_what_the_snapshot_does_not_say_is_not_made_up(self):
        some, wallet, program = address(bytes([9]) * 32), corpus.at("a"), corpus.program("bin")
        for changes, why in (({"accounts": [some]}, "not in the snapshot"), ({"absent": [wallet]}, "exists already"), ({"programs": [wallet]}, "not a program"), ({"programs": [some]}, "not a program"),
                             ({"accounts": [program]}, "is a program"), ({"programs": [corpus.MEMO]}, "not a program")):
            with self.subTest(why=why, changes=changes), self.assertRaisesRegex(state.NotImported, why):
                state.Run(before(), self.scope(**changes))

    def test_a_program_that_someone_can_change_is_refused(self):
        key = corpus.program("bin")
        place = address(before().accounts[key].data[4:])
        held = before().accounts[place]
        for data in (held.data[:13] + bytes([7]) + held.data[14:], struct.pack("<IQ", 3, before().slot) + held.data[12:], b"\2" + held.data[1:]):
            changed = replace(before(), accounts={**before().accounts, place: replace(held, data=data)})
            with self.assertRaises(state.NotImported):
                state.program_file(changed, key)

    def test_the_files_are_the_ones_in_the_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "evidence"
            shutil.copytree(pilot.EVIDENCE, copied)
            for name in EVIDENCE.manifest["files_sha256"]:
                raw = (copied / name).read_bytes()
                (copied / name).write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
                with self.subTest(name=name), self.assertRaises(pilot.Changed):
                    pilot.Evidence(copied).raw(name)
        saved = {str(p.relative_to(pilot.EVIDENCE)) for p in pilot.EVIDENCE.rglob("*") if p.is_file()}
        self.assertEqual(saved, {*EVIDENCE.manifest["files_sha256"], "manifest.json"})


class Execution(unittest.TestCase):
    def test_it_needs_no_answer_from_agave(self):
        """The results are the same in a folder without Agave's answers and without its state after the blocks."""
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "evidence"
            shutil.copytree(pilot.EVIDENCE, copied, ignore=shutil.ignore_patterns("agave.json", "after", "*.log"))
            alone = pilot.Evidence(copied)
            self.assertEqual(list(pilot.execute(alone.start(), alone.events())), lines())

    def test_the_blocks_hold_the_corpus(self):
        """Apart from the blockhash and the signatures, each transaction is the one that corpus.py makes."""
        plain = lambda raw: (lambda tx: (tx.version, tx.signers, tx.keys, tx.instructions))(message.parse(raw))
        wanted = sorted(repr(plain(capture.sign(step, capture.Hash.default()))) for step in corpus.build()[3])
        self.assertEqual(sorted(repr(plain(base64.b64decode(e["transaction"]))) for e in events() if "transaction" in e), wanted)

    def test_a_difference_would_show(self):
        """The comparison is not blind: other answers, or another rule in the bank, give differences."""
        answers = json.loads(EVIDENCE.raw("agave.json"))
        row = next(a for a in answers["answers"] if a["title"] == "bin: move")
        changes = [lambda r: r["answer"].update(units=r["answer"]["units"] + 1), lambda r: r["answer"].update(fee=5001), lambda r: r["answer"].update(status="failed", error="InstructionError(0, Custom(1))"),
                   lambda r: r["lamports"].update({corpus.at("bin 1"): 1})]
        changes += [lambda r, k=k, v=v: r["after"][corpus.at("bin 1")].update({k: v}) for k, v in (("lamports", 1), ("owner", corpus.MEMO), ("data", "00"), ("executable", True))]
        for n, change in enumerate(changes):
            other = copy.deepcopy(answers)
            change(next(a for a in other["answers"] if a["title"] == row["title"]))
            with self.subTest(n=n), mock.patch.object(pilot.Evidence, "raw", lambda self, name, real=pilot.Evidence.raw: json.dumps(other) if name == "agave.json" else real(self, name)):
                found = pilot.compare(EVIDENCE)[2]
                self.assertEqual((found["different"], found["differences"][0]["title"]), (1, row["title"]))
        with mock.patch.object(state, "config", lambda _: Config(5001, corpus.RENT)):
            self.assertGreater(pilot.compare(EVIDENCE)[2]["different"], 100)
        with mock.patch.object(state.Bank, "_rent_ok", lambda *_: True):
            self.assertGreater(pilot.compare(EVIDENCE)[2]["different"], 0)
        with mock.patch.object(state, "config", lambda _: Config(5000, corpus.RENT + 1)), self.assertRaisesRegex(state.NotImported, "looks different"):
            EVIDENCE.start()            # the rent of the program accounts shows it before anything runs

    def test_after_an_unsupported_transaction_its_accounts_are_unknown(self):
        run, found = EVIDENCE.start(), []
        for event in events():
            outcome, held = None, run.bank.digest()
            outcome = run.apply(event)
            if outcome and outcome["status"] in ("unsupported", "blocked"):
                self.assertEqual(run.bank.digest(), held)
                found.append(outcome["status"])
        self.assertEqual(found, ["unsupported"] * 5 + ["blocked"])
        self.assertTrue({corpus.at("budget"), corpus.at("after budget"), corpus.at("lone")} <= run.stale)
        self.assertNotIn(corpus.at("payer"), run.stale)

    def test_a_program_cannot_change_unnoticed(self):
        run = EVIDENCE.start()
        place = address(before().accounts[corpus.program("bin")].data[4:])
        step = corpus.Step("", "payer", (corpus.Instruction(state.UPGRADEABLE, (corpus.meta(place),), b""),))
        with self.assertRaisesRegex(ValueError, "could change a program"):
            run.transaction(capture.sign(step, capture.Hash.from_string(run.hashes[-1])))

    def test_signatures_and_blocks(self):
        run, first = EVIDENCE.start(), events()[0]
        raw = bytearray(base64.b64decode(next(e for e in events() if "transaction" in e)["transaction"]))
        raw[1] ^= 1
        with self.assertRaisesRegex(ValueError, "signature"):
            run.transaction(bytes(raw))
        with self.assertRaises(message.Unreadable):
            run.transaction(bytes(raw[:-1]))
        for event in ({**first, "slot": first["slot"] + 1}, {**first, "blockhash": run.hashes[0]}):
            with self.assertRaisesRegex(ValueError, "does not follow"):
                run.apply(event)

    def test_an_old_blockhash_is_refused(self):
        run = EVIDENCE.start()
        pay = lambda h: run.transaction(capture.sign(corpus.Step("", "payer", (corpus.pay(corpus.at("payer"), corpus.at("b"), 7),)), capture.Hash.from_string(h)))
        old = run.hashes[-1]
        self.assertEqual((pay(old)["status"], pay(old)["error"]), ("processed", "AlreadyProcessed"))
        for n in range(151):
            self.assertEqual(old in run.hashes, True)
            run.apply({"slot": run.slot + 1, "blockhash": address(hashlib.sha256(bytes([n])).digest())})
        self.assertEqual((pay(old)["error"], len(run.hashes), run.seen), ("BlockhashNotFound", 151, {}))


class Checkpoints(unittest.TestCase):
    def test_continue_after_every_event(self):
        run, found = EVIDENCE.start(), []
        for event in events():
            run = state.Run.load(json.loads(json.dumps(run.save())), run.source)
            found.append(pilot.line(run, run.apply(event)))
        self.assertEqual(found, lines())

    def test_a_changed_checkpoint_is_refused(self):
        run = EVIDENCE.start()
        list(pilot.execute(run, events(), 200))
        good = run.save()
        self.assertEqual(state.Run.load(good).digest(), run.digest())
        wallet = corpus.at("a")
        changes = {"slot": lambda s: s.update(slot=s["slot"] + 1), "done": lambda s: s.update(done=s["done"] - 1), "hashes": lambda s: s["hashes"].pop(0), "seen": lambda s: s["seen"].popitem(),
                   "stale": lambda s: s["stale"].pop(), "scope": lambda s: s["scope"].pop(), "source": lambda s: s.update(source="0" * 64), "schema": lambda s: s.update(schema="other"),
                   "lamports": lambda s: s["bank"]["accounts"][wallet].update(lamports="1"), "an account": lambda s: s["bank"]["accounts"].pop(wallet),
                   "a program": lambda s: s["bank"]["programs"].popitem(), "digest": lambda s: s.update(state_sha256="0" * 64)}
        for what, change in changes.items():
            bad = copy.deepcopy(good)
            change(bad)
            with self.subTest(what=what), self.assertRaises(ValueError):
                state.Run.load(bad)
        with self.assertRaisesRegex(ValueError, "another starting state"):
            state.Run.load(good, "0" * 64)


class Receipt(unittest.TestCase):
    def test_the_receipt_is_what_the_pilot_gives(self):
        with tempfile.TemporaryDirectory() as tmp:
            again = json.loads(json.dumps(pilot.receipt(output=Path(tmp) / "out")))
            self.assertEqual((Path(tmp) / "out").read_bytes(), (HERE / "crust-output.jsonl").read_bytes())
        self.assertEqual(again, RECEIPT)

    def test_what_the_receipt_says(self):
        found = RECEIPT["execution"]
        self.assertEqual(found["transactions"], sum(found[k] for k in ("same", "different", "unsupported", "blocked")))
        self.assertEqual(found["different"], len(found["differences"]))
        self.assertEqual(found["unsupported"] + found["blocked"], len(found["not_run_by_crust"]))
        self.assertTrue(all(h["same_in_the_log_of_the_node"] for h in RECEIPT["snapshot"]["hashes"]))
        self.assertFalse(any(RECEIPT["claims"].values()))
        self.assertEqual(EVIDENCE.manifest["chain"]["vote_transactions_in_blocks"], 0)


if __name__ == "__main__":
    unittest.main()
