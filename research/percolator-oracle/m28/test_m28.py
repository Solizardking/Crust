"""The answers of Pyth's server here are built from the signed prices that M27 recorded. No network and no key are needed."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "keeper"), str(HERE.parent / "m23"), str(HERE.parents[2] / "sdk" / "python"), str(HERE.parents[2])]
import keeper                                                                                                       # noqa: E402
import devnet                                                                                                       # noqa: E402
import evidence                                                                                                     # noqa: E402
import sources                                                                                                   # noqa: E402
import hermes                                                                                                       # noqa: E402
from evidence import Refused                                                                                        # noqa: E402

PRICES = json.loads((HERE.parent / "m27" / "rehearsal.json").read_text())["signed_prices"]
FIRST, SECOND = PRICES["first"], PRICES["second"]
SIGNERS = hermes.known_signers()


def blob(parts, head=b"PNAU\1\0\0\0", count=1):
    write, post = bytes.fromhex(parts["write_encoded_vaa"]), bytes.fromhex(parts["post_update"])
    size = struct.unpack_from("<I", post, 8)[0]
    path = post[16 + size:-1]
    return head + struct.pack(">H", len(write) - 16) + write[16:] + bytes([count]) + struct.pack(">H", size) + post[12:12 + size] + bytes([len(path) // 20]) + path


def answer(data):
    return json.dumps({"binary": {"encoding": "hex", "data": [data.hex()]}}).encode()


TEXTS = {name: (HERE / f"{name}.json").read_bytes() for name in ("chainlink-devnet", "pyth-mainnet")}
RECORDS = {name: json.loads(text) for name, text in TEXTS.items()}
REPLAY, SOAK = (json.loads((HERE / name).read_text()) for name in ("sources.json", "soak-mainnet.json"))


class Sources(unittest.TestCase):
    def test_the_records_are_the_ones_that_were_replayed(self):
        self.assertEqual({name: hashlib.sha256(text).hexdigest() for name, text in TEXTS.items()}, {name: source["record_sha256"] for name, source in REPLAY["sources"].items()})
        build = json.loads((HERE.parent / "m27" / "build.json").read_text())["v3"]
        self.assertEqual((REPLAY["elf"], SOAK["elf"]), (build, build))

    def test_the_ages_from_the_raw_accounts(self):
        for name, record in RECORDS.items():
            reads, before = list(sources.reads(record)), (0, 0)
            for slot, now, data in reads:
                self.assertEqual(data[:8].hex(), {"chainlink-devnet": "60b3454280814975", "pyth-mainnet": "22f123639d7ef4cd"}[name])
                self.assertTrue(before[0] <= slot and before[1] <= sources.published(data))
                before = slot, sources.published(data)
            while reads[0][1] - sources.published(reads[0][2]) > 30:
                reads.pop(0)
            ages = [now - sources.published(data) for _, now, data in reads]
            self.assertGreaterEqual(min(ages), 0)
            for run in REPLAY["sources"][name]["runs"]:
                self.assertEqual((run["reads"], run["age_seconds"]), (len(reads), {"least": min(ages), "most": max(ages)}))
                self.assertLessEqual(run["answers"]["open"], len(reads))

    def test_open_time(self):
        chainlink, pyth = ({run["operator_every_seconds"]: run for run in REPLAY["sources"][name]["runs"]} for name in RECORDS)
        self.assertEqual({every: run["answers"] for every, run in chainlink.items() if every <= 20}, {every: {"open": len(RECORDS["chainlink-devnet"]["rows"])} for every in (2, 8, 20)})
        self.assertEqual(set(chainlink[40]["answers"]), {"27", "open"})            # the pause of M27 is still there
        self.assertLess(max(run["open_percent"] for run in pyth.values()), 60)
        for run in [*chainlink.values(), *pyth.values(), {**SOAK, "reads": SOAK["asked"]}]:
            self.assertEqual(sum(run["answers"].values()), run["reads"])
            self.assertEqual(run["open_percent"], round(100 * run["answers"]["open"] / run["reads"], 1))

    def test_every_wrong_account_was_refused(self):
        answers = {row["name"]: row["answer"] for row in REPLAY["refusals"]}
        passed = {"the report when it is 30 seconds old", "trade when it is 30 seconds old"}
        self.assertEqual({name for name, answer in answers.items() if answer is None}, passed)
        self.assertEqual(len(answers), 14)


class Devnet(unittest.TestCase):
    """The script that signs. No network here."""

    def link(self, genesis, url=devnet.DEVNET, mode=0o700):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        folder.chmod(mode)
        (folder / "payer.json").write_text(json.dumps(list(bytes(devnet.Keypair()))))
        with mock.patch.object(devnet.Link, "rpc", lambda _, method, *rest: genesis if method == "getGenesisHash" else {"value": 5 * 10**9}):
            return devnet.Link(url, folder)

    def test_only_devnet_or_this_computer(self):
        self.assertEqual(self.link(devnet.DEVNET_GENESIS).limit, 4 * 10**9)
        self.link("private", "http://127.0.0.1:19299")
        for genesis, url in ((devnet.MAINNET_GENESIS, devnet.DEVNET), ("private", devnet.DEVNET), (devnet.MAINNET_GENESIS, "http://127.0.0.1:1"), (devnet.DEVNET_GENESIS, "http://127.0.0.1:1"),
                             (devnet.MAINNET_GENESIS, "https://api.mainnet-beta.solana.com")):
            with self.assertRaises(SystemExit):
                self.link(genesis, url)
        with self.assertRaises(SystemExit):
            self.link(devnet.DEVNET_GENESIS, mode=0o755)

    def test_nothing_is_sent_after_the_limit(self):
        link = self.link(devnet.DEVNET_GENESIS)
        called = []

        def rpc(method, *rest):
            called.append(method)
            return {"value": 10**9}
        link.rpc = rpc
        with self.assertRaises(SystemExit):
            link.send("too much", [])
        self.assertEqual(called, ["getBalance"])

    def test_receipts(self):
        for name in ("devnet.json", "local.json"):
            found = json.loads((HERE / name).read_text())
            self.assertEqual(found["elf_sha256"], REPLAY["elf"]["sha256"])
            self.assertEqual(found["would_a_trade_pass"], {"fresh price": None, "no crank for 35 seconds": 27, "after cranks": None})
            for run in found["watch"]:
                self.assertEqual(sum(run["answers"].values()), run["asked"])
                self.assertEqual(run["open_percent"], round(100 * run["answers"]["open"] / run["asked"], 1))
            names = [step["name"] for step in found["steps"] if not step["name"].endswith(" cranks")]
            self.assertEqual((len(names), len(set(names))), (17, 17))


class M28(unittest.TestCase):
    def check(self, parts, now, **more):
        return hermes.checked(hermes.unpack(answer(blob(parts))), *SIGNERS, now, **more)

    def test_an_answer_becomes_the_bytes_that_the_programs_took(self):
        for parts in (FIRST, SECOND):
            found = self.check(parts, parts["publish_time"] + 3)
            self.assertEqual([found[k] for k in ("write_encoded_vaa", "post_update", "publish_time")], [parts[k] for k in ("write_encoded_vaa", "post_update", "publish_time")])
            self.assertGreaterEqual(len(found["signers"]), 3)

    def test_age_and_order(self):
        at = FIRST["publish_time"]
        self.check(FIRST, at + 10, after=at - 1)
        self.check(FIRST, at - 5)
        for now, after in ((at + 11, 0), (at - 6, 0), (at, at), (at, at + 1)):
            with self.assertRaises(Refused):
                self.check(FIRST, now, after=after)

    def test_every_changed_byte_is_refused(self):
        data = blob(FIRST)
        for at in range(len(data)):
            if at == 5:                                                 # the minor version, which may grow
                continue
            changed = bytearray(data)
            changed[at] ^= 1
            with self.subTest(at), self.assertRaises(Refused):
                hermes.checked(hermes.unpack(answer(bytes(changed))), *SIGNERS, FIRST["publish_time"])

    def test_every_cut_and_every_addition_is_refused(self):
        data = blob(FIRST)
        for wrong in [data[:n] for n in range(len(data))] + [data + b"\0", blob(FIRST, count=0), blob(FIRST, count=2)]:
            with self.assertRaises(Refused):
                hermes.checked(hermes.unpack(answer(wrong)), *SIGNERS, FIRST["publish_time"])
        for body in (b"", b"[]", b"{}", b"null", b'{"binary":{"encoding":"base64","data":["AA=="]}}', b'{"binary":{"encoding":"hex","data":[]}}', b'{"binary":{"encoding":"hex","data":["zz"]}}', b"\xff"):
            with self.subTest(body), self.assertRaises(Refused):
                hermes.unpack(body)

    def test_a_mix_of_two_prices_is_refused(self):
        with self.assertRaises(Refused):
            self.check({**FIRST, "post_update": SECOND["post_update"]}, SECOND["publish_time"])

    def test_it_waits_for_a_new_price(self):
        now = [SECOND["publish_time"] + 1.0]
        answers = [answer(blob(FIRST)), OSError(), urllib.error.HTTPError(hermes.URL, 429, "", {}, None), answer(blob(SECOND))]

        def read():
            found = answers.pop(0)
            if isinstance(found, Exception):
                raise found
            return found
        waited = []
        sleep = lambda seconds: (waited.append(seconds), now.__setitem__(0, now[0] + seconds))
        found = hermes.newest(*SIGNERS, after=FIRST["publish_time"], max_age=20, read=read, clock=lambda: now[0], sleep=sleep)
        self.assertEqual((found["publish_time"], waited), (SECOND["publish_time"], [1, 1, 10]))
        with self.assertRaises(Refused):
            hermes.newest(*SIGNERS, read=lambda: answer(blob(FIRST)), clock=lambda: now[0], sleep=sleep)

    def test_a_refused_key_stops_at_once(self):
        for code in (401, 403):
            def read():
                raise urllib.error.HTTPError(hermes.URL, code, "", {}, None)
            with self.assertRaises(SystemExit):
                hermes.newest(*SIGNERS, read=read, sleep=self.fail)

    def test_the_key_goes_into_one_header_for_one_host(self):
        seen = []
        opened = lambda request, timeout: (seen.append(request), io.BytesIO(b"{}"))[1]
        with mock.patch.dict(os.environ, {"PYTH_API_KEY": "not-a-real-key"}):
            hermes.fetch(opened)
        with mock.patch.dict(os.environ, {"PYTH_API_KEY": ""}):
            hermes.fetch(opened)
        self.assertEqual([r.get_header("Authorization") for r in seen], ["Bearer not-a-real-key", None])
        self.assertEqual({r.host for r in seen}, {"hermes.pyth.network"})
        self.assertNotIn("not-a-real-key", seen[0].full_url)
        self.assertIsNone(hermes.NoRedirect().redirect_request(seen[0], None, 302, "", {}, "https://example.com"))
        with self.assertRaises(Refused):
            hermes.fetch(lambda request, timeout: io.BytesIO(bytes(hermes.MAX_BYTES + 1)))


class Keeper(unittest.TestCase):
    """The service that keeps the Devnet market open, without a network."""

    def make(self, folder, lag=0, balance=10**9, passes=lambda sent: None, statuses=None, priced_at=None):
        sent, polls = [], []

        class Fake(keeper.Link):
            slot = 10**6
            blockhash = 0

            def rpc(self, method, *params):
                if method == "sendTransaction":
                    sent.append(params[0])
                    return str(keeper.Transaction.from_bytes(base64.b64decode(params[0])).signatures[0])
                if method == "getSignatureStatuses":
                    if params[1].get("searchTransactionHistory"):
                        if statuses is None:
                            return {"value": [{"confirmationStatus": "finalized", "err": None} for _ in params[0]]}
                        return {"value": [None for _ in params[0]]}
                    polls.append(params[0])
                    if statuses is None:
                        return {"value": [{"confirmationStatus": "confirmed", "err": None} for _ in params[0]]}
                    return {"value": statuses(params[0], len(polls))}
                if method == "getTransaction":
                    return {"transaction": {"signatures": [params[0]]}, "meta": {"fee": keeper.FEE}, "blockTime": int(keeper.time.time())}
                if method == "getLatestBlockhash":
                    self.blockhash += 1
                    return {"value": {"blockhash": str(keeper.Hash.from_bytes(self.blockhash.to_bytes(32, "little")))}}
                if method == "getFeeForMessage":
                    return {"value": keeper.FEE}
                return {"getSlot": self.slot, "getLatestBlockhash": {"value": {"blockhash": "1" * 32}}, "getBalance": {"value": balance}}[method]

        key = keeper.wallet(folder)
        directory = tempfile.TemporaryDirectory(dir=folder)
        self.addCleanup(directory.cleanup)
        fees = keeper.Fees(Path(directory.name) / "fees.sqlite3", str(key.pubkey()), keeper.MOST_A_DAY, initialize=True)
        self.addCleanup(fees.close)
        operator = keeper.Operator(Fake(key), json.loads((HERE / "keeper/market.json").read_text()), fees)
        operator.desk.priced_at = priced_at if priced_at is not None else (lambda: Fake.slot - (lag if not sent else 0))
        operator.would_pass = lambda: passes(sent)
        return operator, sent, polls

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        quiet = mock.patch.object(keeper.time, "sleep")
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_the_wallet_is_made_once_and_only_its_owner_reads_it(self):
        first = keeper.wallet(self.folder)
        self.assertEqual(first, keeper.wallet(self.folder))
        self.assertEqual((self.folder / "wallet.json").stat().st_mode & 0o777, 0o600)

    def cranks(self, sent):
        return [len(keeper.Transaction.from_bytes(base64.b64decode(raw)).message.instructions) - 2 for raw in sent]

    def test_an_open_market_gets_copies_that_finish_in_one_step(self):
        operator, sent, _ = self.make(self.folder, lag=60)
        self.assertEqual(operator.round(), (None, None, None))
        self.assertEqual((self.cranks(sent), len(set(sent)), operator.spent), ([18] * 7, 7, 35_000))
        self.assertLessEqual(max(len(base64.b64decode(raw)) for raw in sent), 1232)

    def test_a_copy_never_has_too_few_cranks_when_it_arrives_in_time(self):
        for lag in range(0, 133):
            cranks = keeper.whole_refresh(lag)[0]
            self.assertGreaterEqual(4 * cranks, lag + keeper.AHEAD)
            self.assertLess(4 * cranks, lag + keeper.AHEAD + 4)
        self.assertIsNone(keeper.whole_refresh(133))
        self.assertEqual(keeper.whole_refresh(-1), keeper.whole_refresh(0))

    def test_when_all_copies_came_too_early_it_tries_again(self):
        slots = [10**6 - 60]
        def answers(signatures, poll):
            slots[0] += 60 * (poll == 2)
            return [{"confirmationStatus": "confirmed", "err": {"InstructionError": [2, {"Custom": 22}]}} for _ in signatures]
        operator, sent, _ = self.make(self.folder, lag=60, statuses=answers, priced_at=lambda: slots[0])
        self.assertEqual(operator.round(), (None, None, None))
        self.assertEqual((len(sent), operator.spent), (14, 14 * keeper.FEE))                  # a refused transaction costs its fee too

    def test_a_closed_market_gets_single_cranks_and_a_long_pause_takes_full_ones(self):
        closed = lambda sent: None if sent else keeper.positions.LOCKED
        operator, sent, _ = self.make(self.folder, passes=closed)
        self.assertEqual(operator.round(), (keeper.positions.LOCKED, None, None))
        self.assertEqual((self.cranks(sent), len(set(sent)), operator.spent), ([1] * 5, 5, 25_000))
        operator, sent, _ = self.make(self.folder, lag=4_000, passes=closed)
        operator.round()
        self.assertEqual(self.cranks(sent), [20] * 8 + [1] * 5)

    def test_it_stops_at_the_cap_and_with_an_empty_wallet(self):
        operator, sent, _ = self.make(self.folder)
        operator.fees.db.execute("UPDATE carry SET amount=? WHERE day=?", (keeper.MOST_A_DAY, operator.fees.today()))
        self.assertEqual(operator.round()[2], "spent the most for today")
        self.assertEqual(sent, [])
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)
        operator, sent, _ = self.make(self.folder)
        operator.fees.db.execute("UPDATE carry SET amount=? WHERE day=?", (keeper.MOST_A_DAY - keeper.FEE * 3, operator.fees.today()))
        self.assertEqual(operator.round()[2], "spent the most for today")
        self.assertEqual(sent, [])
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)
        operator, sent, _ = self.make(self.folder, balance=keeper.FLOOR)
        self.assertEqual(operator.round()[2], "the wallet needs test SOL")
        self.assertEqual(sent, [])

    def test_dropped_transactions_stop_without_breaching_cap(self):
        operator, sent, _ = self.make(
            self.folder,
            lag=4_000,
            passes=lambda s: keeper.positions.STALE,
            statuses=lambda sigs, poll: [None for _ in sigs],
            priced_at=lambda: 10**6 - 4_000,
        )
        self.assertEqual(operator.round()[2], "transactions did not confirm")
        self.assertEqual(len(sent), 8)
        self.assertEqual(operator.spent, 8 * keeper.FEE)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

    def test_unconfirming_rpc_stops_without_spinning_or_breaching_cap(self):
        operator, sent, polls = self.make(
            self.folder,
            lag=4_000,
            passes=lambda s: keeper.positions.STALE,
            statuses=lambda sigs, poll: [{"confirmationStatus": "processed", "err": None} for _ in sigs],
            priced_at=lambda: 10**6 - 4_000,
        )
        self.assertEqual(operator.round()[2], "transactions did not confirm")
        self.assertEqual(len(sent), 8)
        self.assertEqual(len(polls), keeper.CONFIRM_POLLS)
        self.assertEqual(operator.spent, 8 * keeper.FEE)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

    def test_matured_exit_window_stops_before_sending(self):
        for lag in (keeper.positions.EXIT_SLOTS, keeper.positions.EXIT_SLOTS + 100):
            operator, sent, polls = self.make(self.folder, lag=lag, passes=lambda s: keeper.positions.STALE)
            self.assertEqual(operator.round()[2], "exit window matured")
            self.assertEqual((sent, polls, operator.spent), ([], [], 0))

    def test_no_progress_and_max_iterations_bound_catch_up_loop(self):
        operator, sent, _ = self.make(
            self.folder,
            lag=4_000,
            passes=lambda s: keeper.positions.STALE,
            priced_at=lambda: 10**6 - 4_000,
        )
        self.assertEqual(operator.round()[2], "no progress")
        self.assertEqual(len(sent), 8)
        self.assertEqual(operator.spent, 8 * keeper.FEE)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

        slot_val = [10**6 - 40_000]
        def slowly_advance():
            return slot_val[0]
        def advance_on_status(sigs, poll):
            slot_val[0] += 100
            return [{"confirmationStatus": "confirmed", "err": None} for _ in sigs]
        operator, sent, _ = self.make(
            self.folder,
            lag=40_000,
            passes=lambda s: keeper.positions.STALE,
            statuses=advance_on_status,
            priced_at=slowly_advance,
        )
        self.assertEqual(operator.round()[2], "max iterations reached")
        self.assertEqual(len(sent), 8 * keeper.MAX_ITERATIONS)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

    def test_it_runs_on_devnet_only(self):
        operator, sent, _ = self.make(self.folder)
        operator.link.rpc = lambda method, *params: "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"
        with self.assertRaises(SystemExit):
            operator.check()


if __name__ == "__main__":
    unittest.main()
