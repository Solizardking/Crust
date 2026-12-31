"""Keeps the Devnet test market open: it cranks Chainlink's price into the market all the time.

    python keeper.py --data FOLDER [--rounds 4]

Anybody may crank, so this service has a wallet of its own, made at its start in FOLDER. It holds test SOL for fees and no other right:
it cannot change the market or the program, and it cannot trade. It talks to Devnet only. It stops for the day after MOST_A_DAY and
waits when its wallet is empty. The state is in the log and at http://localhost:PORT/health.
"""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import struct
import sys
import threading
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "m27")]
import positions                                                                                                    # noqa: E402
from solders.hash import Hash                                                                                       # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

DEVNET, GENESIS = "https://api.devnet.solana.com", "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
EVERY, SINGLES, GAP, TURNS, CRANKS_IN_ONE = 15, 5, .3, 5, 20
AHEAD, TRIES, MOST_IN_ONE = 12, 7, 36                                        # slots that a refresh may need to arrive, copies of it, cranks that fit into one
MAX_ITERATIONS, CONFIRM_POLLS, CONFIRM_WAIT = 12, 10, 1.0
FEE, FLOOR, MOST_A_DAY = 5_000, 5_000_000, 400_000_000                     # lamports: of a transaction, that stay in the wallet, of a day


class Refused(Exception):
    pass


class Public:
    """Stands where positions.Desk wants a key pair. It knows the address only, so it can ask about a trade and never sign one."""

    def __init__(self, address):
        self.address = Pubkey.from_string(address)

    def pubkey(self):
        return self.address


def wallet(folder):
    path = folder / "wallet.json"
    if not path.exists():
        fresh = path.with_suffix(".new")
        fresh.unlink(missing_ok=True)
        with os.fdopen(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
            out.write(json.dumps(list(bytes(Keypair()))))
        fresh.replace(path)
    return Keypair.from_bytes(bytes(json.loads(path.read_text())))


class Link:
    def __init__(self, payer):
        self.payer = payer

    def rpc(self, method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        for wait in (2, 5, 10, None):
            try:
                with urllib.request.urlopen(urllib.request.Request(DEVNET, body, {"content-type": "application/json", "user-agent": "python"}), timeout=15) as reply:
                    answer = json.load(reply)
                break
            except OSError as error:                                          # the same bytes again; a signed transaction counts once
                if wait is None or (isinstance(error, urllib.error.HTTPError) and error.code not in (429, 502, 503)):
                    raise
                time.sleep(wait)
        if "error" in answer:
            raise Refused(json.dumps(answer["error"])[:300])
        return answer["result"]

    def account(self, key):
        value = self.rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": "confirmed"})["value"]
        if value is None:
            raise Refused(f"{key} does not exist")
        return value["owner"], base64.b64decode(value["data"][0])

    def data(self, key):
        return self.account(key)[1]

    def balance(self):
        return self.rpc("getBalance", str(self.payer.pubkey()), {"commitment": "confirmed"})["value"]

    def step(self, name, instructions, *signers, expect=None):
        """What positions.Desk calls. It only asks, without a signature, what the transaction would do."""
        tx = Transaction.new_unsigned(Message(instructions, self.payer.pubkey()))
        found = self.rpc("simulateTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "commitment": "confirmed", "sigVerify": False, "replaceRecentBlockhash": True})["value"]["err"]
        what = found["InstructionError"][1] if isinstance(found, dict) and "InstructionError" in found else found
        self.found = what["Custom"] if isinstance(what, dict) and "Custom" in what else what


class Operator:
    def __init__(self, link, names):
        self.link, self.names, self.feed = link, names, Pubkey.from_string(names["feed"])
        traders = [(Public(names[side]), Public(names[f"{side}_book"]), None) for side in ("long", "short")] + [(link.payer, Public(names["keeper"]), None)]
        self.desk = positions.Desk(link, Pubkey.from_string(names["program"]), Pubkey.from_string(names["market"]), Pubkey.from_string(names["mint"]), traders)
        self.spent, self.day = 0, None

    def check(self):
        if self.link.rpc("getGenesisHash") != GENESIS:
            raise SystemExit("this is not Devnet")
        for name, owner in (("market", self.names["program"]), ("keeper", self.names["program"]), ("feed", self.names["store"])):
            if self.link.account(Pubkey.from_string(self.names[name]))[0] != owner:
                raise SystemExit(f"{name} has another owner")

    def would_pass(self):
        self.desk.trade("ask", 1)
        return self.link.found

    def confirm(self, signatures):
        """Polls getSignatureStatuses until all sent transactions confirm or CONFIRM_POLLS elapses. Returns confirmed count."""
        if not signatures:
            return 0
        confirmed = 0
        for poll in range(CONFIRM_POLLS):
            statuses = self.link.rpc("getSignatureStatuses", signatures, {"searchTransactionHistory": False})["value"]
            confirmed = sum(isinstance(s, dict) and s.get("confirmationStatus") in ("confirmed", "finalized") for s in statuses)
            if confirmed == len(signatures):
                break
            if poll + 1 < CONFIRM_POLLS:
                time.sleep(CONFIRM_WAIT)
        return confirmed

    def send(self, counts):
        """One transaction for each count. Counts spend only for confirmed transactions."""
        latest = Hash.from_string(self.link.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
        signatures = []
        for number, count in enumerate(counts):
            budget = [positions.request_heap_frame(128 * 1024), positions.set_compute_unit_limit(min(1_400_000, 60_000 + 70_000 * count) - number)]    # the number makes each one another transaction
            message = Message.new_with_blockhash([*budget, *[self.desk.crank_instruction(self.feed, 2)] * count], self.link.payer.pubkey(), latest)
            tx = Transaction([self.link.payer], message, latest)
            sig = self.link.rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})
            signatures.append(sig if isinstance(sig, str) else str(tx.signatures[0]))
            time.sleep(GAP)
        confirmed = self.confirm(signatures)
        self.spent += FEE * confirmed
        return confirmed

    def round(self):
        """Cranks until a trade would pass. Returns what a trade got before and after, and why it stopped early, if it did."""
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if today != self.day:
            self.day, self.spent = today, 0
        before = now = self.would_pass()
        turn = 0
        for _ in range(MAX_ITERATIONS):
            if turn >= TURNS:
                return before, self.would_pass(), None
            if turn:
                now = self.would_pass()
            balance, priced_before = self.link.balance(), self.desk.priced_at()
            lag = self.link.rpc("getSlot", {"commitment": "confirmed"}) - priced_before
            if lag >= positions.EXIT_SLOTS:
                return before, now, "exit window matured"
            if turn and lag <= 40 and now not in (positions.STALE, positions.LOCKED):
                return before, now, None
            full, rest = divmod(max(lag, 0) // 4, CRANKS_IN_ONE)             # after a pause the market walks through every slot that it missed
            counts = [CRANKS_IN_ONE] * min(full, 8) if full > 1 else [CRANKS_IN_ONE] * full + [rest] * (rest > 0) + [1] * SINGLES
            whole = whole_refresh(lag) if now is None else None
            counts = whole or counts                                         # an open market stays open meanwhile
            if self.spent + FEE * len(counts) > MOST_A_DAY:
                return before, self.would_pass(), "spent the most for today"
            if balance < FLOOR + FEE * len(counts):
                return before, self.would_pass(), "the wallet needs test SOL"
            confirmed = self.send(counts)
            if confirmed == 0:
                return before, self.would_pass(), "transactions did not confirm"
            priced_after = self.desk.priced_at()
            if not whole and priced_after <= priced_before and (full > 1 or lag > 40 or self.would_pass() in (positions.STALE, positions.LOCKED)):
                return before, self.would_pass(), "no progress"
            turn += bool(whole) or len(counts) != counts.count(CRANKS_IN_ONE)    # the way back from a pause does not count
        return before, self.would_pass(), "max iterations reached"


def whole_refresh(lag):
    """Copies of one transaction that takes an open market to the newest price in one step, or None if it is too far behind.

    The first crank of a refresh stops trades until the last one has caught up, at four slots a crank. Too few cranks leave the market
    closed. Too many fail as a whole (NO_PROGRESS) and change nothing. So each copy has too many until the network has moved on to
    the four slots where the number is exact. That copy works, and the later ones fail again.
    """
    cranks = (max(lag, 0) + AHEAD + 3) // 4
    return [cranks] * TRIES if cranks <= MOST_IN_ONE else None


def serve(state, port):
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            alive = time.time() - state["tick"] < 300
            body = json.dumps(state).encode()
            self.send_response(200 if self.path == "/health" and alive else 503 if self.path == "/health" else 404)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body if self.path == "/health" else b"{}")

        def log_message(self, *rest):
            pass
    threading.Thread(target=ThreadingHTTPServer(("", port), Page).serve_forever, daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--rounds", type=int, help="stop after so many")
    args = parser.parse_args()
    link = Link(wallet(args.data))
    operator, say = Operator(link, json.loads((HERE / "market.json").read_text())), lambda **what: print(json.dumps(what), flush=True)
    say(wallet=str(link.payer.pubkey()), market=operator.names["market"])
    state = {"wallet": str(link.payer.pubkey()), "tick": time.time(), "rounds": 0, "open_after": 0, "errors": 0}
    serve(state, int(os.environ.get("PORT", "8080")))
    operator.check()
    told, wait = 0, EVERY
    while args.rounds is None or state["rounds"] + state["errors"] < args.rounds:
        begun, state["tick"] = time.monotonic(), time.time()
        try:
            before, after, why = operator.round()
            state.update(rounds=state["rounds"] + 1, open_after=state["open_after"] + (after is None), last={"before": before, "after": after, "why": why}, spent_today=operator.spent)
            wait = EVERY if why is None and after is None else 60
        except (OSError, Refused, ValueError, KeyError, struct.error) as error:
            state.update(errors=state["errors"] + 1, last_error=f"{type(error).__name__}: {str(error)[:200]}")
            wait = min(300, 2 * wait)
        if time.monotonic() - told > 300 or state["rounds"] <= 3 or wait > EVERY:
            told = time.monotonic()
            say(**state)
        time.sleep(max(0, begun + wait - time.monotonic()))


if __name__ == "__main__":
    main()
