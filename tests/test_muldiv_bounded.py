"""Quotient-bounded muldiv: the specialized path vs the general path.

The shared draft/arena expression lowering (compiler/sbpf_draft_amm.py)
lowers a general muldiv(a, b, d) through a guarded fast path when the
runtime operands satisfy a <= d, a < 2^41 and d < 2^43, and through the
general 128-bit path otherwise. This suite proves the two paths are one
function:

* the decomposition identity is checked against exact floor division
  over boundary-heavy and randomized in-bounds inputs, with every
  intermediate asserted to fit u64 (the reason the bounds suffice);
* both compiled images (specialization on/off via the documented
  BOUNDED_MULDIV knob) run the frozen Arena corpus, the boundary
  fixtures and crafted precondition-edge swaps in LiteSVM and must
  agree on success, error code, log numbers and post-state everywhere;
* the off image is byte-identical to the pre-specialization candidate,
  so the general path itself is untouched;
* the on image is strictly cheaper on in-bounds swaps.
"""
import hashlib
import importlib.util
import random
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmarks" / "amm-arena"))

import oracle  # noqa: E402
import compiler.sbpf_draft_amm as dm  # noqa: E402
from compiler.sbpf_arena_amm import compile_arena_amm  # noqa: E402
from compiler.sbpf_draft_amm import compile_draft_amm  # noqa: E402
import native.draft_amm_reference as ref  # noqa: E402

ARENA_SRC = (ROOT / "native" / "examples" / "arena_amm.crust").read_text(encoding="utf-8")
DRAFT_SRC = (ROOT / "native" / "examples" / "draft_amm.crust").read_text(encoding="utf-8")
U = (1 << 64) - 1
CHUNK = dm.BOUNDED_CHUNK
A_LIM = 1 << dm.BOUNDED_A_BITS
D_LIM = 1 << dm.BOUNDED_D_BITS

# The pre-specialization Arena candidate (parent branch receipt
# benchmarks/amm-arena/results/crust-local-vm.json).
BASELINE_ELF_SHA256 = "052fec90400b4fe094b243e0648cbe7b62e322a4a53f45b44354639ce4fd922f"
BASELINE_ELF_BYTES = 5424


def bounded_decomposition(a, b, d):
    """The emitted fast path, transcribed: returns (result, widest)."""
    bq, br = divmod(b, d)
    ah, al = divmod(a, 1 << CHUNK)
    fh, fm = divmod(ah * br, d)
    e = (fm << CHUNK) + al * br
    widest = max(a * bq, ah * br, fm << CHUNK, al * br, e, fh << CHUNK)
    return a * bq + (fh << CHUNK) + e // d, widest


def in_bounds(a, d):
    return a <= d and a < A_LIM and d < D_LIM


class IdentityTest(unittest.TestCase):
    def check(self, a, b, d):
        self.assertTrue(in_bounds(a, d), (a, d))
        got, widest = bounded_decomposition(a, b, d)
        self.assertEqual(got, (a * b) // d, (a, b, d))
        self.assertLessEqual(widest, U, (a, b, d))
        # a <= d bounds the quotient by b: the overflow reject of the
        # general path is unreachable on the fast path.
        self.assertLessEqual(got, b, (a, b, d))

    def test_boundary_grid(self):
        a_edges = [0, 1, 2, (1 << CHUNK) - 1, 1 << CHUNK, (1 << CHUNK) + 1,
                   10**11, A_LIM - 1]
        d_edges = [1, 2, 3, 1000, (1 << 32) - 1, 1 << 32, 10**12,
                   5 * 10**12, D_LIM - 1]
        b_edges = [0, 1, 2, 999, 10**12, 5 * 10**12, (1 << 63) - 1, U]
        for a in a_edges:
            for d in d_edges:
                if not in_bounds(a, d):
                    continue
                for b in b_edges:
                    self.check(a, b, d)

    def test_structured_edges(self):
        cases = [
            (0, U, 1),                    # a = 0
            (1, U, 1),                    # a = d = 1, quotient = b = U
            (7, U, 7),                    # a = d, quotient = b exactly
            (A_LIM - 1, U, D_LIM - 1),    # both bounds at their maxima
            (A_LIM - 1, D_LIM - 2, D_LIM - 1),  # ah*br just under 2^64
            (10**11, 5 * 10**12, 10**12 + 10**11),  # corpus-shaped
            (1, U, 2),                    # bq ~ 2^63, a*bq ~ 2^63
            (3, (1 << 63) + 5, 3),        # a = d small, b past 2^63
        ]
        for a, b, d in cases:
            self.check(a, b, d)
        # b an exact multiple of d (br = 0) and a an exact multiple of
        # the chunk (al = 0) are identities the split must not disturb.
        self.check(1 << CHUNK, 7 * (D_LIM - 1), D_LIM - 1)
        self.check(A_LIM - 1, 0, D_LIM - 1)

    def test_randomized(self):
        rng = random.Random(20261225)
        for _ in range(60_000):
            d = rng.choice([rng.randint(1, D_LIM - 1),
                            rng.randint(D_LIM - 10**6, D_LIM - 1),
                            rng.randint(1, 10**6)])
            a = rng.choice([rng.randint(0, min(d, A_LIM - 1)),
                            rng.randint(max(0, A_LIM - 10**6), A_LIM - 1) if d >= A_LIM - 10**6 else 0,
                            d, d - 1 if d > 1 else 0])
            if not in_bounds(a, d):
                continue
            b = rng.choice([rng.getrandbits(rng.randint(0, 64)),
                            rng.randint(0, 10**13), U, U - rng.randint(0, 10**6)])
            self.check(a, b, d)


def compile_pair():
    """(arena_on, arena_off, draft_on, draft_off) images."""
    try:
        dm.BOUNDED_MULDIV = False
        arena_off = compile_arena_amm(ARENA_SRC)
        draft_off = compile_draft_amm(DRAFT_SRC)
        dm.BOUNDED_MULDIV = True
        arena_on = compile_arena_amm(ARENA_SRC)
        draft_on = compile_draft_amm(DRAFT_SRC)
    finally:
        dm.BOUNDED_MULDIV = True
    return arena_on, arena_off, draft_on, draft_off


@unittest.skipUnless(importlib.util.find_spec("solders"),
                     "solders (LiteSVM) not installed")
class VmDifferentialTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arena_on, cls.arena_off, cls.draft_on, cls.draft_off = compile_pair()

    def test_general_path_untouched(self):
        self.assertEqual(len(self.arena_off), BASELINE_ELF_BYTES)
        self.assertEqual(hashlib.sha256(self.arena_off).hexdigest(),
                         BASELINE_ELF_SHA256)

    def test_corpus_and_fixtures_agree(self):
        import replay
        try:
            dm.BOUNDED_MULDIV = True
            on = replay.run()
            dm.BOUNDED_MULDIV = False
            off = replay.run()
        finally:
            dm.BOUNDED_MULDIV = True
        self.assertEqual(on["failures"], [])
        self.assertEqual(off["failures"], [])
        keys = ("name", "ok", "code", "numbers", "state")
        strip = lambda rs: [{k: r.get(k) for k in keys} for r in rs]  # noqa: E731
        self.assertEqual(strip(on["records"]), strip(off["records"]))
        self.assertLess(on["measurements"]["swap_cu"]["mean"],
                        off["measurements"]["swap_cu"]["mean"])
        self.assertLess(
            on["measurements"]["swap_cu_without_log_syscalls"]["mean"],
            off["measurements"]["swap_cu_without_log_syscalls"]["mean"])

    def arena_pair(self):
        import replay
        return replay.Harness(self.arena_on), replay.Harness(self.arena_off)

    def check_arena_swap(self, state, tag, amount, minimum=0):
        """Both images and the oracle must agree on one crafted call."""
        hs = self.arena_pair()
        results = []
        for h in hs:
            h.set_pool(struct.pack("<3Q", *state))
            got = h.call(tag, amount, minimum)
            results.append((got["ok"], got["code"], got["numbers"], h.state()))
        self.assertEqual(results[0], results[1], (state, tag, amount))
        try:
            code, want_state, want_numbers = oracle.process(state, tag, amount, minimum)
            want = (code == 0, None if code == 0 else code, want_numbers,
                    tuple(want_state))
        except oracle.Abort:
            want = None
        if want is not None:
            self.assertEqual(results[0], want, (state, tag, amount))
        return results[0]

    def test_precondition_edges(self):
        big = (1, 10**12, 5 * 10**12)
        # net just below 2^41 (fast path) and just above it (fallback):
        # amount 2_204_000_000_000 -> net 2_197_388_000_000 < 2^41;
        # amount 2_206_000_000_000 -> net 2_199_382_000_000 > 2^41.
        for amount, net in ((2_204_000_000_000, 2_197_388_000_000),
                            (2_206_000_000_000, 2_199_382_000_000)):
            fee = amount * 3 // 1000
            self.assertEqual(amount - fee, net)
            self.assertEqual(net < A_LIM, amount < 2_205_000_000_000)
            self.check_arena_swap(big, 1, amount)
        # d just below 2^43 (fast path: reserve_in = 2^43 - 2, net = 1)
        # and at 2^43 (fallback: reserve_in = 2^43 - 1, net = 1).
        self.check_arena_swap((1, D_LIM - 2, 10**13), 1, 1)
        self.check_arena_swap((1, D_LIM - 1, 10**13), 1, 1)
        self.check_arena_swap((1, D_LIM + 10**6, 10**13), 1, 1)
        # a == d exactly (reserve_in = 0): the quote is reserve_out
        # itself, refused as NO_LIQUIDITY by both images and the oracle.
        got = self.check_arena_swap((1, 0, 12345), 1, 100)
        self.assertEqual(got[1], oracle.NO_LIQUIDITY)
        # Huge multiplier on the fast path: q = floor(U / 2) with a = 1.
        got = self.check_arena_swap((1, 1, U), 1, 1)
        self.assertEqual(got[2], (1, U // 2, 2, U - U // 2, 0))
        # Corpus-shaped controls in both directions.
        self.check_arena_swap(big, 1, 50_000_000_000)
        self.check_arena_swap(big, 2, 50_000_000_000)

    def test_fast_path_is_cheaper(self):
        hs = self.arena_pair()
        cus = []
        for h in hs:
            h.set_pool(struct.pack("<3Q", 1, 10**12, 5 * 10**12))
            cus.append(h.call(1, 50_000_000_000, 0)["cu"])
        self.assertLess(cus[0], cus[1])

    def test_draft_image_differential(self):
        from solders.account import Account
        from solders.instruction import AccountMeta, Instruction
        from solders.keypair import Keypair
        from solders.litesvm import LiteSVM
        from solders.pubkey import Pubkey
        from solders.transaction import Transaction
        from solders.transaction_metadata import TransactionMetadata
        from native.draft_amm_replay import SPEC_PROGRAM_ID, _custom_code

        def runner(elf):
            vm = LiteSVM()
            payer = Keypair.from_seed(bytes(range(32)))
            vm.airdrop(payer.pubkey(), 10**12)
            pid = Pubkey.from_string(SPEC_PROGRAM_ID)
            pool = Pubkey.from_bytes(bytes([9]) * 32)
            vm.add_program(pid, elf)

            def run(state, tag, amount):
                vm.set_account(pool, Account(10_000_000,
                                             struct.pack("<3Q", *state), pid))
                vm.expire_blockhash()
                ix = Instruction(pid, struct.pack("<3Q", tag, amount, 0),
                                 [AccountMeta(pool, False, True)])
                result = vm.send_transaction(Transaction.new_signed_with_payer(
                    [ix], payer.pubkey(), [payer], vm.latest_blockhash()))
                ok = isinstance(result, TransactionMetadata)
                got = struct.unpack("<3Q", bytes(vm.get_account(pool).data))
                return ok, 0 if ok else _custom_code(result), got

            return run

        runs = [runner(self.draft_on), runner(self.draft_off)]
        edges = [1, 2, 3, 999, 1001, (1 << 32) - 1, 1 << 32, 10**11,
                 10**12, 5 * 10**12, D_LIM - 1, D_LIM, (1 << 63) - 1, U - 1]
        cases = []
        for x in edges:
            for y in (1, 1 << 32, 5 * 10**12, U):
                for amount in (1, max(1, x // 10), x):
                    if x + amount <= U:
                        cases.append((x, y, amount))
        rng = random.Random(20261225)
        for _ in range(300):
            x = rng.choice(edges[1:] + [rng.getrandbits(rng.randint(1, 64)) or 1])
            y = rng.choice(edges[1:] + [rng.getrandbits(rng.randint(1, 64)) or 1])
            amount = rng.choice([1, rng.randrange(1, min(x, 10**15) + 1)])
            if x + amount <= U:
                cases.append((x, y, amount))
        for i, (x, y, amount) in enumerate(cases):
            tag = ref.SWAP_X_FOR_Y if i % 2 == 0 else ref.SWAP_Y_FOR_X
            state = (ref.POOL_HEADER, x, y)
            pair = [run(state, tag, amount) for run in runs]
            self.assertEqual(pair[0], pair[1], (x, y, amount, tag))
            try:
                want = ref.process(state, (tag, amount, 0))
                self.assertEqual(pair[0], (True, 0, want), (x, y, amount, tag))
            except ref.Reject as err:
                self.assertEqual(pair[0], (False, err.code, state),
                                 (x, y, amount, tag))


if __name__ == "__main__":
    unittest.main()
