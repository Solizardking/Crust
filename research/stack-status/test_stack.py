"""python -m unittest research/stack-status/test_stack.py  (no network)"""
import base64
from decimal import Decimal as D
import http.client
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collector                                                                                                    # noqa: E402
import make_components                                                                                              # noqa: E402
import imperial                                                                                                      # noqa: E402
import server                                                                                                       # noqa: E402
from collector import EXPECTED, OPEN, REFUSED, STALE, UNKNOWN                                                       # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402

NAMES, NOW = collector.recorded(), 1_798_671_390
ROW = lambda tick, state=OPEN, age=5, wallet=10**9: (tick, state, None, age, 3, wallet, 100, 59_000_000)


class Node:
    """Answers like Devnet. ``changes`` spoil one thing."""
    name = "fake"

    def __init__(self, error=None, age=9, feed_age=2, slot=1_000, answer=5_983_000_000, **changes):
        feed, market, clock = bytearray(248), bytearray(collector.MARKET_BYTES), struct.pack("<QqQQq", slot, 0, 0, 0, NOW)
        feed[106:115], feed[138], feed[216:232] = b"SOL / USD", 8, answer.to_bytes(16, "little", signed=True)
        struct.pack_into("<QI", feed, 200, slot - 5, NOW - feed_age)
        struct.pack_into("<Q", market, collector.LIMIT, 30)
        struct.pack_into("<q", market, collector.PRICE_TIME, NOW - age)
        struct.pack_into("<QQQ", market, 1710, 59_830_000, 0, slot - 8)
        account = lambda owner, data: {"owner": owner, "data": [base64.b64encode(bytes(data)).decode(), "base64"], "lamports": 10**9}
        program = b"\2\0\0\0" + bytes(Pubkey.from_string(EXPECTED["program_data"]))
        for offset in collector.RIGHTS.values():
            market[offset:offset + 32] = bytes(Pubkey.from_string(EXPECTED["market_authority"]))
        self.values = {"market": account(NAMES["program"], market), "feed": account(NAMES["store"], feed), "long_book": account(NAMES["program"], bytes(9563)), "short_book": account(NAMES["program"], bytes(9563)),
                       "clock": account("Sysvar1111111111111111111111111111111111111", clock), "program": account(collector.LOADER, program), "wallet": account("1" * 32, b"")} | changes
        self.error, self.slot, self.asked = error, slot, []

    def rpc(self, method, *params, timeout=8):
        self.asked.append(method)
        if method == "getMultipleAccounts":
            return {"context": {"slot": self.slot}, "value": list(self.values.values())}
        if method == "simulateTransaction":
            assert params[1]["sigVerify"] is False
            return {"context": {"slot": self.slot}, "value": {"err": self.error}}
        if method == "getSignaturesForAddress":
            return [{"err": None, "blockTime": NOW - 4}, {"err": "x", "blockTime": NOW - 5}]
        raise collector.Unseen("the node did not answer")


custom = lambda code: {"InstructionError": [2, {"Custom": code}]}


class Look(unittest.TestCase):
    def test_what_a_trade_gets_is_the_state(self):
        for error, state in ((None, OPEN), (custom(27), STALE), (custom(21), REFUSED), (custom(99), REFUSED), ("InvalidAccountForFee", UNKNOWN), ({"InstructionError": [0, "Other"]}, UNKNOWN)):
            self.assertEqual(collector.look(Node(error), NAMES)["state"], state)

    def test_the_age_is_that_of_the_price_in_the_market(self):
        found = collector.look(Node(age=31, feed_age=2), NAMES)
        self.assertEqual((found["age"], found["feed_age"], found["limit"], found["lag"]), (31, 2, 30, 8))

    def test_it_only_reads(self):
        node = Node()
        collector.look(node, NAMES)
        self.assertEqual(node.asked, ["getMultipleAccounts", "simulateTransaction"])

    def test_wrong_accounts_are_unknown_and_never_open(self):
        good = Node().values
        other = lambda name, **change: {name: {**good[name], **change}}
        for change in ({"market": None}, other("market", owner="1" * 32), other("market", data=["", "base64"]), other("feed", owner="1" * 32), other("feed", data=[base64.b64encode(bytes(248)).decode(), "base64"]),
                       other("program", data=[base64.b64encode(bytes(36)).decode(), "base64"]), other("clock", data=["AA==", "base64"]), other("market", data=None)):
            self.assertEqual(collector.look(Node(**change), NAMES)["state"], UNKNOWN, change)
        for node in (Node(age=-1), Node(feed_age=-1)):
            self.assertEqual(collector.look(node, NAMES)["state"], UNKNOWN)

    def test_nodes_disagree_only_about_the_same_slot(self):
        a = collector.look(Node(), NAMES)
        for other, answer in ((Node(), "agree"), (Node(answer=1), "disagree"), (Node(answer=1, slot=1_010), "agree"), (Node(slot=2_000), "unknown"), (Node("full"), "unknown")):
            self.assertEqual(collector.compare(a, collector.look(other, NAMES))[0], answer)

    def test_a_node_never_shows_its_address(self):
        def opened(request, timeout):
            raise OSError(request.full_url)
        found = collector.look(collector.Node("second", "https://example.com/?key=not-a-real-key", opened), NAMES)
        self.assertEqual(found["state"], UNKNOWN)
        self.assertNotIn("not-a-real-key", json.dumps(found))
        with self.assertRaises(SystemExit):
            collector.Node("second", "http://example.com")


class Count(unittest.TestCase):
    def test_a_window_keeps_every_kind_apart(self):
        rows = [ROW(15), ROW(30, STALE, 40), ROW(45, REFUSED, 20), ROW(60), ROW(105, UNKNOWN, None, None), ROW(120, OPEN, 5, 10**9 - 5_000)]
        found = collector.window(rows, 120, 3_600, 15)
        self.assertEqual([found[name] for name in ("scheduled", "sampled", "missing", "open", "stale", "refused", "unknown")], [8, 6, 2, 3, 1, 1, 1])
        self.assertEqual((found["open_share"], found["coverage"], found["longest_gap_seconds"], found["longest_not_open_seconds"], found["full"]), (60.0, 62.5, 30, 30, False))

    def test_nothing_seen_is_not_a_share(self):
        for rows in ([], [ROW(15, UNKNOWN, None, None)]):
            self.assertIsNone(collector.window(rows, 15, 3_600, 15)["open_share"])

    def test_a_silent_end_is_a_gap(self):
        self.assertEqual(collector.window([ROW(15)], 915, 3_600, 15)["longest_gap_seconds"], 900)

    def test_a_filled_wallet_is_not_a_negative_cost(self):
        rows = [ROW(15, wallet=100), ROW(30, wallet=40), ROW(45, wallet=1_000), ROW(60, wallet=990)]
        self.assertEqual(collector.window(rows, 60, 3_600, 15)["operator_fees_lamports"], "70")

    def test_percentiles_are_real_values(self):
        self.assertEqual([collector.percentile(range(1, 101), share) for share in (50, 95, 99)], [50, 95, 99])
        self.assertIsNone(collector.percentile([], 50))

    def test_alerts(self):
        hour = {"operator_fees_lamports": "8000000", "from": 0, "to": 3_600}
        says = lambda rows, now, wallet, status="match", nodes=("agree", None), limit=30: " ".join(one["text"] for one in collector.alerts(now, rows, {"wallet": wallet, "limit": limit}, {"status": status, "matches": {"elf_sha256": False}}, nodes, hour))
        self.assertEqual(says([ROW(3_600)], 3_600, 10**9), "")
        self.assertIn("days are left", says([ROW(3_600)], 3_600, 2 * 10**8))
        self.assertIn("No usable reading", says([ROW(15)], 3_600, 10**9))
        self.assertIn("not been open for 5 minutes", says([ROW(15 * i, STALE) for i in range(1, 21)], 300, 10**9))
        self.assertIn("elf_sha256", says([ROW(3_600)], 3_600, 10**9, "changed"))
        self.assertIn("disagree", says([ROW(3_600)], 3_600, 10**9, nodes=("disagree", "x")))
        other = {"wallet": 10**9, "rights": {"market": "1" * 32}}
        self.assertIn("another administrator", collector.alerts(3_600, [ROW(3_600)], other, None, ("agree", None), hour)[0]["text"])
        self.assertIn("60 seconds", says([ROW(3_600)], 3_600, 10**9, limit=60))




def book(**changes):
    level = lambda price, size: {"price": D(price), "size": D(size)}
    return {"market": "SOL", "asks": [level("60.1", "10"), level("60.2", "20000")], "bids": [level("59.9", "10"), level("59.8", "100")], "snapshotAtMs": D(NOW * 1000), "bookAgeMs": D(50), "halt": {"halted": False},
            "stats": {"markPrice": D("60"), "indexPrice": D("60"), "imperialFundingRate1hPct": D("-0.001")}} | changes


class Venue(unittest.TestCase):
    def test_the_cost_is_a_sum_over_the_book(self):
        found = imperial.market(book(), NOW)
        self.assertEqual((found["mid"], found["spread_bps"], found["funding_percent_per_hour"]), ("60.0000", "33.33", "-0.001000"))
        # 1,000 dollars: 601 at 60.1 and 399 at 60.2, so 10 + 6.6279 SOL. In the middle they are worth 997.67.
        self.assertEqual(found["open"][0]["long"], {"average_price": "60.1399", "slippage_usd": "2.33", "fee_usd": "0.10", "total_usd": "2.43"})
        self.assertIsNone(found["open"][1]["short"])

    def test_a_spoiled_answer_is_unavailable(self):
        good = book()
        for change in ({"market": "BTC"}, {"asks": []}, {"asks": good["asks"][::-1]}, {"bids": good["asks"]}, {"snapshotAtMs": D((NOW - 100) * 1000)}, {"snapshotAtMs": D((NOW + 100) * 1000)}, {"halt": {}}, {"halt": {"halted": "no"}},
                       {"stats": {}}, {"stats": good["stats"] | {"markPrice": D("NaN")}}, {"asks": [{"price": "60", "size": D(1)}]}, {"asks": None}):
            one = imperial.Imperial(lambda path: good | change if "book" in path else [], lambda: NOW)
            one.read()
            answer = one.answer(59_830_000)
            self.assertEqual((answer["status"], answer["market"], answer["our_price_differs_bps"]), ("unavailable", None, None), change)

    def test_an_old_answer_goes_away(self):
        now = [NOW]
        one = imperial.Imperial(lambda path: book() if "book" in path else [{"symbol": "SOL", "volume24hUsd": D(5), "maxLeverage": D(100)}], lambda: now[0])
        one.read()
        self.assertEqual((one.answer(59_830_000)["status"], one.answer(59_830_000)["our_price_differs_bps"], one.answer(1)["totals"]["markets"]), ("live", "-28.3", 1))
        now[0] += 61
        self.assertEqual(one.answer(59_830_000)["status"], "unavailable")

    def test_errors_from_the_network(self):
        for error in (OSError("x"), ValueError("x"), imperial.urllib.error.HTTPError("u", 429, "", {}, None)):
            def opened(*rest, **more):
                raise error
            with self.assertRaises(collector.Unseen):
                imperial.fetch("/x", opened)


class Serve(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.now = [float(NOW)]
        self.book = collector.Book(Path(folder.name) / "stack.db")
        self.addCleanup(self.book.db.close)
        self.stack = server.Stack([Node()], NAMES, self.book, {"reviewed_on": "2026-12-30", "components": make_components.PARTS}, "a" * 40, lambda: self.now[0], imperial=imperial.Imperial(self.away, lambda: self.now[0]))
        self.site = server.Server(("127.0.0.1", 0), server.handler(self.stack))
        threading.Thread(target=self.site.serve_forever, daemon=True).start()
        self.addCleanup(self.site.server_close)
        self.addCleanup(self.site.shutdown)

    def away(self, path):
        raise collector.Unseen("away")

    def test_without_imperial_the_market_is_as_before(self):
        self.stack.imperial.read()
        self.stack.read(NOW)
        self.assertEqual(json.loads(self.ask("/api/stack/venues/imperial")[1])["venue"]["status"], "unavailable")
        self.assertEqual(json.loads(self.ask("/api/stack/status")[1])["market"]["state"], OPEN)

    def test_only_our_own_pages_may_read_the_answers(self):
        self.stack.read(NOW)
        for origin, allowed in (("https://crust.trade", True), ("https://crust.trade.example.com", False), ("null", False)):
            link = http.client.HTTPConnection("127.0.0.1", self.site.server_port, timeout=5)
            link.request("GET", "/api/stack/status", headers={"Origin": origin})
            answer = link.getresponse()
            self.assertEqual(answer.getheader("Access-Control-Allow-Origin"), origin if allowed else None)
            answer.read()
            link.close()

    def ask(self, path, method="GET"):
        link = http.client.HTTPConnection("127.0.0.1", self.site.server_port, timeout=5)
        link.request(method, path)
        answer = link.getresponse()
        body = answer.read()
        link.close()
        return answer.status, body, answer.headers

    def test_before_the_first_reading_nothing_is_claimed(self):
        self.assertEqual([self.ask(path)[0] for path in ("/api/stack/status", "/health")], [503, 503])

    def test_the_answers(self):
        self.stack.read(NOW)
        status = json.loads(self.ask("/api/stack/status")[1])
        self.assertEqual((status["market"]["state"], status["market"]["price_age_seconds"], status["mainnet_ready"], status["deployment"]["status"], status["nodes"]["agreement"]), (OPEN, 9, False, "unknown", "not_run"))
        self.assertEqual(status["market"]["price_in_force"]["value"], "59830000")
        for path in ("/api/stack/markets/sol-usd", "/api/stack/components", "/api/stack/components/amm", "/", "/stack.js", "/stack.css", "/tokens.css", "/fonts/inter.woff2", "/health"):
            self.assertEqual(self.ask(path)[0], 200, path)
        receipt = json.loads(self.ask("/api/stack/receipts/1h")[1])
        self.assertEqual(receipt["sha256"], server.hashlib.sha256(server.canonical(receipt["receipt"])).hexdigest())

    def test_a_service_that_stopped_reading_is_not_healthy(self):
        self.stack.read(NOW)
        self.now[0] += 61
        self.assertEqual(self.ask("/health")[0], 503)

    def test_two_nodes_that_disagree_give_no_state(self):
        self.stack.nodes = [Node(), Node(answer=1)]
        self.stack.read(NOW)
        status = json.loads(self.ask("/api/stack/status")[1])
        self.assertEqual((status["market"]["state"], status["nodes"]["agreement"], len(status["alerts"])), (UNKNOWN, "disagree", 1))

    def test_readings_do_not_keep_step_with_the_operator(self):
        waits, stop = [], threading.Event()
        stop.wait = lambda seconds: (waits.append(seconds), self.now.__setitem__(0, self.now[0] + seconds), len(waits) >= 80 and stop.set())[2]
        self.stack.run(stop)
        moments = {round(wait, 1) for wait in waits[::2]}
        self.assertGreater(len(moments), 20)
        self.assertTrue(all(0 <= moment <= server.SPREAD for moment in moments), moments)

    def test_only_known_paths_and_only_reading(self):
        self.stack.read(NOW)
        for path in ("/../server.py", "/collector.py", "/api/stack/markets/other", "/%2e%2e/server.py", "/data/stack.db"):
            self.assertEqual(self.ask(path)[0], 404, path)
        for method in ("POST", "PUT", "DELETE"):
            self.assertEqual(self.ask("/api/stack/status", method)[0], 501)
        headers = self.ask("/")[2]
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertNotIn("unsafe", headers["Content-Security-Policy"])


class Pages(unittest.TestCase):
    def test_components_are_written_by_their_script(self):
        kept = json.loads((collector.HERE / "components.json").read_text())
        self.assertEqual(kept["components"], make_components.PARTS)
        for one in kept["components"]:
            self.assertFalse(one["mainnet_ready"] or one["independent_review"])
            self.assertTrue(one["missing"] and all(link["url"].startswith("https://") for link in one["links"]))

    def test_the_page_has_no_wallet_form_or_foreign_code(self):
        page, code = ((collector.HERE / "web" / name).read_text() for name in ("index.html", "stack.js"))
        for word in ("<form", "<input", "<button", "style=", "onclick"):
            self.assertNotIn(word, page)
        for word in ("innerHTML", "eval(", "window.solana", "signTransaction", "Number(whole"):
            self.assertNotIn(word, code)
        self.assertEqual(re.findall(r'(?:src|rel="stylesheet" href)="(https?:[^"]*)"', page), [])


if __name__ == "__main__":
    unittest.main()
