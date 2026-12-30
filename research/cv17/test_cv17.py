"""Made-up transactions only. No network and no other engine."""
import base64
import json
from pathlib import Path
import struct
import unittest
from unittest import mock

from crust_sdk.app import SYSTEM_PROGRAM, address, address_bytes
from research.cv14.m1.bank import Config, Unsupported
from research.cv16 import sbpf, syscalls
from research.cv17 import loader_reference, message, shadow
from research.cv17.message import BUDGET, Unreadable

HERE = Path(__file__).resolve().parent
PAYER, OTHER, PROGRAM = (address(bytes([n]) * 32) for n in (1, 2, 3))
CONFIG = Config(5000, 2575)
ED25519 = "Ed25519SigVerify111111111111111111111111111"


def old(keys, instructions, signers=1, version=None, tables=()):
    """A legacy or version 0 transaction. An instruction is (program, accounts, data) with places in ``keys``."""
    out = bytes([signers]) + bytes(64 * signers) + (b"" if version is None else bytes([128 | version])) + bytes([signers, 0, len({p for p, _, _ in instructions}), len(keys)])
    out += b"".join(map(address_bytes, keys)) + bytes(32) + bytes([len(instructions)])
    for program, accounts, data in instructions:
        out += bytes([program, len(accounts), *accounts, len(data)]) + data
    if version is not None:
        out += bytes([len(tables)]) + b"".join(bytes(32) + bytes([len(w), *w, len(r), *r]) for w, r in tables)
    return out


def new(keys, instructions, mask=0, config=b""):
    heads = b"".join(struct.pack("<BBH", p, len(a), len(d)) for p, a, d in instructions)
    return (bytes([129, 1, 0, 1]) + struct.pack("<I", mask) + bytes(32) + bytes([len(instructions), len(keys)]) + b"".join(map(address_bytes, keys)) + config + heads
            + b"".join(bytes(a) + d for _, a, d in instructions) + bytes(64))


def pay(lamports):
    return struct.pack("<IQ", 2, lamports)


def row(raw, before, after, fee=5000, units=150, err=None):
    return {"transaction": [base64.b64encode(raw).decode(), "base64"], "meta": {"preBalances": before, "postBalances": after, "fee": fee, "computeUnitsConsumed": units, "err": err}}


TRANSFER = old([PAYER, OTHER, SYSTEM_PROGRAM], [(2, [0, 1], pay(1_000_000))])


class Messages(unittest.TestCase):
    def test_three_formats_say_the_same(self):
        keys, ins = [PAYER, OTHER, SYSTEM_PROGRAM], [(2, [0, 1], pay(7))]
        read = [message.parse(raw) for raw in (old(keys, ins), old(keys, ins, version=0), new(keys, ins))]
        self.assertEqual([tx.version for tx in read], ["legacy", "0", "1"])
        for tx in read:
            self.assertEqual((tx.keys, tx.programs(), tx.instructions[0].data, [tx.writable(n) for n in range(3)]), (tuple(keys), [SYSTEM_PROGRAM], pay(7), [True, True, False]))

    def test_every_cut_or_longer_transaction_is_refused(self):
        for raw in (TRANSFER, old([PAYER, OTHER, SYSTEM_PROGRAM], [(2, [0, 1], pay(1))], version=0, tables=[([1], [2])]), new([PAYER, OTHER, SYSTEM_PROGRAM], [(2, [0, 1], pay(1))], 4, bytes(4))):
            message.parse(raw)
            for wrong in [raw[:n] for n in range(len(raw))] + [raw + b"\0"]:
                with self.assertRaises(Unreadable):
                    message.parse(wrong)

    def test_an_account_or_setting_that_is_not_known_is_refused(self):
        for raw in (old([PAYER, OTHER, SYSTEM_PROGRAM], [(3, [0], b"")]), old([PAYER, SYSTEM_PROGRAM], [(1, [2], b"")]), old([PAYER, SYSTEM_PROGRAM], [(0, [1], b"")]), old([PAYER, SYSTEM_PROGRAM], [(1, [0], b"")], version=1),
                    new([PAYER, SYSTEM_PROGRAM], [(1, [0], b"")], 32, bytes(4)), new([PAYER, SYSTEM_PROGRAM], [(1, [0], b"")], 1, bytes(4))):
            with self.assertRaises(Unreadable):
                message.parse(raw)

    def test_fees(self):
        limit, price = lambda n: b"\2" + struct.pack("<I", n), lambda n: b"\3" + struct.pack("<Q", n)
        cases = [([(3, [], b"")], 5000), ([(2, [], limit(1000)), (2, [], price(1)), (3, [], b"")], 5001), ([(2, [], limit(1000)), (2, [], price(1_000_000)), (3, [], b"")], 6000),
                 ([(2, [], limit(2_000_000)), (2, [], price(1_000_000)), (3, [], b"")], 1_405_000),
                 ([(2, [], price(1_000_000)), (3, [], b""), (3, [], b"")], 5000 + 3000 + 400_000),                    # the usual limits, without a request
                 ([(4, [], b"\2" + bytes(9)), (3, [], b"")], 15_000)]                                                   # two signatures in the check program
        for ins, fee in cases:
            self.assertEqual(message.fee(message.parse(old([PAYER, OTHER, BUDGET, PROGRAM, ED25519], ins))), fee)
        self.assertEqual(message.fee(message.parse(new([PAYER, PROGRAM], [(1, [], b"")], 3, struct.pack("<Q", 77)))), 5077)


class Shadow(unittest.TestCase):
    def test_a_transfer_runs_in_the_crust_bank(self):
        good = row(TRANSFER, [10**9, 0, 1], [10**9 - 1_005_000, 1_000_000, 1])
        self.assertEqual(shadow.judge(good, {}, CONFIG), ("same", [], True))
        for name, change in (("lamports", {"postBalances": [10**9 - 1_005_000, 999_999, 1]}), ("units", {"computeUnitsConsumed": 151}), ("error", {"err": {"InstructionError": [0, {"Custom": 1}]}})):
            self.assertEqual(shadow.judge({**good, "meta": {**good["meta"], **change}}, {}, CONFIG), ("different", [name], True))
        self.assertEqual(shadow.judge({**good, "meta": {**good["meta"], "fee": 5001}}, {}, CONFIG), ("different", ["fee"], False))

    def test_a_failed_transfer(self):
        raw = old([PAYER, OTHER, SYSTEM_PROGRAM], [(2, [0, 1], pay(10**10))])
        self.assertEqual(shadow.judge(row(raw, [10**9, 0, 1], [10**9 - 5000, 0, 1], err={"InstructionError": [0, {"Custom": 1}]}), {}, CONFIG), ("same", [], True))

    def test_nothing_unsupported_is_run(self):
        programs = {PROGRAM: ("v0", ["sol_log_"], "file version v0")}
        ins = [(2, [], b"\2" + bytes(4)), (3, [], b"")]
        with mock.patch.object(shadow, "execute", side_effect=AssertionError("was run")):
            result, why, fee = shadow.judge(row(old([PAYER, OTHER, BUDGET, PROGRAM], ins, version=0, tables=[([1], [])]), [10**9, 0, 1, 1, 0], [10**9 - 5000, 0, 1, 1, 0]), programs, CONFIG)
            self.assertEqual((result, why, fee), ("unsupported", ["Compute Budget instructions", "lookup tables", "programs: file version v0", "version 0 messages"], True))
            self.assertEqual(shadow.judge(row(TRANSFER[:-1], [], []), {}, CONFIG)[::2], ("unsupported", None))
            self.assertEqual(shadow.judge(row(old([PAYER, PROGRAM], [(1, [], b"")]), [10**9, 1], [10**9 - 5000, 1]), {}, CONFIG)[:2], ("unsupported", ["programs: a program that was not read"]))

    def test_the_summary_counts_every_transaction(self):
        good, bad = row(TRANSFER, [10**9, 0, 1], [10**9 - 1_005_000, 1_000_000, 1]), row(TRANSFER, [10**9, 0, 1], [10**9, 0, 1])
        other = row(old([PAYER, PROGRAM], [(1, [], b"")]), [10**9, 1], [10**9 - 5000, 1])
        found = shadow.summary([{"slot": 5, "transactions": [good, bad, other]}], {PROGRAM: ("v0", ["sol_log_"], "file version v0")}, CONFIG)
        self.assertEqual((found["transactions"], found["crust_bank"], found["fees"]), (3, {"same": 1, "different": 1, "unsupported": 1}, {"same": 3, "different": 0, "not read": 0}))
        self.assertEqual((found["differences"], found["the_only_thing_missing_for"]), ([{"slot": 5, "transaction": 1, "what": ["lamports"]}], {"programs: file version v0": 1}))

    def test_program_files(self):
        def program(name):
            call = struct.pack("<BBhi", 0x85, 0, 0, struct.unpack("<i", struct.pack("<I", syscalls.identifier(name)))[0])
            return loader_reference.build([(1, sbpf.CODE, struct.pack("<BBhi", 0xB7, 0, 0, 0) + call + struct.pack("<BBhi", 0x95, 0, 0, 0))])
        self.assertEqual(shadow.program_file(program("sol_log_")), ("v3", ["sol_log_"], ""))
        self.assertEqual(shadow.program_file(program("sol_get_clock_sysvar")), ("v3", ["sol_get_clock_sysvar"], ""))
        self.assertEqual(shadow.program_file(program("sol_poseidon")), ("v3", ["sol_poseidon"], "v3, with system calls that are not there yet"))
        self.assertEqual(shadow.program_file(b"")[2], "no program file")
        self.assertEqual(shadow.program_file(program("sol_log_")[:48] + bytes(4) + program("sol_log_")[52:])[2], "file version v0")

    def test_it_can_only_read(self):
        for method in ("sendTransaction", "requestAirdrop", "simulateTransaction"):
            with self.assertRaises(ValueError):
                shadow.ask(method)
        for name in ("shadow.py", "message.py"):
            text = (HERE / name).read_text(encoding="utf-8")
            for word in ("Keypair", "sendTransaction", "subprocess"):
                self.assertNotIn(word, text)

    def test_the_receipt_adds_up(self):
        seen = json.loads((HERE / "receipt.json").read_text(encoding="utf-8"))
        run, files = seen["shadow"], seen["loader"]
        self.assertEqual(sum(b["transactions"] for b in run["blocks"]), run["transactions"])
        self.assertEqual((sum(run["crust_bank"].values()), sum(run["fees"].values())), (run["transactions"], run["transactions"]))
        self.assertEqual((run["crust_bank"]["different"], run["fees"]["different"], run["votes"], run["signs"], files["differences"]), (0, 0, False, False, 0))

    def test_the_plan_does_not_claim_a_validator(self):
        plan, run = (json.loads((HERE / name).read_text(encoding="utf-8")) for name in ("devnet-manifest.json", "receipt.json"))
        self.assertEqual((plan["verdict"], plan["voting"], plan["observed"]), ("NO-GO", False, {"node_identity": None, "vote_account": None, "votes": 0}))
        self.assertIsNone(plan["candidate"]["executable"])
        self.assertIn(f"{run['shadow']['crust_bank']['same']} of {run['shadow']['transactions']}", plan["gates"]["run real Devnet transactions"]["evidence"])


class Files(unittest.TestCase):
    CODE = struct.pack("<BBhi", 0x95, 0, 0, 0)

    def test_what_the_reference_ignores_is_ignored(self):
        for parts in ([(1, sbpf.CODE, self.CODE)], [(4, 0, bytes(8)), (1, sbpf.CODE, self.CODE)]):
            for more in (0, 1, 5):
                for kind in (0, 2, 3):
                    code, entry, constants = sbpf.load(loader_reference.build(parts, more, kind=kind))
                    self.assertEqual((code, entry, constants), (self.CODE, 0, bytes(8) if len(parts) == 2 else b""))

    def test_everything_else_is_still_refused(self):
        good = loader_reference.build([(4, 0, bytes(8)), (1, sbpf.CODE, self.CODE)], 1)
        for at in (0, 4, 7, 9, 18, 20, 32, 48, 52, 54, 64, 68, 72, 80, 88, 96, 104, 120, 124, 128, 136, 144, 152, 160):
            with self.assertRaises(Unsupported, msg=at):
                sbpf.load(good[:at] + bytes([good[at] ^ 1]) + good[at + 1:])
        for wrong in (loader_reference.build([(4, 0, bytes(8))]), loader_reference.build([(1, sbpf.CODE, self.CODE), (4, 0, bytes(8))], entry=8), good[:-8], b""):
            with self.assertRaises(Unsupported):
                sbpf.load(wrong)


if __name__ == "__main__":
    unittest.main()
