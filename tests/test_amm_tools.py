"""The AMM tools of the MCP server, with a made-up node. No network."""
import base64
import json
from pathlib import Path
import random
import shutil
import struct
import subprocess
import unittest
from unittest.mock import patch
import urllib.error

from studio import amm_tools as amm, hub

ROOT = Path(__file__).resolve().parents[1]
POOL = json.loads((ROOT / "site/amm-pool.json").read_text())
WALLET = "C5LMFZWbXATSxznjYEHj4q3xqq6kyuTAczAzoF4T8PKK"
HASH = "4sGjMW1sUnHzSxGspuhpqLDx6wiyjNtZAMdL4VZHirAn"
SOL, USD = ("x", "y") if POOL["x"]["symbol"] == "tSOL" else ("y", "x")


class Node:
    def __init__(self, sol=100_000 * 10**6, usd=6_000_000 * 10**6, supply=774_596 * 10**6, has=(1_000 * 10**6,) * 3, lamports=10**9):
        self.now = {SOL: sol, USD: usd, "supply": supply}
        self.has, self.lamports, self.error, self.genesis, self.asked = has, lamports, None, amm.DEVNET, []
        self.owner, self.magic = POOL["program"], b"CRUSTP01"

    def __call__(self, method, params):
        self.asked.append((method, params))
        account = lambda data, owner, lamports=1: {"data": [base64.b64encode(data).decode(), "base64"], "owner": owner, "lamports": lamports}
        if method == "getMultipleAccounts":
            keys = [POOL["x"]["mint"], POOL["y"]["mint"], POOL["vault_x"], POOL["vault_y"], POOL["shares"]]
            data = self.magic + bytes(8) + b"".join(map(amm.b58decode, keys)) + struct.pack("<QQ", self.now["x"], self.now["y"])
            value = [account(data, self.owner), account(bytes(36) + struct.pack("<Q", self.now["supply"]) + bytes(38), amm.TOKEN)]
            if len(params[0]) > 2:
                value += [None if amount is None else account(bytes(64) + struct.pack("<Q", amount) + bytes(93), amm.TOKEN) for amount in self.has]
                value.append(account(b"", amm.SYSTEM, self.lamports) if self.lamports else None)
            return {"context": {"slot": 7}, "value": value}
        return {"getGenesisHash": self.genesis, "getLatestBlockhash": {"value": {"blockhash": HASH, "lastValidBlockHeight": 9}},
                "simulateTransaction": {"value": {"err": self.error}}}[method]


class Base(unittest.TestCase):
    def setUp(self):
        self.use(Node())
        hub._TOOL_LIMITER.__init__(10_000, 60.0)
        self.addCleanup(hub._TOOL_LIMITER.__init__, 60, 60.0)

    def use(self, node):
        self.node = node
        patcher = patch.object(amm, "rpc", node)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, name, **arguments):
        status, answer = hub.mcp_handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
        self.assertEqual(status, 200)
        return answer["result"]

    def good(self, name, **arguments):
        result = self.ask(name, **arguments)
        self.assertFalse(result["isError"], result["content"])
        return result["structuredContent"]

    def refused(self, words, name, **arguments):
        result = self.ask(name, **arguments)
        self.assertTrue(result["isError"], result)
        self.assertIn(words, result["content"][0]["text"])
        self.assertNotIn("transaction_base64", json.dumps(result))

    def build(self, action, **arguments):
        return self.good("crust_amm_build", action=action, wallet=WALLET, **arguments)


class Trades(Base):
    def test_never_signed_never_sent(self):
        for action, more in (("test_tokens", {}), ("swap", {"pay": "tSOL", "amount": "5"}), ("add", {"pay": "tUSD", "amount": "5"}), ("remove", {"amount": "5"})):
            self.use(Node(has=(5 * 10**6 + 10**6 * 400,) * 3))
            out = self.build(action, **more)
            raw = base64.b64decode(out["transaction_base64"])
            self.assertEqual((out["signed"], out["sent"], raw[0], raw[1:65], raw[65]), (False, False, 1, bytes(64), 1))
            self.assertIn("not audited", out["warning"])
            self.assertTrue({method for method, _ in self.node.asked} <= {"getMultipleAccounts", "getGenesisHash", "getLatestBlockhash", "simulateTransaction"})
        self.assertNotIn("sendTransaction\"", (ROOT / "studio/amm_tools.py").read_text())

    def test_the_bytes_are_those_of_the_page(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("no Node.js")
        rng, cases = random.Random(4), []
        for number in range(120):
            wallet = next(key for key in iter(lambda: amm.b58encode(rng.randbytes(32)), None) if amm.on_curve(amm.b58decode(key)))
            has = tuple(rng.choice((None, 900 * 10**6)) for _ in range(2)) + (900 * 10**6 if number % 4 == 3 else None,)
            amount, slip = f"{rng.randrange(1, 800)}.{rng.randrange(10**6):06d}", rng.choice((1, 50, 300))
            action, pay = ("test_tokens", "swap", "add", "remove")[number % 4], rng.choice(("tSOL", "tUSD"))
            if action in ("swap", "add"):
                has = (10**15, 10**15, has[2]) if action == "add" else tuple(10**15 if name == amm._side(POOL, pay)[0] else has[at] for at, name in enumerate(("x", "y", "shares")))
            self.use(Node(rng.randrange(10**9, 10**13), rng.randrange(10**9, 10**14), rng.randrange(10**10, 10**13), has))
            arguments = {"test_tokens": {}, "swap": {"pay": pay, "amount": amount, "slippage_bps": slip}, "add": {"pay": pay, "amount": amount, "slippage_bps": slip}, "remove": {"amount": amount, "slippage_bps": slip}}[action]
            made = amm.build({"action": action, "wallet": wallet, **arguments})["transaction_base64"]
            cases.append([action, wallet, amm._side(POOL, pay)[0] == "x", amount, slip, {key: str(value) for key, value in self.node.now.items()}, [value is not None for value in has], [str(value or 0) for value in has], made])
        script = """import {readFileSync} from "node:fs";
const chain = await import("data:text/javascript;base64," + readFileSync(process.argv[1]).toString("base64")), [pool, hash, cases] = JSON.parse(readFileSync(0));
let bad = 0;
for (const [action, wallet, xFirst, text, slip, raw, open, has, want] of cases) {
  const now = Object.fromEntries(Object.entries(raw).map(([k, v]) => [k, BigInt(v)])), amount = chain.parse(text, 6), low = v => v * (10000n - BigInt(slip)) / 10000n;
  const names = ["x", "y", "shares"], mints = {x: pool.x.mint, y: pool.y.mint, shares: pool.shares}, mine = {}, [a, b] = xFirst ? ["x", "y"] : ["y", "x"];
  for (const name of names) mine[name] = await chain.walletAccount(wallet, mints[name]);
  let opens, rest;
  if (action === "test_tokens") { opens = ["x", "y"].filter(n => BigInt(has[names.indexOf(n)]) < 1000000000n); rest = opens.map(n => chain.takeTestTokens(pool, wallet, mints[n], mine[n])); }
  if (action === "swap") { opens = [b]; rest = [chain.swap(pool, wallet, mine, amount, low(chain.quoteSwap(amount, now[a], now[b]).out) || 1n, xFirst)]; }
  if (action === "add") { const w = (amount * now[b] + now[a] - 1n) / now[a], l = {[a]: amount, [b]: w + w * BigInt(slip) / 10000n + 1n}; opens = ["shares"]; rest = [chain.add(pool, wallet, mine, l.x, l.y, low(chain.quoteAdd(l.x, l.y, now).shares) || 1n)]; }
  if (action === "remove") { const q = chain.quoteRemove(amount, now); opens = ["x", "y"]; rest = [chain.remove(pool, wallet, mine, amount, low(q.x), low(q.y))]; }
  const made = chain.transaction(wallet, [chain.limit(250000), ...opens.filter(n => !open[names.indexOf(n)]).map(n => chain.openAccount(wallet, mints[n], mine[n])), ...rest], hash);
  if (Buffer.from(made).toString("base64") !== want) { bad++; if (bad < 3) console.log(action, wallet, text); }
}
console.log("bad", bad);"""
        run = subprocess.run([node, "--input-type=module", "-e", script, str(ROOT / "site/amm-chain.js")], input=json.dumps([POOL, HASH, cases]), text=True, capture_output=True)
        self.assertEqual(run.stdout.strip(), "bad 0", run.stderr)

    def test_quote(self):
        out = self.good("crust_amm_quote", pay="tSOL", amount="5")
        self.assertEqual((out["receive"], out["fee"]["amount"]), ({"token": "tUSD", "amount": "299.08509"}, "0.015"))
        self.assertEqual(out["min_receive"], "297.589664")

    def test_the_limit_of_the_agent_is_in_the_transaction(self):
        raw = base64.b64decode(self.build("swap", pay="tSOL", amount="5", min_receive="299")["transaction_base64"])
        self.assertTrue(raw.endswith(struct.pack("<BQQ", 3, 5_000_000, 299_000_000)))
        self.refused("price moved", "crust_amm_build", action="swap", wallet=WALLET, pay="tSOL", amount="5", min_receive="299.1")


class Refusals(Base):
    def test_bad_input(self):
        swap = {"action": "swap", "wallet": WALLET, "pay": "tSOL", "amount": "5"}
        for change in ({"amount": "0"}, {"amount": "-1"}, {"amount": "1e3"}, {"amount": "0.0000001"}, {"amount": 5}, {"amount": "٥"}, {"amount": "5\n"}, {"amount": None}, {"pay": "SOL"}, {"pay": ["tSOL"]},
                       {"wallet": "x"}, {"wallet": ""}, {"wallet": 1}, {"wallet": POOL["pool"]}, {"wallet": amm.SYSTEM + "1"}, {"slippage_bps": 0}, {"slippage_bps": 501}, {"slippage_bps": True}, {"slippage_bps": "50"},
                       {"min_receive": "0"}, {"action": "withdraw"}, {"action": ["swap"]}, {"program": POOL["program"]}, {"url": "https://example.com"}, {"private_key": "x"}, {"send": True}):
            with self.subTest(change=change):
                self.refused("", "crust_amm_build", **{**swap, **change})
        for arguments in ({"action": "swap", "wallet": WALLET}, {"action": "remove", "wallet": WALLET, "amount": "1", "pay": "tSOL"}, {"action": "add", "wallet": WALLET, "pay": "tSOL", "amount": "1", "min_receive": "1"}, {"action": "test_tokens", "wallet": WALLET, "amount": "1"}):
            self.refused("takes wallet", "crust_amm_build", **arguments)
        self.assertEqual([method for method, _ in self.node.asked if method != "getMultipleAccounts"], [])

    def test_the_wallet(self):
        self.use(Node(has=(None, None, None)))
        self.refused("has 0 tSOL", "crust_amm_build", action="swap", wallet=WALLET, pay="tSOL", amount="1")
        self.use(Node(lamports=0))
        self.refused("Devnet SOL", "crust_amm_build", action="swap", wallet=WALLET, pay="tSOL", amount="1")
        self.use(Node())
        self.refused("already has", "crust_amm_build", action="test_tokens", wallet=WALLET)

    def test_a_node_that_is_wrong(self):
        for change in ({"genesis": "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"}, {"owner": amm.SYSTEM}, {"magic": b"OTHERS01"}, {"error": {"InstructionError": [1, {"Custom": 103}]}}, {"error": "AccountNotFound"}):
            node = Node()
            node.__dict__.update(change)
            self.use(node)
            self.refused("", "crust_amm_build", action="swap", wallet=WALLET, pay="tSOL", amount="1")

    def test_an_empty_pool(self):
        self.use(Node(sol=0, usd=0, supply=0))
        self.refused("too small", "crust_amm_quote", pay="tSOL", amount="1")
        self.refused("too small", "crust_amm_build", action="add", wallet=WALLET, pay="tSOL", amount="1")
        self.assertIsNone(self.good("crust_amm_pool")["price"]["tUSD_per_tSOL"])

    def test_no_pool_yet(self):
        with patch.object(amm, "_config", side_effect=ValueError("The pool is not on Devnet yet.")):
            self.refused("not on Devnet yet", "crust_amm_pool")

    def test_calls_are_limited(self):
        hub._TOOL_LIMITER.__init__(2, 60.0)
        ask = lambda: hub.mcp_handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "crust_amm_pool", "arguments": {}}}, client="limited")[0]
        self.assertEqual([ask(), ask(), ask()], [200, 200, 429])


class TheNode(unittest.TestCase):
    def test_no_address_of_the_node_in_an_error(self):
        secret = "https://devnet.helius-rpc.com/?api-key=SECRET"
        with patch("studio.site_app.helius_url", return_value=secret):
            for error in (urllib.error.URLError(secret), urllib.error.HTTPError(secret, 401, secret, {}, None), urllib.error.HTTPError(secret, 429, secret, {}, None), TimeoutError(secret)):
                with patch("urllib.request.urlopen", side_effect=error), self.assertRaises(ValueError) as caught:
                    amm.rpc("getGenesisHash", [])
                self.assertNotIn("SECRET", str(caught.exception))
                self.assertIsNone(caught.exception.__cause__)

    def test_addresses(self):
        self.assertEqual(amm.program_address([b"pool", amm.b58decode(POOL["x"]["mint"]), amm.b58decode(POOL["y"]["mint"])], POOL["program"]), POOL["pool"])
        self.assertEqual(amm.program_address([b"test"], POOL["program"]), POOL["test_authority"])
        self.assertTrue(amm.on_curve(amm.b58decode(WALLET)))


if __name__ == "__main__":
    unittest.main()
