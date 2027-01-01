"""Crust402: the simulator against Lean's answers, wrong rules that must be noticed, the evidence index, and the read-only tools."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from hashlib import sha256

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crust402 as c                                                        # noqa: E402
import evidence                                                             # noqa: E402
import mcp_preview as mcp                                                   # noqa: E402

RECEIPT, PAGE, SOURCE = json.loads((HERE / "receipt.json").read_text()), (HERE / "README.md").read_text(), (HERE / "crust402.py").read_text()
WRONG = {
    "nobody has to agree": ("if not r.agreed:", "if False:"),
    "a permission lasts one moment longer": ("p.expires <= r.now", "p.expires < r.now"),
    "a quote lasts one moment longer": ("q.expires <= r.now", "q.expires < r.now"),
    "any service may be paid": ("q.service != p.service or r.pay_to != q.service", "q.service != p.service"),
    "any asset will do": ("q.asset != p.asset or r.asset != q.asset", "r.asset != q.asset"),
    "a quote for nothing is fine": ("if q.amount == 0:", "if False:"),
    "more than the price is fine": ("if r.paid != q.amount:", "if r.paid < q.amount:"),
    "one less than the price is fine": ("if r.paid != q.amount:", "if r.paid > q.amount or r.paid + 1 < q.amount:"),
    "the limit for one payment is not checked": ("if p.most < r.paid:", "if False:"),
    "a quote can be paid twice": ("x.quote.id == q.id or x.transfer == r.transfer", "x.transfer == r.transfer"),
    "one transfer pays two quotes": ("x.quote.id == q.id or x.transfer == r.transfer", "x.quote.id == q.id"),
    "one more than the permission": ("if s.remaining < r.paid:", "if s.remaining + 1 < r.paid:"),
    "the payer may owe": ("if s.source < r.paid:", "if False:"),
    "numbers wrap around": ("s.destination + r.paid >= U64 or", "s.destination + r.paid > U64 or"),
    "the permission is not used up": ("s.remaining - r.paid, s.nonce + 1", "s.remaining, s.nonce + 1"),
    "a receipt for something else will do": ("all(x.quote != quote for x in s.receipts)", "all(x.quote.id != quote.id for x in s.receipts)"),
    "delivered as often as asked": ("14 if quote in s.delivered else 0", "0"),
}


def events_hash(scope):
    lines = [line for n in range(c.RUNS) for line in scope["lines"](scope["made_up_run"](n))]
    return sha256("\n".join(lines).encode()).hexdigest()


class Simulator(unittest.TestCase):
    def test_same_as_the_recorded_answers_of_lean(self):
        self.assertEqual(events_hash(vars(c)), RECEIPT["events_sha256"])
        self.assertEqual((RECEIPT["different"], set(RECEIPT["answers"])), (0, set(c.REASONS)))

    def test_wrong_rules_are_noticed(self):
        missed = []
        for title, (right, wrong) in WRONG.items():
            self.assertEqual(SOURCE.count(right), 1, title)
            scope = {"__name__": "wrong", "__file__": str(HERE / "crust402.py")}
            sys.modules.setdefault("wrong", sys)                            # dataclasses look their module up
            exec(compile(SOURCE.replace(right, wrong), "wrong", "exec"), scope)
            if events_hash(scope) == RECEIPT["events_sha256"]:
                missed.append(title)
        self.assertEqual(missed, [])

    @unittest.skipUnless(shutil.which("lean"), "lean is not here, and that is not a pass")
    def test_lean_again(self):
        again = c.record()
        self.assertEqual({k: v for k, v in again.items() if k not in ("machine", "python")}, {k: v for k, v in RECEIPT.items() if k not in ("machine", "python")})
        for name, axioms in again["theorems"].items():
            self.assertLessEqual(set(axioms), {"propext", "Classical.choice", "Quot.sound"}, name)

    def test_no_shortcut_in_the_proof(self):
        for name in ("Crust402.lean", "Replay.lean"):
            self.assertNotRegex((HERE / name).read_text(), r"\b(sorry|admit|axiom|native_decide|unsafe|opaque)\b")


class Messages(unittest.TestCase):
    quote = c.Quote(1, 7, 9, 250, 42, 100)

    def test_there_and_back(self):
        self.assertEqual(c.from_x402(json.loads(json.dumps(c.as_x402(self.quote)))), self.quote)

    def test_anything_else_is_refused(self):
        def changed(edit):
            message = json.loads(json.dumps(c.as_x402(self.quote)))
            edit(message, message["accepts"][0])
            return message
        for title, edit in {"a real network": lambda m, a: a.update(network="solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"), "not marked": lambda m, a: a["extra"].update(simulated=False), "upto": lambda m, a: a.update(scheme="upto"),
                            "version 1": lambda m, a: m.update(x402Version=1), "a fraction": lambda m, a: a.update(amount="2.5"), "a minus": lambda m, a: a.update(amount="-1"), "a zero in front": lambda m, a: a.update(amount="0250"), "a number": lambda m, a: a.update(amount=250),
                            "too large": lambda m, a: a.update(amount=str(1 << 64)), "two ways to pay": lambda m, a: m["accepts"].append(a), "another field": lambda m, a: a.update(tip="1"), "an unknown service": lambda m, a: a.update(payTo="somebody")}.items():
            with self.subTest(title), self.assertRaises(ValueError):
                c.from_x402(changed(edit))


class Index(unittest.TestCase):
    def test_it_matches_the_files(self):
        self.assertEqual(json.loads((HERE / "evidence.json").read_text()), evidence.index())

    def test_nothing_claims_more_than_it_has(self):
        for row in evidence.index()["evidence"]:
            self.assertFalse(row["live"] or row["independent"], row["id"])
            self.assertEqual(row["kind"] == "not_run", not row["files"], row["id"])
            self.assertIn(row["title"], PAGE)

    def test_the_page_says_what_the_receipt_says(self):
        for number in (f"{RECEIPT['events']:,}", str(RECEIPT["runs"]), f"{len(WRONG)} wrong rules"):
            self.assertIn(number, PAGE)
        for name in RECEIPT["theorems"]:
            self.assertIn(f"`{name}`", PAGE)


class Tools(unittest.TestCase):
    def ask(self, *messages):
        done = subprocess.run([sys.executable, str(HERE / "mcp_preview.py")], input="".join((m if type(m) is str else json.dumps(m)) + "\n" for m in messages), capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return [json.loads(line) for line in done.stdout.splitlines()]

    def tool(self, name, **args):
        return mcp.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]

    def test_a_conversation(self):
        hello, tools, example = self.ask({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                                         {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "crust402_example", "arguments": {}}})
        self.assertEqual(hello["result"]["serverInfo"]["name"], "crust402-preview")
        for tool in tools["result"]["tools"]:
            self.assertTrue(tool["annotations"]["readOnlyHint"] and tool["inputSchema"]["additionalProperties"] is False)
            self.assertNotRegex(tool["name"], "pay$|sign|send|settle|transfer|run|write")
        story = example["result"]["structuredContent"]["data"]
        self.assertEqual([s["done"] for s in story["steps"]], [False, False, True, True, False, False, False, True, False])
        self.assertEqual([r["label"] for r in story["receipts"]], [c.LABEL] * 2)

    def test_evidence(self):
        row = self.tool("crust402_evidence", id="x402-release-bytes")["structuredContent"]["data"]
        self.assertEqual((row["program"]["bytes"], row["independent"], row["live"], row["proof_run_by_this_call"]), (6776, False, False, False))
        self.assertEqual(self.tool("crust402_evidence", id="privacy")["structuredContent"]["data"]["status"], "not_run")

    def test_preview(self):
        fits = dict(price="250", paid="250", most_at_once="600", most_in_all="1000", payer_has="5000")
        self.assertEqual(self.tool("crust402_preview", **fits)["structuredContent"]["data"], {"fits": True, "reason": None, "executed": False})
        self.assertEqual(self.tool("crust402_preview", **fits | {"paid": "251"})["structuredContent"]["data"]["reason"], "another amount than the quote")
        for bad in ("-1", "1e3", "٣", "", str(1 << 64), "1" * 65):
            self.assertTrue(self.tool("crust402_preview", **fits | {"price": bad})["isError"], bad)

    def test_wrong_calls(self):
        for name, args in (("crust402_pay", {}), ("crust402_list", {"path": "/etc/passwd"}), ("crust402_evidence", {}), ("crust402_evidence", {"id": "../../README.md"}), ("crust402_evidence", {"id": 1})):
            self.assertTrue(self.tool(name, **args)["isError"], name)
        replies = self.ask("{", '{"jsonrpc":"2.0","jsonrpc":"2.0","id":1,"method":"ping"}', "[]", {"jsonrpc": "2.0", "id": 9, "method": "resources/read"}, {"jsonrpc": "2.0", "id": 10, "method": "ping"})
        self.assertEqual([r.get("error", {}).get("code") for r in replies], [-32700, -32700, -32600, -32601, None])


class NoSideEffects(unittest.TestCase):
    def test_no_network_key_or_wallet_in_the_code(self):
        for name in ("crust402.py", "evidence.py", "mcp_preview.py"):
            text = (HERE / name).read_text()
            self.assertEqual(re.findall(r"^(?:import|from) (?:socket|urllib|http|requests|ssl|nacl|solders|cryptography)", text, re.M), [], name)


if __name__ == "__main__":
    unittest.main()
