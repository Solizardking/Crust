"""Tests of the Crust replay that need neither the corpus nor a network. The whole window is in M1-CRUST.md."""
import base64
import dataclasses
import hashlib
from pathlib import Path
import random
import struct
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / "sdk/python")]

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

import crust_bls as bls
import crust_corpus as corpus
import crust_engine as engine
import crust_mistakes as mistakes
import crust_replay
import crust_state as rules
from crust_corpus import Refused
from research.cv14.m1.bank import Account
from research.cv15.snapshot_bank_hash import lattice

A, B, SYSTEM = (str(Pubkey(bytes([n]) * 32)) for n in (7, 8, 0))


def swap(n, signer=None):
    signer = signer or Keypair.from_seed(bytes([n]) * 32)
    message = Message.new_with_blockhash([Instruction(Pubkey(bytes([9]) * 32), bytes([1, n, 0]), [AccountMeta(signer.pubkey(), True, True)])],
                                         signer.pubkey(), Hash(bytes(32)))
    return bytes(Transaction([signer], message, Hash(bytes(32))))


def block(sizes, before=bytes(32)):
    """The parts of a block with entries of these sizes, all hashes right."""
    raw, n = b"", 0
    for size in sizes:
        body = b"".join(swap(n + k + 1) for k in range(size))
        n += size
        raw += struct.pack("<Q32sQ", 1, bytes(32), size) + body
    head = struct.pack("<QHBHB", 0, 1, 1, 41, 1) + struct.pack("<Q", 6) + bytes(32)
    tick = struct.pack("<QQ32sQ", 1, 1, bytes(32), 0)
    return mistakes._chained([head, struct.pack("<Q", len(sizes)) + raw, head, tick], before)


def row():
    return corpus.Row(7, 6, 2, 0, 0, 0, 0, 0, 0, bytes(32), bytes(32), bytes(32), bytes(32), 0)


class Blocks(unittest.TestCase):
    def test_reads_what_was_written(self):
        found = corpus.read(row(), mistakes._pack(block((3, 1, 2))))
        self.assertEqual([len(e.transactions) for e in found.entries], [3, 1, 2])
        self.assertEqual(corpus.check_chain(found, bytes(32)), found.tick)
        for n, (raw, body) in enumerate(t for e in found.entries for t in e.transactions):
            self.assertEqual(raw, swap(n + 1))
            self.assertEqual(corpus.check_signatures(raw, body).signers, 1)

    def test_every_changed_byte_of_the_entries_is_refused(self):
        parts = block((2,))
        for at in range(8, len(parts[1])):
            with self.subTest(at=at), self.assertRaises(Refused):
                found = corpus.read(row(), mistakes._pack([parts[0], mistakes._flip(parts[1], at), *parts[2:]]))
                corpus.check_chain(found, bytes(32))
                for entry in found.entries:
                    for tx in entry.transactions:
                        corpus.check_signatures(*tx)

    def test_short_and_long_blocks_are_refused(self):
        raw = mistakes._pack(block((2, 1)))
        for wrong in (raw[:-1], raw + b"\0", raw[:40], b"\1\0\0\0", raw[:4] + bytes(12) + raw[16:]):
            with self.assertRaises(Refused):
                corpus.read(row(), wrong)

    def test_the_hash_over_signatures(self):
        leaf = [hashlib.sha256(b"\0" + bytes([n]) * 64).digest() for n in range(3)]
        node = lambda a, b: hashlib.sha256(b"\1" + a + b).digest()                                                    # noqa: E731
        self.assertEqual(corpus.tree([bytes([n]) * 64 for n in range(3)]), node(node(*leaf[:2]), node(leaf[2], leaf[2])))


class Engine(unittest.TestCase):
    def test_register_two_holds_the_place_of_the_data(self):
        engine.keep_results()
        for data in (b"", b"\1", bytes(range(8)), bytes(range(13))):
            for count in (0, 1, 3):
                held = [(A, Account(5, bytes(n), B, False), False, True) for n in range(count)]
                held = [(str(Pubkey(bytes([n + 20]) * 32)), *rest) for n, (_, *rest) in enumerate(held)]
                regions = engine.sbpf.program_input(held, data, B)
                start, last, _ = regions[-1]
                at = engine.data_address(regions, count, len(data)) - start
                self.assertEqual(struct.unpack_from("<Q", last, at - 8)[0], len(data))
                self.assertEqual(bytes(last[at:at + len(data)]), data)
                self.assertEqual(bytes(last[at + len(data):at + len(data) + 32]), bytes(Pubkey.from_string(B)))

    def test_the_kept_loader_takes_no_other_machine(self):
        engine.keep_results()
        with self.assertRaises(engine.Unsupported):
            engine.sbpf_v0.load_v0(b"\x7fELF" + bytes(14) + struct.pack("<H", 62) + bytes(44), syscall_table={})


class State(unittest.TestCase):
    def test_the_sum_of_accounts_is_the_one_of_cv15(self):
        r = random.Random(1)
        old = {str(Pubkey(r.randbytes(32))): Account(r.randrange(1, 2**64), r.randbytes(r.randrange(200)), B, bool(n % 2)) for n in range(20)}
        new = {k: dataclasses.replace(a, lamports=a.lamports - 1) for k, a in old.items()}
        first = next(iter(new))
        new[first] = dataclasses.replace(new[first], lamports=0)
        def whole(state):
            total = rules.Lattice()
            for k, a in state.items():
                total.change(k, None, a)
            return total.packed()
        change = rules.Lattice()
        for k in old:
            change.change(k, old[k], new[k])
        self.assertEqual(rules.add(whole(old), change.packed()), whole(new))
        self.assertEqual(whole(old), as_bytes(lattice([{"key": list(bytes(Pubkey.from_string(k))), "lamports": a.lamports, "data": base64.b64encode(a.data), "owner": list(bytes(Pubkey.from_string(a.owner))),
                                                       "executable": a.executable} for k, a in old.items()])))

    def test_vote_accounts_are_written_as_they_were_read(self):
        v = rules.Vote(bytes(range(140)), bytes(48), [(1, 5, 2), (0, 6, 1)], 4, bytes(40), [(3, 9, 7)], (6, 100), 3762)
        self.assertEqual(rules.vote(rules.vote_data(v)), v)
        self.assertIsNone(rules.vote(b"\2\0\0\0" + rules.vote_data(v)[4:]))

    def test_votes_and_credits(self):
        v = rules.Vote(bytes(140), None, [(1, 5, 2)], 9, b"", [(3, 9, 7)], (6, 100), 3762)
        rules.voted(v, 8, 100)
        self.assertEqual((v.votes, v.last), ([(0, 9, 1)], (6, 100)))                # not before the root, and no time twice
        rules.voted(v, 12, 101)
        self.assertEqual((v.votes, v.last), ([(0, 12, 1)], (12, 101)))
        rules.credit(v, 3, 0)
        rules.credit(v, 3, 5)
        self.assertEqual(v.credits, [(3, 14, 7)])
        rules.credit(v, 4, 1)
        self.assertEqual(v.credits, [(3, 14, 7), (4, 15, 14)])
        v.credits = [(3, 14, 14)]
        rules.credit(v, 4, 1)
        self.assertEqual(v.credits, [(4, 15, 14)])

    def test_the_price_in_the_list_of_blockhashes(self):
        price, seen = 5000, []
        for signatures in (444, 17500, 17500, 10**6, 0):
            price = rules.next_price(price, 10_000, 20_000, signatures)
            seen.append(price)
        self.assertEqual(seen, [5000, 5500, 6000, 6500, 6000])
        self.assertEqual(rules.next_price(8750, 10_000, 20_000, 17500), 8750)
        self.assertEqual(rules.next_price(8500, 10_000, 20_000, 17500), 9000)               # a step past the one that is wanted
        self.assertEqual(rules.next_price(5000, 10_000, 0, 17500), 10_000)

    def test_who_may_take_the_fees(self):
        """The wallet that the leader named, or its own vote account; for anything else the replay stops."""
        def after(collector, owner, data=b""):
            v = rules.Vote(bytes(96) + bytes(Pubkey.from_string(collector)) + bytes(12), None, [], None, b"", [], (0, 0), 3762)
            chain = rules.Chain.__new__(rules.Chain)
            chain.stakes, chain.written = {B: (1, Account(9, rules.vote_data(v), rules.VOTE, False))}, {}
            chain.state = {collector: Account(9, data, owner, False)}
            chain._fees(B, 3)
            return chain.state[collector].lamports
        self.assertEqual(after(A, SYSTEM), 9 + 7500)
        self.assertEqual(after(B, rules.VOTE, bytes(5)), 9 + 7500)
        for wrong in ((A, rules.VOTE), (A, SYSTEM, bytes(80))):
            with self.assertRaises(Refused):
                after(*wrong)

    def test_bitmaps(self):
        self.assertEqual(rules.signers(b"\0\x0a\0\x05\x02", 10), [0, 2, 9])
        for wrong in (b"", b"\1\x0a\0\x05\x02", b"\0\x0a\0\x05\x04", b"\0\x0a\0\x05", b"\0\x0a\0\x05\x02\0"):
            with self.assertRaises(Refused):
                rules.signers(wrong, 10)
        with self.assertRaises(Refused):
            rules.signers(b"\0\x0a\0\x05\x02", 9)

    def test_a_footer_with_one_byte_more_or_less(self):
        body = b"\1" + bytes(32) + struct.pack("<Q", 5) + b"\2ab" + bytes(3)
        raw = struct.pack("<QHBH", 0, 1, 0, len(body)) + body
        self.assertEqual(rules.footer(raw), rules.Footer(bytes(32), 5, None, None, None))
        for wrong in (raw[:-1], raw + b"\0"):
            with self.assertRaises(Refused):
                rules.footer(wrong)

    def test_the_planted_footers_differ_where_they_say(self):
        raw = struct.pack("<QHBH", 0, 1, 0, 45) + b"\1" + bytes(32) + struct.pack("<Q", 5) + bytes(4)
        parts = [b"", raw, b""]
        late = rules.footer(mistakes.BLOCK["a time of the block a tenth of a second later"](parts, b"")[1])
        other = rules.footer(mistakes.BLOCK["another bank hash in the footer"](parts, b"")[1])
        self.assertEqual((late.bank_hash, late.time), (bytes(32), 5 + 10**8))
        self.assertEqual((other.bank_hash, other.time), (b"\1" + bytes(31), 5))

    def test_workers_must_not_share_what_one_of_them_writes(self):
        self.assertTrue(crust_replay.apart([(0, {"a", "p"}, {"a"}), (0, {"b", "p"}, {"b"})]))
        self.assertFalse(crust_replay.apart([(0, {"a", "p"}, {"a"}), (0, {"b", "a"}, {"b"})]))


def as_bytes(found):
    return found if isinstance(found, bytes) else struct.pack("<1024H", *found)


class Certificates(unittest.TestCase):
    def sign(self, secret, point):
        return bls.multiply(point, secret, bls.add2)

    @staticmethod
    def packed(point, large):
        numbers = (point[0],) if isinstance(point[0], int) else point[0][::-1]
        raw = bytearray(b"".join(n.to_bytes(48, "big") for n in numbers))
        raw[0] |= 128 | 32 * large
        return bytes(raw)

    def test_the_vectors_of_the_rfc(self):
        """RFC 9380, appendix J.10.1, the first message."""
        kept, bls.DST = bls.DST, b"QUUX-V01-CS02-with-BLS12381G2_XMD:SHA-256_SSWU_RO_"
        try:
            self.assertEqual(bls.message_point(b"")[0][0],
                             0x0141ebfbdca40eb85b87142e130ab689c673cf60f1a3e98d69335266f30d9b8d4ac44c1038e9dcdd5393faf5c41fb78a)
        finally:
            bls.DST = kept

    def test_signatures_of_several_keys(self):
        point, secrets = bls.message_point(b"vote"), (5, 77, 1234)
        keys = [bls.multiply(bls.G1, s, bls.add1) for s in secrets]
        raw = [self.packed(k, k[1] > bls.HALF) for k in keys]
        whole = self.sign(sum(secrets), point)
        signature = self.packed(whole, whole[1][1] > bls.HALF)
        self.assertTrue(bls.verify(raw, b"vote", signature))
        self.assertFalse(bls.verify(raw, b"vota", signature))
        self.assertFalse(bls.verify(raw[:2], b"vote", signature))
        self.assertFalse(bls.verify([], b"vote", signature))
        with self.assertRaises(bls.Wrong):
            bls.verify(raw, b"vote", bytes(96))
        other = bytearray(signature)
        other[0] ^= 32
        self.assertFalse(bls.verify(raw, b"vote", bytes(other)))

    def test_points_of_another_group_are_refused(self):
        x = next(x for x in range(1, 99) if pow(x**3 + 4, bls.HALF, bls.P) == 1)
        with self.assertRaises(bls.Wrong):
            bls.key(self.packed((x, 0), False))


if __name__ == "__main__":
    unittest.main()
