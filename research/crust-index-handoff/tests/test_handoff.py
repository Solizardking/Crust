"""The shared journal: what it refuses, forks, gaps, crashes at every step, and answers that hold only under their own envelope.

    PYTHONPATH=.:sdk/python python -B -m unittest discover -s research/crust-index-handoff/tests -v

The chains here are made up, and say so in their names. The real captures are in run_captures.py; one test below runs them too.
"""
import copy
import hashlib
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
import run_captures  # noqa: E402
import sources  # noqa: E402
from crust_das.rpc_server import DasRpcHandler  # noqa: E402
from crust_das.schema import base58_encode  # noqa: E402
from crust_das.sdk_client import CrustDasClient  # noqa: E402

REAL = json.loads(sources.TOKENS.read_text())
NAMED = REAL["accounts"]


def name(text, size=32):
    out = b""
    while len(out) < size:
        out += hashlib.sha256(f"made up {text} {len(out)}".encode()).digest()
    return base58_encode(out[:size])


def account(kind, version, step=None, key=None, lamports=5, **more):
    """An account with the bytes of a real step of the token fixture, or a plain one."""
    if step:
        e = next(e for e in REAL["events"] if e["step"] == step)
        row = {k: e[k] for k in ("pubkey", "owner", "lamports", "executable", "rent_epoch", "data_b64")}
    else:
        row = {"pubkey": key, "owner": "1" * 32, "lamports": lamports, "executable": False, "rent_epoch": 0, "data_b64": ""}
    return {"kind": kind, **row, "write_version": version, **more}


def session(session_id="made-up-1", scope=None, **more):
    return {"kind": "session", "schema": h.JOURNAL_SCHEMA, "genesis": name("genesis"), "session_id": session_id, "commitment": "rooted-local",
            "source_sha256": hashlib.sha256(b"made up").hexdigest(), "scope": scope, **more}


def start(accounts, slot=10):
    count, digest = h.startup_digest(accounts)
    return [*accounts, {"kind": "startup_complete", "slot": slot, "blockhash": name(slot), "accounts": count, "accounts_sha256": digest}]


def block(slot, parent, writes=0, fork="", parent_fork="", transactions=("",)):
    return {"kind": "block", "slot": slot, "blockhash": name(f"{slot}{fork}"), "parent_slot": parent, "previous_blockhash": name(f"{parent}{parent_fork}"),
            "writes": writes, "transactions": [transaction(slot, fork + t) for t in transactions]}


def transaction(slot, tag=""):
    return {"signature": name(f"tx {slot}{tag}", 64), "wire_sha256": hashlib.sha256(f"{slot}{tag}".encode()).hexdigest(), "version": "legacy", "program_ids": []}


def status(slot, what="rooted", fork=""):
    return {"kind": "status", "slot": slot, "blockhash": name(f"{slot}{fork}"), "status": what}


def chain():
    """Real token bytes on a made-up chain: a mint and two accounts, a transfer, a fork that loses, a skipped slot, a closed account."""
    steps = [account("startup_account", 0, "legacy_mint_1000_5_mint"), account("startup_account", 1, "legacy_mint_1000_5_acct_a")]
    return [session(), *start(steps),
            account("write", 2, "legacy_create_acct_b", slot=11, transaction=name("tx 11", 64)), block(11, 10, 1), status(11),
            account("write", 3, "legacy_transfer_acct_a", slot=12, transaction=name("tx 12", 64)),
            account("write", 4, "legacy_transfer_acct_b", slot=12, transaction=name("tx 12", 64)), block(12, 11, 2),
            account("write", 5, "legacy_freeze_acct_b", slot=13, transaction=None), block(13, 11, 1), status(12),        # 13 is another child of 11
            account("write", 6, "legacy_delegate_acct_a", slot=15, transaction=name("tx 15", 64)), block(15, 12, 1), status(15),     # 14 had no block
            account("write", 7, "legacy_return_acct_a", slot=16, transaction=None), account("write", 8, "legacy_close_acct_b_tombstone", slot=16, transaction=None),
            block(16, 15, 2), status(16)]


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="crust-index-test-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.opened = []

    def open(self, folder="a"):
        handoff = h.Handoff(self.tmp / folder)
        self.addCleanup(handoff.close)
        return handoff

    def play(self, records, folder="a"):
        handoff = self.open(folder)
        for record in records:
            handoff.accept(record)
        return handoff

    def refuses(self, handoff, record, why=""):
        before = (handoff.tip, handoff.records, copy.deepcopy(handoff.state), len(handoff.envelopes), handoff.path.read_bytes() if handoff.path.exists() else b"")
        with self.assertRaisesRegex(h.Refused, why):
            handoff.accept(record)
        self.assertEqual(before, (handoff.tip, handoff.records, handoff.state, len(handoff.envelopes), handoff.path.read_bytes() if handoff.path.exists() else b""))


class Journal(Case):
    def test_a_chain_with_a_fork_and_a_skipped_slot_is_complete(self):
        handoff = self.play(chain())
        e = handoff.envelope()
        self.assertEqual((e["slot"], e["coverage"]["gaps"], e["chain"]["blocks"], e["claims"]["parents_verified"]), (16, [], 4, True))
        self.assertEqual(handoff.state.abandoned, {13: name("13")})
        self.assertIsNone(handoff.assets.get_account_row(NAMED["legacy_acct_b"])["decoded"])
        self.assertTrue(handoff.assets.get_account_row(NAMED["legacy_acct_b"])["is_tombstone"])
        self.assertEqual([x["slot"] for x in handoff.envelopes], [10, 11, 12, 15, 16])
        self.assertEqual([x["previous"] for x in handoff.envelopes], [None, *[x["checkpoint_id"] for x in handoff.envelopes[:-1]]])

    def test_the_writes_of_a_losing_fork_never_reach_the_index(self):
        handoff = self.play(chain())
        frozen = next(e for e in REAL["events"] if e["step"] == "legacy_freeze_acct_b")["data_b64"]
        self.assertNotIn(frozen, handoff.assets.event_log.path.read_text())
        self.refuses(handoff, status(13), "already decided")

    def test_the_same_record_again_changes_nothing(self):
        handoff = self.play(chain())
        size, last = handoff.path.stat().st_size, handoff.envelope()
        for record in chain():
            self.assertFalse(handoff.accept(record), record)            # also of slot 13, which lost
            if record.get("slot") == 13:
                self.refuses(handoff, {**record, "write_version": 99} if record["kind"] == "write" else {**record, "blockhash": name("x")}, "already decided")
        self.assertEqual((size, last), (handoff.path.stat().st_size, handoff.envelope()))

    def test_every_open_record_twice_in_a_row(self):
        handoff = self.open()
        for record in chain():
            self.assertTrue(handoff.accept(record))
            self.assertFalse(handoff.accept(record), record)
        self.assertEqual(handoff.envelope(), self.play(chain(), "b").envelope())

    def test_contradictions_are_refused(self):
        handoff = self.play(chain()[:5])            # up to the write of slot 11, its block not here yet
        write = chain()[4]
        self.refuses(handoff, {**write, "lamports": 7}, "out of order")
        self.refuses(handoff, {**write, "write_version": 1}, "out of order")
        handoff = self.play(chain()[:8], "b")
        self.refuses(handoff, {**block(11, 10, 1), "blockhash": name("other")}, "already decided")
        self.refuses(handoff, {**write, "lamports": 7}, "already decided")
        self.refuses(handoff, status(11, "abandoned"), "already decided")

    def test_a_block_with_too_few_or_foreign_writes(self):
        first = chain()[:5]
        self.assertEqual(first[-1]["kind"], "write")
        handoff = self.play(first)
        self.refuses(handoff, block(11, 10, 2), "2 writes and 1 came")
        self.refuses(handoff, block(11, 10, 0), "0 writes and 1 came")
        self.refuses(handoff, block(11, 10, 1, transactions=("other",)), "not in the block")
        self.assertTrue(handoff.accept(block(11, 10, 1)))
        self.refuses(handoff, account("write", 9, key=name("late"), slot=11, transaction=None), "after the end")

    def test_another_parent(self):
        handoff = self.play(chain()[:7])
        handoff.accept(block(12, 11, 0, parent_fork="x"))
        self.refuses(handoff, status(12), "another fork")
        handoff.accept(block(13, 10, 0))
        self.refuses(handoff, status(13), "another fork")
        handoff.accept(block(14, 12, 0))
        self.refuses(handoff, status(14), "slot 12 has to be rooted before")

    def test_the_start_is_whole_or_there_is_none(self):
        records = chain()
        handoff = self.play(records[:2])
        self.refuses(handoff, records[3], "not the ones that the source counted")      # one of the two accounts is missing
        self.refuses(handoff, records[4], "not complete yet")
        self.refuses(handoff, {**records[1], "lamports": 9}, "two states")
        handoff.accept(records[2])
        self.refuses(handoff, {**records[3], "accounts_sha256": "0" * 64}, "not the ones")
        handoff.accept(records[3])
        self.refuses(handoff, account("startup_account", 5, key=name("late")), "after the start")

    def test_a_signature_and_a_blockhash_belong_to_one_block(self):
        handoff = self.play(chain()[:7])
        handoff.accept({**block(12, 11), "transactions": [transaction(11)]})
        self.refuses(handoff, status(12), "repeats")

    def test_accounts_outside_the_scope(self):
        inside = name("inside")
        handoff = self.play([session(scope=[inside])])
        self.refuses(handoff, account("startup_account", 0, key=name("outside")), "scope")
        handoff.accept(account("startup_account", 0, key=inside))


class Gaps(Case):
    def gaps(self, handoff):
        return [(g["from_slot"], g["to_slot"]) for g in handoff.envelope()["coverage"]["gaps"]]

    def test_a_parent_that_was_never_seen(self):
        handoff = self.play([*chain()[:7], block(20, 18), status(20)])
        self.assertEqual(self.gaps(handoff), [(12, 18)])
        self.assertFalse(handoff.envelope()["coverage"]["complete_for_its_scope"])
        answer = CrustDasClient(handler=DasRpcHandler(handoff.assets)).query_verified(
            "getAsset", {"id": NAMED["legacy_mint"]}, h.asset_policy(handoff.envelope(), handoff.envelope()["checkpoint_id"], whole_chain=False))
        self.assertFalse(answer.verified)
        self.assertIn("INCOMPLETE_COVERAGE", answer.verification_reason)

    def test_a_gap_that_the_source_reports_stays(self):
        gap = {"kind": "gap", "from_slot": 12, "to_slot": 12, "reason": "made up: the queue was full"}
        handoff = self.play([*chain()[:7], gap, *chain()[7:]])
        self.assertEqual(self.gaps(handoff), [(12, 12)])
        self.assertFalse(handoff.accept(gap))

    def test_no_accounts_at_the_start(self):
        self.assertEqual(self.gaps(self.play([session(), block(11, 10), status(11)])), [(0, 10)])

    def test_a_source_without_parents_has_to_name_every_slot(self):
        def bare(slot):
            return {**block(slot, slot - 1), "parent_slot": None, "previous_blockhash": None}
        handoff = self.play([*chain()[:4], bare(11), status(11), bare(13), status(13)])
        self.assertEqual(self.gaps(handoff), [(12, 12)])
        self.assertFalse(handoff.envelope()["claims"]["parents_verified"])
        handoff.accept(bare(14))
        handoff.accept(bare(15))
        self.refuses(handoff, status(15), "slot 14 is open")

    def test_a_new_session(self):
        ran = chain()[:8]                           # 11 is rooted, and one write of 12 came
        handoff = self.play([*ran, session("made-up-2")])
        self.assertEqual(handoff.state.writes, {})
        self.refuses(handoff, session("made-up-1"), "was here before")
        self.refuses(handoff, session("made-up-3", genesis=name("another chain")), "another genesis")
        for record in chain()[7:]:
            handoff.accept(record)
        self.assertEqual(self.gaps(handoff), [])    # the parents show that nothing was missed
        self.assertEqual(handoff.envelope()["source"]["sessions"], ["made-up-1", "made-up-2"])
        self.assertEqual(handoff.envelope()["assets"]["primary_root"] == self.play(chain(), "b").envelope()["assets"]["primary_root"], False)   # rows name their session


class Crash(Case):
    def test_at_every_step(self):
        """Stop before and after each change of a file, open the folder again, send the record again and go on."""
        want = self.play(chain(), "want").envelopes

        class Stop(BaseException):
            pass

        def run(folder, stop):
            count, records = [0], chain()

            def cut(obj, method):
                real = getattr(obj, method)

                def call(*args, **more):
                    for side in (0, 1):
                        count[0] += 1
                        if count[0] == stop:
                            raise Stop
                        if side == 0:
                            out = real(*args, **more)
                    return out
                setattr(obj, method, call)

            handoff = h.Handoff(folder)
            cut(handoff, "_write")
            real_open = handoff._open

            def opened(record):
                real_open(record)
                for obj, method in ((handoff.chain, "ingest_block"), (handoff.assets, "ingest_event"), (handoff.assets, "seal_checkpoint")):
                    cut(obj, method)
            handoff._open = opened
            at = 0
            try:
                for at, record in enumerate(records):
                    handoff.accept(record)
            except Stop:
                handoff.close()
                handoff = h.Handoff(folder)
                for record in records[at:]:
                    handoff.accept(record)
                stopped = True
            else:
                stopped = False
            self.assertEqual(handoff.envelopes, want, f"stopped at {stop}")
            handoff.close()
            return stopped

        stop = 1
        while run(self.tmp / f"stop{stop}", stop):
            stop += 1
        self.assertGreater(stop, 60)

    def test_a_killed_process(self):
        """SIGKILL in the middle of whatever it does. The next one gets the folder at once, says everything again and ends up the same."""
        want = self.play(chain(), "want").envelopes
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import test_handoff as t, handoff as h\n"
                "made = h.Handoff(sys.argv[2], segment=3000)\nprint('open', flush=True)\n"
                "for record in t.chain(): made.accept(record); print('one', flush=True)\n")
        inside = 0
        for seed in range(12):
            dice, folder = random.Random(seed), self.tmp / f"kill{seed}"
            child = subprocess.Popen([sys.executable, "-B", "-c", code, str(Path(__file__).parent), str(folder)], stdout=subprocess.PIPE)
            for _ in range(dice.randrange(1, len(chain()))):
                child.stdout.readline()
            with self.assertRaises(h.Busy):
                h.Handoff(folder)
            try:
                child.wait(dice.random() * 0.02)
            except subprocess.TimeoutExpired:
                child.send_signal(signal.SIGKILL)
            inside += child.wait() == -signal.SIGKILL
            child.stdout.close()
            handoff = h.Handoff(folder, segment=3000)
            old = handoff.records
            taken = [handoff.accept(record) for record in chain()]
            self.assertEqual(sum(taken), len(chain()) - old, seed)
            self.assertEqual(handoff.envelopes, want, seed)
            handoff.close()
        self.assertGreater(inside, 5)

    def test_one_writer(self):
        handoff = self.play(chain())
        with self.assertRaises(h.Busy):
            h.Handoff(handoff.folder)
        handoff.close()
        h.Handoff(handoff.folder).close()

    def test_a_disk_that_does_not_take_it(self):
        handoff, records = self.open(), chain()
        for record in records[:6]:
            handoff.accept(record)
        before, tip, real = handoff.path.read_bytes(), handoff.tip, h.os.fsync

        def full(_):
            raise OSError(28, "No space left on device")
        h.os.fsync = full
        try:
            with self.assertRaises(OSError):
                handoff.accept(records[6])
        finally:
            h.os.fsync = real
        self.assertEqual((before, tip), (handoff.path.read_bytes(), handoff.tip))
        for record in records[6:]:
            self.assertTrue(handoff.accept(record))
        self.assertEqual(handoff.envelopes, self.play(chain(), "want").envelopes)

    def test_a_journal_in_many_files(self):
        want = self.play(chain(), "want").envelopes
        folder = self.tmp / "many"
        handoff = h.Handoff(folder, segment=1500)
        for record in chain():
            handoff.accept(record)
        self.assertEqual(handoff.envelopes, want)
        handoff.close()
        files = sorted(folder.glob("source*.jsonl"))
        self.assertGreater(len(files), 4)
        again = h.Handoff(folder, segment=1500)
        self.assertEqual(again.envelopes, want)
        again.close()
        last = folder / f"source.{len(files) - 1}.jsonl"
        for path in files:                                  # each one missing, or swapped with its neighbour, or without its last byte
            raw = path.read_bytes()
            path.unlink()
            with self.assertRaises(h.Damaged):
                h.Handoff(folder)
            if path != last:
                path.write_bytes(raw[:-1])
                with self.assertRaises(h.Damaged):
                    h.Handoff(folder)
            path.write_bytes(raw)
        one, two = folder / "source.1.jsonl", folder / "source.2.jsonl"
        a, b = one.read_bytes(), two.read_bytes()
        one.write_bytes(b)
        two.write_bytes(a)
        with self.assertRaises(h.Damaged):
            h.Handoff(folder)
        one.write_bytes(a)
        two.write_bytes(b)
        h.Handoff(folder).close()

    def test_a_line_that_was_cut_short(self):
        want, whole = self.play(chain(), "want").envelopes, chain()
        handoff = self.play(whole)
        handoff.close()
        raw = handoff.path.read_bytes()
        lines = raw.splitlines(keepends=True)
        for keep in (1, len(lines[-1]) // 2, len(lines[-1]) - 1):
            folder = self.tmp / f"cut{keep}"
            folder.mkdir()
            (folder / "source.jsonl").write_bytes(b"".join(lines[:-1]) + lines[-1][:keep])
            again = h.Handoff(folder)
            self.assertEqual(again.envelopes, want[:-1])
            self.assertTrue(again.accept(whole[-1]))
            self.assertEqual(again.envelopes, want)
            again.close()

    def test_a_changed_journal_or_index(self):
        handoff = self.play(chain())
        handoff.close()
        raw = handoff.path.read_bytes()
        handoff.path.write_bytes(raw.replace(b'"lamports":2039280', b'"lamports":2039281', 1))
        with self.assertRaises(h.Damaged):
            h.Handoff(handoff.folder)
        lines = raw.splitlines(keepends=True)
        handoff.path.write_bytes(b"".join(lines[:5] + lines[6:]))
        with self.assertRaises(h.Damaged):
            h.Handoff(handoff.folder)
        handoff.path.write_bytes(b"".join(lines[:-1]))      # shorter than the indexes: they would know more than the journal
        with self.assertRaises(h.Damaged):
            h.Handoff(handoff.folder)
        handoff.path.write_bytes(raw)
        h.Handoff(handoff.folder).close()


class Answers(Case):
    def test_answers_hold_under_their_own_envelope_only(self):
        handoff = self.play(chain()[:-6])
        e = handoff.envelope()
        self.assertEqual(e["slot"], 12)
        client = CrustDasClient(handler=DasRpcHandler(handoff.assets))
        for method, params in (("getAsset", {"id": NAMED["legacy_acct_b"]}), ("getAssetsByOwner", {"ownerAddress": NAMED["payer_owner_a"]}),
                               ("getTokenAccounts", {"mintAddress": NAMED["legacy_mint"]}), ("getAsset", {"id": name("nobody")})):
            good = client.query_verified(method, params, h.asset_policy(e, e["checkpoint_id"], whole_chain=True, require_complete_coverage=True))
            self.assertTrue(good.verified, good.verification_reason)
            older = handoff.envelopes[-2]
            self.assertFalse(client.query_verified(method, params, h.asset_policy(older, older["checkpoint_id"], whole_chain=True)).verified)
        found = client.query_verified("getTokenAccounts", {"mintAddress": NAMED["legacy_mint"]}, h.asset_policy(e, e["checkpoint_id"], whole_chain=True))
        self.assertEqual(found.data["total"], 2)

    def test_an_envelope_is_its_id(self):
        handoff = self.play(chain())
        e = handoff.envelope()

        def leaves(value, path=()):
            if isinstance(value, dict):
                for k, v in value.items():
                    yield from leaves(v, (*path, k))
            else:
                yield path
        for path in leaves(e):
            changed = copy.deepcopy(e)
            at = changed
            for step in path[:-1]:
                at = at[step]
            at[path[-1]] = "changed" if at[path[-1]] != "changed" else 0
            with self.assertRaises(h.Refused, msg=str(path)):
                h.check_envelope(changed, e["checkpoint_id"])

    def test_chosen_accounts_are_not_the_whole_chain(self):
        inside = name("inside")
        e = self.play([session(scope=[inside]), *start([account("startup_account", 0, key=inside)])]).envelope()
        h.asset_policy(e, e["checkpoint_id"], whole_chain=False)
        with self.assertRaisesRegex(h.Refused, "1 chosen accounts"):
            h.asset_policy(e, e["checkpoint_id"], whole_chain=True)

    def test_blocks(self):
        handoff = self.play(chain())
        e = handoff.envelope()
        for slot in (11, 12, 15, 16):
            good = handoff.chain.get_block_with_proof(slot)
            h.check_block(e, e["checkpoint_id"], good)
            for change in ({"slot": slot + 1}, {"blockhash": name("other")}, {"previous_blockhash": name("other")}, {"transactions": []},
                           {"transactions": [{**good["transactions"][0], "signature": "ab" * 64}]}):
                with self.assertRaises((h.Refused, ValueError)):
                    h.check_block(e, e["checkpoint_id"], {**good, **change})


class Form(Case):
    def test_records_with_another_form(self):
        handoff = self.open()
        for record in (None, [], {}, {"kind": "vote"}, {**session(), "more": 1}, {**session(), "commitment": "finalized"}, {**session(), "schema": "v0"},
                       {**session(), "scope": []}, {**session(), "scope": [name("b"), name("b")]}, {**session(), "session_id": ""}, {**session(), "genesis": "x"}):
            self.refuses(handoff, record)
        handoff.accept(session())
        good = account("write", 1, key=name("a"), slot=11, transaction=None)
        for change in ({"lamports": -1}, {"lamports": True}, {"lamports": 1 << 64}, {"data_b64": "AAA"}, {"data_b64": "AB=="}, {"executable": 0}, {"transaction": "x"},
                       {"lamports": 0, "data_b64": "AAAA"}, {"pubkey": "0"}, {"slot": 1.0}):
            self.refuses(handoff, {**good, **change})
        for change in ({"parent_slot": None}, {"parent_slot": 11}, {"transactions": [transaction(1), transaction(1)]}, {"transactions": [{}]}, {"transactions": 5}):
            self.refuses(handoff, {**block(11, 10), **change})
        self.refuses(handoff, {**status(11), "status": "finalized"})

    def test_any_order_ends_in_a_refusal_or_a_sound_journal(self):
        """Shuffled, repeated and mixed records. Whatever is accepted, the folder opens again to the same envelopes."""
        seen = 0
        for seed in range(150):
            pick = random.Random(seed)
            pool = chain() + [block(12, 11, 0, fork="x"), status(12, fork="x"), status(12, "abandoned"), status(13, "abandoned"), block(14, 13), status(14), block(20, 18),
                              status(20), session("made-up-2"), {"kind": "gap", "from_slot": 12, "to_slot": 13, "reason": "made up"},
                              {**block(17, 16), "parent_slot": None, "previous_blockhash": None}, status(17), {**block(18, 16), "transactions": None}, status(18)]
            order = [r for r in pool if pick.random() < .9]
            for _ in range(pick.randrange(6)):
                a, b = pick.randrange(len(order)), pick.randrange(len(order))
                order[a], order[b] = order[b], order[a]
            order += pick.sample(pool, 8)
            handoff = self.open(f"seed{seed}")
            for record in order:
                try:
                    seen += handoff.accept(record)
                except h.Refused:
                    pass
            handoff.close()
            again = self.open(f"seed{seed}")
            self.assertEqual((again.envelopes, again.tip, again.state), (handoff.envelopes, handoff.tip, handoff.state))
            again.close()
            shutil.rmtree(again.folder)
        self.assertGreater(seen, 1500)


class Real(Case):
    def test_receipt(self):
        made = {"schema": "crust/index-handoff-receipt/v1", "agave_4_5_2_state": run_captures.state(self.tmp / "state"), "agave_4_3_2_tokens": run_captures.tokens(self.tmp / "tokens")}
        self.assertEqual(made, json.loads((HERE / "receipt.json").read_text()))

    def test_a_slot_of_the_capture_left_out(self):
        records = [r for r in sources.cv_state_01() if r.get("slot") != 40]
        handoff = self.play(records)
        self.assertEqual([(g["from_slot"], g["to_slot"]) for g in handoff.envelope()["coverage"]["gaps"]], [(40, 40)])


if __name__ == "__main__":
    unittest.main()
