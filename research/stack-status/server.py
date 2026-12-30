"""Serves the page and the read-only answers about the Crust stack.

    python server.py --data FOLDER

GET only. No wallet, no key, no addresses from a visitor. Every answer is made once per reading and kept in memory, so a visitor never causes a
request to a node or a look into the file.
"""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import random
import signal
import threading
import time

import collector
from collector import EVERY, EXPECTED, HERE, MAX_AGE, WINDOWS
from imperial import Imperial

SITE = HERE.parents[1] / "site"
FILES = {"/": (HERE / "web/index.html", "text/html; charset=utf-8"), "/stack.js": (HERE / "web/stack.js", "text/javascript; charset=utf-8"), "/stack.css": (HERE / "web/stack.css", "text/css; charset=utf-8"),
         "/tokens.css": (SITE / "tokens.css", "text/css; charset=utf-8"), "/fonts/inter.woff2": (SITE / "fonts/inter.woff2", "font/woff2"),
         "/fonts/jetbrains-mono.woff2": (SITE / "fonts/jetbrains-mono.woff2", "font/woff2"), "/brand/crust-logo.svg": (SITE / "brand/crust-logo.svg", "image/svg+xml"), "/brand/favicon.svg": (SITE / "brand/favicon.svg", "image/svg+xml")}
HEADERS = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
           "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()", "Strict-Transport-Security": "max-age=31536000"}
READERS = frozenset({"https://crust.trade", "https://www.crust.trade"})      # pages of ours that may show these answers
AT_ONCE, STALE_AFTER, SPREAD = 64, 60, 12
LIMITS = ["Devnet, with test tokens. Nothing here has value.", "One observer in one place. A reading every 15 seconds does not see what happens in between.",
          "A trade is tried without keeping it. No outside trader has used the market.", "Not reviewed by anybody outside the project. Mainnet is a no-go."]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


class Stack:
    def __init__(self, nodes, names, book, components, commit=None, clock=time.time, spread=lambda: random.uniform(0, SPREAD), imperial=None):
        self.nodes, self.names, self.book, self.components, self.commit, self.clock, self.spread = nodes, names, book, components, commit, clock, spread
        self.imperial = imperial or Imperial()
        self.started, self.answers, self.tick = int(clock()), {}, 0
        self.deployed = self.operator = None
        self.checked = {"deployment": 0, "operator": 0}

    def read(self, tick):
        now = self.clock()
        if now - self.checked["deployment"] >= (3_600 if self.deployed and self.deployed["status"] == "match" else 120):
            self.checked["deployment"], self.deployed = now, collector.deployment(self.nodes[0], self.names)
        if now - self.checked["operator"] >= 60:
            self.checked["operator"], self.operator = now, collector.operator(self.nodes[0]) or self.operator
        found = [collector.look(node, self.names) for node in self.nodes]
        agreement = collector.compare(*found[:2]) if len(found) > 1 else ("not_run", "only one node is set up")
        best = next((one for one in found if one["state"] != collector.UNKNOWN), found[0])
        if agreement[0] == "disagree" or (self.deployed["status"] == "changed" and not self.deployed["matches"]["genesis"]):
            best = {**best, "state": collector.UNKNOWN, "code": None, "why": agreement[1] or "this is not Devnet"}
        self.seen_at = int(self.clock())
        self.book.add(tick, best)
        self.publish(tick, best, found, agreement)

    def publish(self, tick, best, found, agreement):
        rows, first = self.book.rows(tick - max(WINDOWS.values())), self.book.first()
        windows = {name: collector.window(rows, tick, seconds, first) for name, seconds in WINDOWS.items()}
        text = lambda name: None if best.get(name) is None else str(best[name])
        market = {
            "id": "sol-usd", "network": "devnet", "tokens": "test tokens", "state": best["state"], "error_code": best["code"], "why": best["why"], "observed_at": self.seen_at, "commitment": "confirmed",
            "context_slot": text("slot"), "network_time": best.get("clock"),
            "source": {"name": "Chainlink SOL/USD", "account": self.names["feed"], "answer": text("feed_answer"), "decimals": 8, "published_at": best.get("feed_time"), "published_slot": text("feed_slot"), "age_seconds": best.get("feed_age"), "confidence": None,
                       "confidence_note": "Chainlink gives none, so the program's 0.50% limit checks nothing here", "qualified_for_mainnet": False},
            "price_in_force": {"published_at": best.get("price_time"), "value": text("price"), "decimals": 6, "slot": text("price_slot"), "slots_behind": best.get("lag")}, "price_age_seconds": best.get("age"), "rights": best.get("rights"), "price_age_limit_seconds": best.get("limit", MAX_AGE),
            "addresses": {name: self.names[name] for name in ("program", "market", "mint", "feed")} | {"program_data": EXPECTED["program_data"], "operator_wallet": EXPECTED["operator_wallet"]}}
        operator = {"wallet": EXPECTED["operator_wallet"], "lamports": text("wallet"), "last": self.operator, "may": "pay fees and refresh the price", "may_not": "trade, change the market or change the program",
                    "note": "A refresh with nothing to do is refused by design, so failed transactions are normal"}
        nodes = {"agreement": agreement[0], "why": agreement[1], "seen": [{"name": node.name, "ok": one["state"] != collector.UNKNOWN, "why": one["why"] if one["state"] == collector.UNKNOWN else None, "context_slot": str(one["slot"]) if "slot" in one else None, "ms": one["ms"]}
                                                                              for node, one in zip(self.nodes, found)]}
        base = {"schema": "crust/stack-status/v1", "as_of": self.seen_at, "stale_after_seconds": STALE_AFTER, "read_only": True, "mainnet_ready": False}
        answers = {
            "/api/stack/status": {**base, "service": {"started_at": self.started, "commit": self.commit, "every_seconds": EVERY}, "market": market, "windows": windows, "operator": operator, "deployment": self.deployed,
                                  "expected": EXPECTED, "nodes": nodes, "alerts": collector.alerts(tick, rows, best, self.deployed, agreement, windows["1h"]),
                                  "components": [{name: part[name] for name in ("id", "name", "gate", "evidence", "summary")} for part in self.components["components"]], "limits": LIMITS},
            "/api/stack/markets/sol-usd": {**base, "market": market, "recent": {"every_seconds": EVERY, "last_tick": tick, "columns": ["tick", "state", "error_code", "price_age_seconds"], "rows": [row[:4] for row in rows if row[0] > tick - 3_600]}},
            "/api/stack/venues/imperial": {**base, "venue": self.imperial.answer(best.get("price"))},
            "/api/stack/components": {**base, "reviewed_on": self.components["reviewed_on"], "components": self.components["components"]}}
        answers |= {f"/api/stack/components/{part['id']}": {**base, "reviewed_on": self.components["reviewed_on"], "component": part} for part in self.components["components"]}
        for name, one in windows.items():
            receipt = {"schema": "crust/stack-receipt/v1", "window": name, "market": self.names["market"], "network": "devnet", "every_seconds": EVERY, "at_a_random_moment": True, "commit": self.commit, "measured": one, "limits": LIMITS}
            answers[f"/api/stack/receipts/{name}"] = {"receipt": receipt, "sha256": hashlib.sha256(canonical(receipt)).hexdigest(), "hash_of": "the receipt as JSON with sorted keys and no spaces"}
        self.answers, self.tick = {path: json.dumps(value).encode() for path, value in answers.items()}, tick

    def health(self):
        late = int(self.clock()) - self.tick
        return (200 if late < STALE_AFTER else 503), json.dumps({"ok": late < STALE_AFTER, "seconds_since_reading": late if self.tick else None}).encode()

    def run(self, stop):
        while not stop.is_set():
            tick = int(self.clock()) // EVERY * EVERY
            # The operator works every 15 seconds too. A reading at a fixed time would always meet it at the same point of its round.
            if tick > self.tick and not stop.wait(max(0, tick + self.spread() - self.clock())):
                self.read(tick)
            stop.wait(max(.2, tick + EVERY - self.clock()))


def handler(stack):
    files = {path: (file.read_bytes(), kind) for path, (file, kind) in FILES.items()}

    class Page(BaseHTTPRequestHandler):
        timeout, server_version, sys_version = 10, "crust", ""

        def answer(self, code, kind, body, keep="no-store"):
            self.send_response(code)
            for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": keep, **HEADERS, **self.shared()}.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def shared(self):
            if not self.path.startswith("/api/"):
                return {}
            origin = self.headers.get("Origin")
            return {"Vary": "Origin", **({"Access-Control-Allow-Origin": origin} if origin in READERS else {})}

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in files:
                body, kind = files[path]
                return self.answer(200, kind, body, "public, max-age=86400" if path.startswith("/fonts/") else "no-cache")
            if path == "/health":
                code, body = stack.health()
                return self.answer(code, "application/json", body)
            if path in stack.answers:
                return self.answer(200, "application/json", stack.answers[path])
            if path.startswith("/api/") and not stack.answers:
                return self.answer(503, "application/json", b'{"error":"no reading yet"}')
            self.answer(404, "application/json", b'{"error":"not found"}')

        do_HEAD = do_GET

        def log_message(self, *rest):
            pass
    return Page


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *rest):
        super().__init__(*rest)
        self.room = threading.BoundedSemaphore(AT_ONCE)

    def process_request(self, request, address):
        if not self.room.acquire(blocking=False):
            return self.shutdown_request(request)
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.room.release()

    def handle_error(self, request, address):
        pass                                                                  # a visitor who went away


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    stack = Stack(collector.nodes_from(os.environ), collector.recorded(), collector.Book(args.data / "stack.db"), json.loads((HERE / "components.json").read_text()), os.environ.get("RAILWAY_GIT_COMMIT_SHA"))
    server, stop = Server(("", int(os.environ.get("PORT", "8080"))), handler(stack)), threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=stack.imperial.run, args=(stop,), daemon=True).start()
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *rest: stop.set())
    print(json.dumps({"listening": server.server_port, "nodes": [node.name for node in stack.nodes]}), flush=True)
    stack.run(stop)
    server.shutdown()


if __name__ == "__main__":
    main()
