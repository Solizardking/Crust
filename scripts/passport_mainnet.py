#!/usr/bin/env python3
"""Mint the first proof passport card on Mainnet, from your own computer and with your own wallet.

  python3 scripts/passport_mainnet.py --wallet ADDRESS

It opens a page that only this computer can reach. The page shows the exact card and the exact cost in real SOL, and nothing happens until you
sign in your wallet. This program has no key. It makes one transaction, for this one card and this one wallet, and refuses to send anything else.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "research/passport-nft/mainnet"
PASSPORT = "764e8a0faf4479e4d5cc979cd556e3e4fce1220571f75e4f0d09492761e2d44a"
CARD = "50f2efae638aec22e58ff77b703af1629523de262a72abd9765c7b72954363e7"
ART = "0d9343ab4d3e140c491454fc4c5b159ff4af805c28c10624b71c49f491ffbfd6"
NAME = "Proof Passport: Debit check, exact bytes in Lean"
SITE = "https://crust.trade/cards/"
RPC = "https://api.mainnet-beta.solana.com"
GENESIS = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"
CORE = "CoREENxT6tW1HoK8ypY1SxRMZTcVPm7R94rH4PZNhX7d"
CORE_SHA256 = "af40bd111c783e4c4bf28fa1d36297db012cfcc3838a75a3a5a8361546742eb4"
BUDGET, SYSTEM = "ComputeBudget111111111111111111111111111111", "1" * 32
MOST = 3_000_000  # lamports, fee included. A dearer mint is refused.
LETTERS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class Stop(Exception):
    """A plain reason to stop. The page shows it."""


def decode(text):
    if not isinstance(text, str) or not re.fullmatch(f"[{LETTERS}]{{32,44}}", text):
        raise Stop("That isn't a Solana address.")
    n = 0
    for c in text:
        n = n * 58 + LETTERS.index(c)
    raw = b"\0" * (len(text) - len(text.lstrip("1"))) + (n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b"")
    if len(raw) != 32:
        raise Stop("That isn't a Solana address.")
    return raw


def encode(raw):
    n, out = int.from_bytes(raw, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = LETTERS[r] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def message(wallet, asset, blockhash):
    """The only message this program accepts, written out here on its own. The page builds it a second time with site/card.js."""
    field = lambda s: len(s.encode()).to_bytes(4, "little") + s.encode()
    data = b"\0\0" + field(NAME) + field(SITE + CARD + ".json") + b"\1\0\0\0\0"
    keys = [wallet, asset, BUDGET, CORE, SYSTEM]
    size = bytes([len(data) & 127 | 128, len(data) >> 7])
    return (bytes([2, 0, 3, 5]) + b"".join(map(decode, keys)) + decode(blockhash) + b"\2"
            + b"\2\0\5\2" + (60_000).to_bytes(4, "little") + bytes([3, 8, 1, 3, 3, 0, 3, 3, 4, 3]) + size + data)


def fetch(request, most=6_000_000):
    try:
        with urllib.request.urlopen(request, timeout=20) as r:
            raw = r.read(most + 1)
    except urllib.error.HTTPError as error:
        raise Stop("The network is busy. Wait a minute and try again." if error.code == 429 else f"The server refused the request ({error.code}).") from None
    except OSError as error:
        raise Stop("Python can't check web certificates here. On a Mac, run 'Install Certificates.command' in the Python folder." if "CERTIFICATE" in str(error)
                   else "No answer from the network. Check your connection and try again.") from None
    if len(raw) > most:
        raise Stop("The answer was too large.")
    return raw


def live(name):
    return fetch(urllib.request.Request(SITE + name, headers={"user-agent": "crust-passport/1"}))


def rpc(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    try:
        answer = json.loads(fetch(urllib.request.Request(RPC, body, {"content-type": "application/json", "user-agent": "crust-passport/1"})))
    except ValueError:
        raise Stop("The network's answer can't be read. Try again in a minute.") from None
    if not isinstance(answer, dict) or "result" not in answer:
        raise Stop("Solana refused the request: " + str((answer.get("error") or {}).get("message", "no reason given") if isinstance(answer, dict) else "")[:200])
    return answer["result"]


class Mint:
    def __init__(self, wallet, receipt, rpc=rpc, live=live):
        decode(wallet)
        self.wallet, self.receipt, self.rpc, self.live = wallet, Path(receipt), rpc, live
        self.made, self.checked, self.lock = None, False, threading.Lock()

    def saved(self):
        try:
            return json.loads(self.receipt.read_text())
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            raise Stop(f"{self.receipt} can't be read. It may hold an earlier mint, so nothing is made.") from None

    def write(self, value, new=False):
        text = json.dumps(value, indent=1) + "\n"
        if new:  # Fails if another mint was written first.
            with open(self.receipt, "x") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
        else:
            beside = self.receipt.with_name(self.receipt.name + ".new")
            beside.write_text(text)
            os.replace(beside, self.receipt)

    def check(self):
        """Is this Mainnet, is the program the tested one, and are the card's files online and right?"""
        if self.rpc("getGenesisHash") != GENESIS:
            raise Stop("The server that answered is not Solana Mainnet.")
        for name in (CARD + ".json", ART + ".svg"):
            if hashlib.sha256(self.live(name)).hexdigest() != name[:64]:
                raise Stop("A file of the card is different on crust.trade. Nothing is made.")
        if not self.checked:
            program = (self.rpc("getAccountInfo", CORE, {"encoding": "base64"}) or {}).get("value")
            raw = base64.b64decode(program["data"][0]) if program else b""
            code = (self.rpc("getAccountInfo", encode(raw[4:36]), {"encoding": "base64"}) or {}).get("value") if len(raw) == 36 else None
            if not code or hashlib.sha256(base64.b64decode(code["data"][0])[45:].rstrip(b"\0")).hexdigest() != CORE_SHA256:
                raise Stop("Metaplex changed its Core program since we tested it. Nothing is made until it is tested again.")
            self.checked = True

    def cost(self, raw, signed):
        before = self.rpc("getBalance", self.wallet, {"commitment": "confirmed"})["value"]
        tried = self.rpc("simulateTransaction", base64.b64encode(raw).decode(), {"encoding": "base64", "sigVerify": signed, "commitment": "confirmed",
                         "accounts": {"encoding": "base64", "addresses": [self.wallet]}})["value"]
        if tried["err"] is not None:
            poor = tried["err"] == "AccountNotFound" or re.search(r'Insufficient|"Custom": 1\b', json.dumps(tried["err"]))
            raise Stop("This wallet needs about 0.0024 SOL on Mainnet." if poor else "Solana would refuse this mint. Nothing was sent.")
        spent = before - tried["accounts"][0]["lamports"]
        if not 0 < spent <= MOST:
            raise Stop(f"This would cost {spent / 1e9:.9f} SOL, more than the limit of {MOST / 1e9} SOL. Nothing was sent.")
        return spent

    def prepare(self, asset):
        if self.saved():
            raise Stop("This card was already sent once. Load the page again to see it.")
        if asset in (self.wallet, CORE, BUDGET, SYSTEM):
            raise Stop("That isn't a new address.")
        decode(asset)
        self.made = None
        self.check()
        recent = self.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]
        text = message(self.wallet, asset, recent["blockhash"])
        spent = self.cost(b"\2" + bytes(128) + text, False)
        self.made = {"asset": asset, "message": text, "last": recent["lastValidBlockHeight"], "blockhash": recent["blockhash"], "cost": spent}
        return {"blockhash": recent["blockhash"], "message": base64.b64encode(text).decode(), "cost": spent}

    def send(self, tx):
        made, raw = self.made, base64.b64decode(tx, validate=True)
        if not made or len(raw) != 129 + len(made["message"]) or raw[0] != 2 or raw[129:] != made["message"]:
            raise Stop("This isn't the transaction you were shown. Nothing was sent.")
        if self.cost(raw, True) != made["cost"]:
            raise Stop("The cost changed. Nothing was sent. Check it again.")
        value = {"schema": "crust/passport-mainnet-receipt/v1", "network": "mainnet", "state": "sent", "passport": PASSPORT, "card": CARD, "wallet": self.wallet,
                 "asset": made["asset"], "signature": encode(raw[1:65]), "cost_lamports": made["cost"], "last_block_height": made["last"], "transaction": tx}
        self.made = None
        try:
            self.write(value, new=True)
        except FileExistsError:
            raise Stop("This card was already sent once. Load the page again to see it.") from None
        try:
            self.rpc("sendTransaction", tx, {"encoding": "base64", "preflightCommitment": "confirmed"})
        except Stop:
            pass  # It may have arrived. `status` finds out, and sending the same transaction again can't mint twice.
        return self.status()

    def status(self):
        got = self.saved()
        if got is None:
            return {"state": "none"}
        if got.get("schema") != "crust/passport-mainnet-receipt/v1" or got.get("card") != CARD or got.get("wallet") != self.wallet:
            raise Stop(f"{self.receipt} is about another mint, so nothing is made.")
        if got["state"] == "sent":
            now = self.rpc("getSignatureStatuses", [got["signature"]], {"searchTransactionHistory": True})["value"][0]
            if now and now["err"]:
                self.retire("refused")
                raise Stop("Solana refused it. No card was made, and only the network fee may be gone.")
            if now and now["confirmationStatus"] == "finalized":
                read = self.rpc("getAccountInfo", got["asset"], {"encoding": "base64", "commitment": "finalized"})
                if read["value"]:
                    got |= {"state": "finalized", "slot": now["slot"], "read_slot": read["context"]["slot"], "owner": read["value"]["owner"], "account": base64.b64decode(read["value"]["data"][0]).hex()}
                    self.write(got)
            elif not now:
                if self.rpc("getBlockHeight", {"commitment": "finalized"}) > got["last_block_height"] + 150:
                    if self.rpc("getAccountInfo", got["asset"], {"encoding": "base64", "commitment": "finalized"})["value"] is None:
                        self.retire("expired")
                        raise Stop("It never arrived, and it can't arrive any more. Nothing was spent. You can try again.")
                else:
                    try:
                        self.rpc("sendTransaction", got["transaction"], {"encoding": "base64", "skipPreflight": True, "maxRetries": 0})
                    except Stop:
                        pass
        return {k: got[k] for k in ("state", "asset", "signature", "cost_lamports", "slot", "read_slot", "owner", "account") if k in got} | {"receipt": str(self.receipt)}

    def retire(self, why):
        for n in range(1, 1000):
            to = self.receipt.with_name(f"{self.receipt.stem}-{why}-{n}.json")
            if not to.exists():
                os.rename(self.receipt, to)
                return


FILES = {"/": (PAGE / "page.html", "text/html; charset=utf-8"), "/page.js": (PAGE / "page.js", "text/javascript"), "/card.js": (ROOT / "site/card.js", "text/javascript"),
         "/amm-chain.js": (ROOT / "site/amm-chain.js", "text/javascript"), "/tokens.css": (ROOT / "site/tokens.css", "text/css"), "/fonts/inter.woff2": (ROOT / "site/fonts/inter.woff2", "font/woff2"),
         "/card.json": (ROOT / f"site/cards/{CARD}.json", "application/json"), "/card.svg": (ROOT / f"site/cards/{ART}.svg", "image/svg+xml")}
CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


def serve(mint, port):
    token = secrets.token_hex(16)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, code, kind, raw):
            self.send_response(code)
            for k, v in {"content-type": kind, "content-length": str(len(raw)), "content-security-policy": CSP, "x-content-type-options": "nosniff", "referrer-policy": "no-referrer", "cache-control": "no-store"}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def host(self):  # A name that another site points at this computer is refused.
            return self.headers.get("host") == f"localhost:{self.server.server_port}"

        def do_GET(self):
            if not self.host() or self.path not in FILES:
                return self.reply(404, "text/plain", b"Not found")
            path, kind = FILES[self.path]
            raw = path.read_bytes()
            if self.path == "/":
                raw = raw.replace(b"{{token}}", token.encode()).replace(b"{{wallet}}", mint.wallet.encode())
            self.reply(200, kind, raw)

        def do_POST(self):
            size = self.headers.get("content-length", "")
            if (not self.host() or self.headers.get("origin") != f"http://localhost:{self.server.server_port}" or not secrets.compare_digest(self.headers.get("x-token", "").encode(), token.encode())
                    or not re.fullmatch(r"\d{1,4}", size) or int(size) > 4000):
                return self.reply(403, "text/plain", b"Refused")
            raw = self.rfile.read(int(size))
            try:
                ask = json.loads(raw)
                with mint.lock:
                    if self.path == "/prepare" and set(ask) == {"asset"}:
                        out = mint.prepare(ask["asset"])
                    elif self.path == "/send" and set(ask) == {"tx"}:
                        out = mint.send(ask["tx"])
                    elif self.path == "/status" and ask == {}:
                        out = mint.status()
                    else:
                        return self.reply(404, "text/plain", b"Not found")
            except Stop as error:
                return self.reply(409, "application/json", json.dumps({"stop": str(error)}).encode())
            except (ValueError, TypeError, KeyError, IndexError, OSError) as error:
                return self.reply(500, "application/json", json.dumps({"stop": f"Something unexpected happened ({type(error).__name__}). If you signed, load the page again before you retry."}).encode())
            self.reply(200, "application/json", json.dumps(out).encode())

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wallet", required=True, help="the only wallet that may sign and receive the card")
    parser.add_argument("--port", type=int, default=8799)
    args = parser.parse_args()
    for path, want in ((FILES["/card.json"][0], CARD), (FILES["/card.svg"][0], ART)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != want:
            raise SystemExit(f"{path} is not the published file")
    try:
        server = serve(Mint(args.wallet, Path.home() / "crust-passport-mainnet.json"), args.port)
    except Stop as error:
        raise SystemExit(str(error)) from None
    url = f"http://localhost:{server.server_port}"
    print(f"Open {url} in the browser that has your wallet. Press Ctrl+C here when you're done.")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    sys.exit(main())
