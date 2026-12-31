"""The example agent against a server that lies. No network."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent                                                                                                        # noqa: E402
import client                                                                                                       # noqa: E402
from solders.instruction import AccountMeta, Instruction                                                            # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

ME, THIEF = (Keypair.from_seed(bytes([n]) * 32).pubkey() for n in (1, 2))
POOL, SIDE = agent.POOL, agent.SOL_IS_X
SOL, USD, SHARES = 100_000 * 10**6, 6_000_000 * 10**6, 774_596 * 10**6
NOW = (SOL, USD, SHARES) if SIDE else (USD, SOL, SHARES)
FAIR = 4_985_000 * USD // (SOL + 4_985_000)
xy = lambda sol, usd: (sol, usd) if SIDE else (usd, sol)
swap = lambda who=ME, amount=5_000_000, least=FAIR * 995 // 1000, side=SIDE, pool=POOL: pool.swap(who, amount, least, side)


def with_accounts(one, **changes):
    return Instruction(one.program_id, bytes(one.data), [AccountMeta(changes.get(f"at{n}", meta.pubkey), meta.is_signer, meta.is_writable) for n, meta in enumerate(one.accounts)])


class Lies(unittest.TestCase):
    def look(self, *instructions, payer=ME, action="swap", pay="tSOL", amount=5_000_000):
        agent.check(Transaction.new_unsigned(Message(list(instructions), payer)), ME, action, pay, amount, NOW)

    def refused(self, *instructions, **more):
        with self.assertRaises(SystemExit):
            self.look(*instructions, **more)

    def test_honest_orders(self):
        self.look(swap())
        self.look(client.open_account(ME, ME, POOL.y), swap())
        self.look(client.test_tokens(POOL.program, ME, POOL.x), client.test_tokens(POOL.program, ME, POOL.y), action="test_tokens")
        self.look(POOL.add(ME, *xy(5_000_000, 301_000_000), 5_000_000 * SHARES // SOL * 995 // 1000), action="add")
        self.look(POOL.remove(ME, 5_000_000, *(5_000_000 * side // SHARES * 995 // 1000 for side in NOW[:2])), action="remove")

    def test_lies(self):
        send = Instruction(client.SYSTEM, struct.pack("<IQ", 2, 10**9), [AccountMeta(ME, True, True), AccountMeta(THIEF, False, True)])
        token = Instruction(client.TOKEN, struct.pack("<BQ", 3, 10**9), [AccountMeta(client.wallet_account(ME, POOL.x), False, True), AccountMeta(client.wallet_account(THIEF, POOL.x), False, True), AccountMeta(ME, True, False)])
        tip = Instruction(Pubkey.from_string(agent.BUDGET), struct.pack("<BQ", 3, 10**9), [])
        for name, instructions in (("lamports", (swap(), send)), ("tokens", (swap(), token)), ("priority fee", (tip, swap())), ("twice", (swap(), swap())), ("nothing", (client.open_account(ME, ME, POOL.y),)),
                                   ("account for the thief", (client.open_account(ME, THIEF, POOL.y), swap())), ("payout to the thief", (with_accounts(swap(), at5=client.wallet_account(THIEF, POOL.y if SIDE else POOL.x)),)),
                                   ("amount", (swap(amount=6_000_000),)), ("limit", (swap(least=FAIR * 98 // 100),)), ("direction", (swap(side=not SIDE),)), ("action", (POOL.remove(ME, 5_000_000),)),
                                   ("other pool", (swap(pool=client.Pool(POOL.program, POOL.x, THIEF)),)), ("other program", (swap(pool=client.Pool(THIEF, POOL.x, POOL.y)),))):
            with self.subTest(name):
                self.refused(*instructions)
        self.refused(swap(), payer=THIEF)
        shares, back = 5_000_000 * SHARES // SOL, [5_000_000 * side // SHARES for side in NOW[:2]]
        for limits in ((*xy(5_000_000, 310_000_000), shares), (*xy(6_000_000, 301_000_000), shares), (*xy(5_000_000, 301_000_000), shares * 9 // 10)):
            self.refused(POOL.add(ME, *limits), action="add")
        self.refused(POOL.remove(ME, 5_000_000, 1, back[1]), action="remove")
        self.refused(with_accounts(POOL.remove(ME, 5_000_000, *back), at5=client.wallet_account(THIEF, POOL.x)), action="remove")
        self.refused(client.test_tokens(POOL.program, THIEF, POOL.x), action="test_tokens", payer=THIEF)

    def test_the_agent_knows_the_deployed_pool(self):
        page = (Path(__file__).resolve().parents[2] / "site/amm-pool.json").read_text()
        for key in (POOL.program, POOL.key, POOL.x, POOL.y, POOL.shares):
            self.assertIn(str(key), page)


if __name__ == "__main__":
    unittest.main()
