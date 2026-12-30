"""python -m unittest research/amm-pool/test_pool.py   Runs the compiled program in LiteSVM with the real SPL Token program. No network."""
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client                                                                                                       # noqa: E402
from client import TOKEN, wallet_account                                                                            # noqa: E402
from solders.account import Account                                                                                 # noqa: E402
from solders.instruction import AccountMeta, Instruction                                                            # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.litesvm import LiteSVM                                                                                 # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

PROGRAM = Pubkey(b"\7" * 32)
ACCOUNT, AMOUNT, LIMIT, MINTS, ENOUGH = 101, 102, 103, 104, 105
MAX = 2**64 - 1
key = lambda number: Keypair.from_seed(bytes([number]) * 32)


def token_account(mint, owner, amount):
    return Account(10**8, bytes(mint) + bytes(owner) + struct.pack("<Q", amount) + bytes(36) + b"\1" + bytes(56), TOKEN, False, 0)


def mint_account(supply=0, authority=None, owner=TOKEN):
    return Account(10**8, (struct.pack("<I", 1) + bytes(authority) if authority else bytes(36)) + struct.pack("<QBB", supply, 6, 1) + bytes(36), owner, False, 0)


class Model:
    """Written from the rules in the README and not from the Rust code."""

    def __init__(self):
        self.x = self.y = self.supply = 0

    def swap(self, amount, least, x_to_y):
        a, b = (self.x, self.y) if x_to_y else (self.y, self.x)
        net = amount - amount * 3 // 1000
        out = net * b // (a + net) if a + net else 0
        if not amount or not out or out >= b or a + amount > MAX:
            return AMOUNT
        if out < least:
            return LIMIT
        a, b = a + amount, b - out
        self.x, self.y = (a, b) if x_to_y else (b, a)
        return (amount, out)

    def add(self, max_x, max_y, least):
        if not self.x and not self.y:
            shares = math.isqrt(max_x * max_y) - 1000
            x, y = max_x, max_y
        else:
            everything = self.supply + 1000
            shares = min(max_x * everything // self.x, max_y * everything // self.y)
            x, y = -(-shares * self.x // everything), -(-shares * self.y // everything)
        if shares <= 0 or max(self.x + x, self.y + y, self.supply + 1000 + shares) > MAX:
            return AMOUNT
        if shares < least:
            return LIMIT
        self.x, self.y, self.supply = self.x + x, self.y + y, self.supply + shares
        return (x, y, shares)

    def remove(self, shares, least_x, least_y):
        everything = self.supply + 1000
        x, y = shares * self.x // everything, shares * self.y // everything
        if shares > self.supply or not x or not y:
            return AMOUNT
        if x < least_x or y < least_y:
            return LIMIT
        self.x, self.y, self.supply = self.x - x, self.y - y, self.supply - shares
        return (x, y)


class World:
    def __init__(self, funds=10**15, elf="crust_pool_test.so"):
        self.vm = LiteSVM().with_blockhash_check(False).with_sigverify(True)
        path = Path(os.environ["CRUST_POOL_CANDIDATE_ELF"]) if os.environ.get("CRUST_POOL_CANDIDATE_ELF") else HERE / "artifacts" / elf
        self.vm.add_program(PROGRAM, path.read_bytes())
        self.a, self.b, self.thief = key(1), key(2), key(3)
        self.pool = client.Pool(PROGRAM, key(10).pubkey(), key(11).pubkey())
        for mint in (self.pool.x, self.pool.y):
            self.vm.set_account(mint, mint_account(min(funds * 3, MAX), client.test_authority(PROGRAM)))
        for who in (self.a, self.b, self.thief):
            self.vm.airdrop(who.pubkey(), 10**11)
            for mint in (self.pool.x, self.pool.y):
                self.vm.set_account(wallet_account(who.pubkey(), mint), token_account(mint, who.pubkey(), funds))
        self.units, self.count = {}, 0

    def send(self, who, *instructions, more=()):
        """0 if it went through, the program's own code, or the name of another error."""
        self.count += 1
        nonce = Instruction(Pubkey.from_string("ComputeBudget111111111111111111111111111111"), b"\2" + struct.pack("<I", 400_000 + self.count % 1_000_000), [])
        answer = self.vm.send_transaction(Transaction([who, *more], Message([nonce, *instructions], who.pubkey()), self.vm.latest_blockhash()))
        self.last = answer
        if not hasattr(answer, "err"):
            return 0
        found = answer.err()
        inner = getattr(found, "err", found)
        inner = inner() if callable(inner) else inner
        code = getattr(inner, "code", None)
        return code if code else "in use" if code == 0 else str(inner)                                     # the system program's "in use" has number 0

    def open(self):
        assert self.send(self.a, self.pool.create(self.a.pubkey())) == 0, self.last
        for who in (self.a, self.b, self.thief):
            assert self.send(who, client.open_account(who.pubkey(), who.pubkey(), self.pool.shares)) == 0
        return self

    def tokens(self, address):
        return struct.unpack_from("<Q", bytes(self.vm.get_account(address).data), 64)[0]

    def has(self, who):
        return tuple(self.tokens(wallet_account(who.pubkey(), mint)) for mint in (self.pool.x, self.pool.y, self.pool.shares))

    def kept(self):
        pool = client.reserves(bytes(self.vm.get_account(self.pool.key).data))
        return (*pool, struct.unpack_from("<Q", bytes(self.vm.get_account(self.pool.shares).data), 36)[0])

    def vaults(self):
        return self.tokens(self.pool.vault_x), self.tokens(self.pool.vault_y)


class Numbers(unittest.TestCase):
    def walk(self, seed, steps, funds):
        rng, world, model = random.Random(seed), World(funds).open(), Model()
        everything = tuple(sum(world.has(who)[i] for who in (world.a, world.b, world.thief)) for i in (0, 1))
        size = lambda top: min(top, rng.choice((0, 1, rng.randrange(1, 1_000), rng.randrange(1, max(2, top // 10**6)), rng.randrange(1, max(2, top // 100)), rng.randrange(1, max(2, top // 3)), top)))
        good = {"add": 0, "remove": 0, "swap": 0}
        for _ in range(steps):
            who, before, kept = rng.choice((world.a, world.b)), None, world.kept()
            before = world.has(who)
            what = "add" if not model.supply else rng.choices(("add", "remove", "swap"), (4, 2, 6))[0]
            if what == "add":
                numbers = (size(before[0]), size(before[1]), rng.choice((0, 0, 0, 1, size(before[0]))))
                want, got = model.add(*numbers), world.send(who, world.pool.add(who.pubkey(), *numbers))
                change = (lambda x, y, s: (-x, -y, s))(*want) if type(want) is tuple else None
            elif what == "remove":
                numbers = (size(before[2]), rng.choice((0, 0, 0, 1, size(before[0]))), 0)
                want, got = model.remove(*numbers), world.send(who, world.pool.remove(who.pubkey(), *numbers))
                change = (*want, -numbers[0]) if type(want) is tuple else None
            else:
                numbers = (size(before[0]), rng.choice((0, 0, 0, 1, size(before[1]))), rng.random() < .5)
                numbers = (min(numbers[0], before[0 if numbers[2] else 1]), *numbers[1:])
                want, got = model.swap(*numbers), world.send(who, world.pool.swap(who.pubkey(), *numbers))
                change = ((-want[0], want[1], 0) if numbers[2] else (want[1], -want[0], 0)) if type(want) is tuple else None
            self.assertEqual(got, want if change is None else 0, (what, numbers, kept, world.last))
            after = world.has(who)
            self.assertEqual(tuple(b - a for a, b in zip(before, after)), change or (0, 0, 0), (what, numbers))
            self.assertEqual(world.kept(), (model.x, model.y, model.supply))
            self.assertEqual(world.vaults(), (model.x, model.y))
            if change:
                good[what] += 1
                # The value of one share never falls, whatever anybody does. After a swap the product alone says it.
                (x, y, s), (nx, ny, ns) = kept, world.kept()
                self.assertGreaterEqual(nx * ny * (s + 1000) ** 2, x * y * (ns + 1000) ** 2)
        self.assertEqual(tuple(sum(world.has(who)[i] for who in (world.a, world.b, world.thief)) + world.vaults()[i] for i in (0, 1)), everything)
        return good

    def test_random_walks_match_the_model(self):
        total = {"add": 0, "remove": 0, "swap": 0}
        for seed, funds in enumerate((5_000, 10**9, 10**15, 6 * 10**18, 10**12, 10**6)):
            for name, count in self.walk(seed, 1_000, funds).items():
                total[name] += count
        self.assertGreater(min(total.values()), 150, total)

    def test_the_swap_is_that_of_the_arena(self):
        spec = importlib.util.spec_from_file_location("oracle", HERE.parents[1] / "benchmarks/amm-arena/oracle.py")
        oracle = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(oracle)
        rng, model = random.Random(5), Model()
        for _ in range(5_000):
            model.x, model.y = (int(2 ** rng.uniform(1, 62)) for _ in "xy")
            x, y, amount, tag = model.x, model.y, int(2 ** rng.uniform(0, 61)), rng.choice((1, 2))
            code, state = arena(oracle, x, y, amount, tag)
            got = model.swap(amount, 0, tag == 1)
            self.assertEqual(state if code == 0 else None, (model.x, model.y) if type(got) is tuple else None, (x, y, amount, tag, code, got))

    def test_the_page_counts_like_the_program(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("no Node.js")
        rng, cases = random.Random(9), []
        for _ in range(4_000):
            x, y, supply, a, b = (int(2 ** rng.uniform(0, 60)) for _ in range(5))
            model = Model()
            model.x, model.y, model.supply = x, y, supply
            tag = rng.choice(("swap", "add", "remove"))
            got = {"swap": lambda: model.swap(a, 0, True), "add": lambda: model.add(a, b, 0), "remove": lambda: model.remove(a, 0, 0)}[tag]()
            cases.append([tag, *map(str, (x, y, supply, a, b)), list(map(str, got)) if type(got) is tuple else None])
        script = """import {readFileSync} from "node:fs";
const chain = await import("data:text/javascript;base64," + readFileSync(process.argv[1]).toString("base64"));
let bad = 0;
for (const [tag, x, y, supply, a, b, want] of JSON.parse(readFileSync(0))) {
  const pool = {x: BigInt(x), y: BigInt(y), supply: BigInt(supply)}, [A, B] = [BigInt(a), BigInt(b)];
  const q = tag === "swap" ? chain.quoteSwap(A, pool.x, pool.y) : tag === "add" ? chain.quoteAdd(A, B, pool) : chain.quoteRemove(A, pool);
  const got = q && (tag === "swap" ? [A, q.out] : tag === "add" ? [q.x, q.y, q.shares] : [q.x, q.y]).map(String);
  if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; if (bad < 4) console.log(tag, x, y, supply, a, b, want, got); }
}
console.log("bad", bad);"""
        run = subprocess.run([node, "--input-type=module", "-e", script, str(HERE.parents[1] / "site/amm-chain.js")], input=json.dumps(cases), text=True, capture_output=True)
        self.assertEqual(run.stdout.strip(), "bad 0", run.stderr)


def arena(oracle, x, y, amount, tag):
    try:
        code, state, _ = oracle.process((1, x, y), tag, amount, 0)
    except oracle.Abort:
        return -1, None
    return code, state[1:]


class Attacks(unittest.TestCase):
    def setUp(self):
        self.world = World().open()
        self.pool, self.a, self.b, self.thief = self.world.pool, self.world.a, self.world.b, self.world.thief
        self.assertEqual(self.world.send(self.a, self.pool.add(self.a.pubkey(), 10**12, 5 * 10**12)), 0)

    def refused(self, who, instruction, code=None, more=()):
        before = self.world.kept(), self.world.vaults(), [self.world.has(one) for one in (self.a, self.b, self.thief)]
        got = self.world.send(who, instruction, more=more)
        self.assertNotEqual(got, 0)
        if code is not None:
            self.assertEqual(got, code, self.world.last)
        self.assertEqual((self.world.kept(), self.world.vaults(), [self.world.has(one) for one in (self.a, self.b, self.thief)]), before)

    def swapped(self, instruction, changes):
        metas = list(instruction.accounts)
        for at, key_ in changes.items():
            metas[at] = AccountMeta(key_, metas[at].is_signer, metas[at].is_writable)
        return Instruction(instruction.program_id, instruction.data, metas)

    def test_every_account_of_the_pool_is_checked(self):
        thief = self.thief.pubkey()
        other = client.Pool(PROGRAM, key(20).pubkey(), key(21).pubkey())
        forged = Pubkey(b"\x55" * 32)
        good = self.world.vm.get_account(self.pool.key)
        self.world.vm.set_account(forged, Account(10**9, bytes(good.data), thief, False, 0))
        own = {mint: Pubkey(bytes([n]) * 32) for n, mint in ((0x61, self.pool.x), (0x62, self.pool.y))}
        for mint, address in own.items():
            self.world.vm.set_account(address, token_account(mint, thief, 10**12))
        fake_shares = Pubkey(b"\x63" * 32)
        self.world.vm.set_account(fake_shares, mint_account(1, thief))
        swap, add, remove = self.pool.swap(thief, 1_000, 1, True), self.pool.add(thief, 1_000, 5_000), self.pool.remove(thief, 10, 0, 0)
        for instruction in (swap, add, remove):
            for wrong in (forged, other.key, self.pool.vault_x, self.pool.shares, PROGRAM):
                self.refused(self.thief, self.swapped(instruction, {1: wrong}), ACCOUNT)
            for at, wrong in ((2, own[self.pool.x]), (3, own[self.pool.y]), (2, self.pool.vault_y), (3, self.pool.vault_x)):
                self.refused(self.thief, self.swapped(instruction, {at: wrong}), ACCOUNT)
        for instruction in (add, remove):
            self.refused(self.thief, self.swapped(instruction, {4: fake_shares}), ACCOUNT)
            self.refused(self.thief, self.swapped(instruction, {4: self.pool.x}), ACCOUNT)

    def test_nobody_can_use_the_tokens_of_others(self):
        thief, victim = self.thief.pubkey(), self.a.pubkey()
        self.refused(self.thief, self.swapped(self.pool.swap(thief, 1_000, 1, True), {4: wallet_account(victim, self.pool.x)}))
        self.refused(self.thief, self.swapped(self.pool.remove(thief, 1_000), {7: wallet_account(victim, self.pool.shares)}))
        self.refused(self.thief, self.swapped(self.pool.add(thief, 1_000, 5_000), {5: wallet_account(victim, self.pool.x)}))
        # The pool pays itself: its own vaults are not a wallet.
        self.refused(self.thief, self.swapped(self.pool.swap(thief, 1_000, 1, True), {4: self.pool.vault_x}))
        self.refused(self.thief, self.swapped(self.pool.add(thief, 1_000, 5_000), {5: self.pool.vault_x, 6: self.pool.vault_y}))
        # The victim does not sign.
        for instruction in (self.pool.swap(victim, 1_000, 1, True), self.pool.remove(victim, 1_000), self.pool.add(victim, 1_000, 5_000)):
            metas = [AccountMeta(meta.pubkey, False, meta.is_writable) for meta in instruction.accounts]
            self.refused(self.thief, Instruction(PROGRAM, instruction.data, metas))

    def test_more_shares_than_there_are(self):
        self.refused(self.a, self.pool.remove(self.a.pubkey(), self.world.kept()[2] + 1), AMOUNT)
        self.refused(self.thief, self.pool.remove(self.thief.pubkey(), 10**6))

    def test_wrong_wallet_accounts(self):
        thief = self.thief.pubkey()
        self.refused(self.thief, self.swapped(self.pool.swap(thief, 1_000, 1, True), {4: wallet_account(thief, self.pool.y)}))
        self.refused(self.thief, self.swapped(self.pool.swap(thief, 1_000, 1, True), {5: wallet_account(thief, self.pool.x)}))
        self.refused(self.thief, self.swapped(self.pool.swap(thief, 1_000, 1, True), {6: PROGRAM}))

    def test_a_program_that_pretends_to_be_the_token_program(self):
        for instruction, at in ((self.pool.swap(self.thief.pubkey(), 1_000, 1, True), 6), (self.pool.add(self.thief.pubkey(), 1_000, 5_000), 8)):
            self.refused(self.thief, self.swapped(instruction, {at: client.SYSTEM}))

    def test_read_only_pool(self):
        instruction = self.pool.swap(self.thief.pubkey(), 1_000, 1, True)
        metas = [AccountMeta(meta.pubkey, meta.is_signer, meta.is_writable and meta.pubkey != self.pool.key) for meta in instruction.accounts]
        self.refused(self.thief, Instruction(PROGRAM, instruction.data, metas), ACCOUNT)

    def test_a_pool_is_made_once_and_in_one_order(self):
        self.refused(self.thief, self.pool.create(self.thief.pubkey()), "in use")
        turned = client.Pool(PROGRAM, self.pool.x, self.pool.y)
        turned.x, turned.y = turned.y, turned.x
        self.refused(self.thief, turned.create(self.thief.pubkey()), MINTS)
        turned.x = turned.y
        self.refused(self.thief, turned.create(self.thief.pubkey()), MINTS)

    def test_other_mints_are_refused(self):
        token_2022 = Pubkey.from_string("TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")
        for n, account in enumerate((mint_account(1, owner=token_2022), token_account(self.pool.x, self.a.pubkey(), 1), Account(10**8, bytes(82), TOKEN, False, 0))):
            odd = Pubkey(bytes([0x70 + n]) * 32)
            self.world.vm.set_account(odd, account)
            self.refused(self.thief, client.Pool(PROGRAM, odd, self.pool.x).create(self.thief.pubkey()), MINTS)

    def test_lamports_sent_ahead_do_not_block_a_pool(self):
        mint = key(30).pubkey()
        self.world.vm.set_account(mint, mint_account(5, self.a.pubkey()))
        pool = client.Pool(PROGRAM, mint, self.pool.x)
        for address, lamports in ((pool.key, 900_000), (pool.vault_x, 10**9), (pool.shares, 890_880)):
            self.world.vm.airdrop(address, lamports)
        self.assertEqual(self.world.send(self.b, pool.create(self.b.pubkey())), 0, self.world.last)

    def test_a_gift_to_a_vault_changes_no_price(self):
        before = self.world.kept()
        gift = Instruction(TOKEN, struct.pack("<BQ", 3, 10**9), [AccountMeta(wallet_account(self.b.pubkey(), self.pool.x), False, True), AccountMeta(self.pool.vault_x, False, True), AccountMeta(self.b.pubkey(), True, False)])
        self.assertEqual(self.world.send(self.b, gift), 0)
        self.assertEqual(self.world.kept(), before)
        self.assertEqual(self.world.send(self.a, self.pool.swap(self.a.pubkey(), 10**6, 1, True)), 0)

    def test_the_first_deposit_cannot_rob_the_second(self):
        world = World().open()
        self.assertEqual(world.send(world.thief, world.pool.add(world.thief.pubkey(), 1_001, 1_001)), 0)
        # The thief pushes the reserves up by trading with the few shares that exist, then the victim deposits.
        for _ in range(5):
            world.send(world.thief, world.pool.swap(world.thief.pubkey(), 10**9, 1, True))
            world.send(world.thief, world.pool.swap(world.thief.pubkey(), 10**9, 1, False))
        x, y, _ = world.kept()
        before = world.has(world.b)
        self.assertEqual(world.send(world.b, world.pool.add(world.b.pubkey(), x * 100, y * 100)), 0)
        paid = [a - b for a, b in zip(before, world.has(world.b))]
        self.assertEqual(world.send(world.b, world.pool.remove(world.b.pubkey(), world.has(world.b)[2])), 0)
        lost = [(a - b) / p for a, b, p in zip(before, world.has(world.b), paid)]
        self.assertLess(max(lost), .001)

    def test_bytes_that_are_no_instruction(self):
        good = self.pool.swap(self.thief.pubkey(), 1_000, 1, True)
        for data in (b"", b"\3", bytes(good.data)[:-1], bytes(good.data) + b"\0", b"\x09" + bytes(16), b"\1" + bytes(16), b"\0\0"):
            self.refused(self.thief, Instruction(PROGRAM, data, good.accounts))
        for count in range(len(good.accounts)):
            self.refused(self.thief, Instruction(PROGRAM, good.data, good.accounts[:count]))

    def test_all_shares_out_and_a_new_start(self):
        world = self.world
        self.assertEqual(world.send(self.a, self.pool.remove(self.a.pubkey(), world.has(self.a)[2])), 0)
        x, y, supply = world.kept()
        self.assertEqual(supply, 0)
        self.assertTrue(0 < x < 1_000 and 0 < y < 3_000)
        self.assertEqual(world.send(self.b, self.pool.add(self.b.pubkey(), 10**9, 10**10)), 0, world.last)

    def test_test_tokens(self):
        world, thief = self.world, self.thief.pubkey()
        account = wallet_account(thief, self.pool.x)
        self.refused(self.thief, client.test_tokens(PROGRAM, thief, self.pool.x), ENOUGH)
        world.vm.set_account(account, token_account(self.pool.x, thief, 400))
        self.assertEqual(world.send(self.thief, client.test_tokens(PROGRAM, thief, self.pool.x)), 0)
        self.assertEqual(world.tokens(account), 10**9)
        self.refused(self.thief, client.test_tokens(PROGRAM, thief, self.pool.x), ENOUGH)
        # It cannot make shares of a pool.
        self.refused(self.thief, client.test_tokens(PROGRAM, thief, self.pool.shares))
        self.refused(self.thief, self.swapped(client.test_tokens(PROGRAM, thief, self.pool.x), {2: wallet_account(self.b.pubkey(), self.pool.x)}), ACCOUNT)


if __name__ == "__main__":
    unittest.main()
