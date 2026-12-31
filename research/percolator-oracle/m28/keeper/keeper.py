"""Keeps the Devnet test market open: it cranks Chainlink's price into the market all the time.

    python keeper.py --data FOLDER [--rounds 4]

Anybody may crank, so this service has a wallet of its own, made at its start in FOLDER. It holds test SOL for fees and no other right:
it cannot change the market or the program, and it cannot trade. It talks to Devnet only. It stops for the day after MOST_A_DAY and
waits when its wallet is empty. The state is in the log and at http://localhost:PORT/health.
"""
import argparse
import base64
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import NamedTuple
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
from fees import Fees, BudgetError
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


class BatchResult(NamedTuple):
    """Do not confuse a fee-paying confirmation with successful program progress."""
    succeeded: int
    expected_refusals: int
    other_failures: int
    unconfirmed: int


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
    def __init__(self, link, names, fees):
        self.link, self.names, self.feed = link, names, Pubkey.from_string(names["feed"])
        traders = [(Public(names[side]), Public(names[f"{side}_book"]), None) for side in ("long", "short")] + [(link.payer, Public(names["keeper"]), None)]
        self.desk = positions.Desk(link, Pubkey.from_string(names["program"]), Pubkey.from_string(names["market"]), Pubkey.from_string(names["mint"]), traders)
        self.fees = fees
        self.fee_cursor, self.folded = 0, None

    @property
    def spent(self):
        return sum(self.fees.totals())  # settled fees plus all unresolved reservations

    def reconcile(self, limit=256):
        page = self.fees.pending_page(self.fee_cursor, limit)
        if not page and self.fee_cursor:
            self.fee_cursor = 0
            page = self.fees.pending_page(0, limit)
        if not page:
            return
        signatures = [sig for _, sig in page]
        statuses = self.link.rpc("getSignatureStatuses", signatures, {"searchTransactionHistory": True})["value"]
        if not isinstance(statuses, list) or len(statuses) != len(signatures):
            raise BudgetError("invalid fee status response")
        for sig, status in zip(signatures, statuses):
            if not isinstance(status, dict) or status.get("confirmationStatus") != "finalized":
                continue
            tx = self.link.rpc("getTransaction", sig, {"commitment": "finalized", "encoding": "json", "maxSupportedTransactionVersion": 0})
            if isinstance(tx, dict) and isinstance(tx.get("meta"), dict) and tx.get("blockTime") is not None:
                tx_obj = tx.get("transaction")
                sigs = tx_obj.get("signatures") if isinstance(tx_obj, dict) else None
                if not isinstance(sigs, list) or not sigs or sigs[0] != sig:
                    raise BudgetError("finalized transaction identity mismatch")
                msg = tx_obj.get("message") if isinstance(tx_obj, dict) else None
                if isinstance(msg, dict) and "accountKeys" in msg:
                    keys = msg.get("accountKeys")
                    first = keys[0] if isinstance(keys, list) and keys else None
                    payer_key = first.get("pubkey") if isinstance(first, dict) else first
                    if payer_key != str(self.link.payer.pubkey()):
                        raise BudgetError("finalized transaction fee payer mismatch")
                self.fees.settle(sig, tx["meta"].get("fee"), tx["blockTime"])
        self.fee_cursor = page[-1][0]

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
        """Wait for terminal confirmed/finalized statuses, including paid failures.

        Intentional NO_PROGRESS refusals are expected in competing whole-refresh
        copies. They terminate polling, but are not a successful execution.
        """
        result = BatchResult(0, 0, 0, len(signatures))
        if not signatures:
            return result
        for poll in range(CONFIRM_POLLS):
            statuses = self.link.rpc("getSignatureStatuses", signatures, {"searchTransactionHistory": False})["value"]
            if not isinstance(statuses, list) or len(statuses) != len(signatures):
                raise BudgetError("invalid confirmation response")
            good = expected = failed = pending = 0
            for status in statuses:
                if not isinstance(status, dict) or status.get("confirmationStatus") not in ("confirmed", "finalized") or "err" not in status:
                    pending += 1
                    continue
                error = status["err"]
                if error is None:
                    good += 1
                elif (isinstance(error, dict)
                      and isinstance(error.get("InstructionError"), list)
                      and len(error["InstructionError"]) == 2
                      and type(error["InstructionError"][0]) is int
                      and error["InstructionError"][0] >= 2
                      and error["InstructionError"][1] == {"Custom": positions.NO_PROGRESS}):
                    expected += 1
                else:
                    failed += 1
            result = BatchResult(good, expected, failed, pending)
            if not pending:
                break
            if poll + 1 < CONFIRM_POLLS:
                time.sleep(CONFIRM_WAIT)
        return result

    def send(self, counts):
        """Quote every exact message and reserve the whole batch before submission."""
        latest = Hash.from_string(self.link.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
        ready, reservations = [], []
        for number, count in enumerate(counts):
            budget = [positions.request_heap_frame(128 * 1024), positions.set_compute_unit_limit(min(1_400_000, 60_000 + 70_000 * count) - number)]
            message = Message.new_with_blockhash([*budget, *[self.desk.crank_instruction(self.feed, 2)] * count], self.link.payer.pubkey(), latest)
            tx = Transaction([self.link.payer], message, latest)
            sig = str(tx.signatures[0])
            quoted = self.link.rpc("getFeeForMessage", base64.b64encode(bytes(message)).decode(), {"commitment": "confirmed"})["value"]
            if type(quoted) is not int or quoted < 0:
                raise BudgetError("fee quote unavailable")
            reservations.append((sig, max(FEE, quoted)))
            ready.append(tx)
        self.fees.reserve_batch(reservations, self.link.balance(), FLOOR)
        signatures = []
        for tx, (sig, _) in zip(ready, reservations):
            result = self.link.rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})
            if result != sig:
                raise BudgetError("RPC returned unexpected signature; reservations retained")
            signatures.append(sig)
            time.sleep(GAP)
        # Finality is independent of progress. Every finalized transaction,
        # even refused copies, is charged against the durable journal.
        result = self.confirm(signatures)
        self.reconcile()
        return result

    def round(self):
        """Cranks until a trade would pass. Returns what a trade got before and after, and why it stopped early, if it did."""
        self.reconcile()
        if self.folded != self.fees.today():
            self.fees.fold()
            self.folded = self.fees.today()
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
            settled_now, pending_now = self.fees.totals()
            if settled_now + pending_now + FEE * len(counts) > MOST_A_DAY:
                return before, self.would_pass(), "spent the most for today"
            if balance < FLOOR + pending_now + FEE * len(counts):
                return before, self.would_pass(), "the wallet needs test SOL"
            result = self.send(counts)
            if result.other_failures:
                return before, self.would_pass(), "unexpected transaction failure"
            if not result.succeeded and not (whole and result.expected_refusals):
                return before, self.would_pass(), "transactions did not confirm" if result.unconfirmed else "no successful transaction"
            priced_after = self.desk.priced_at()
            # The following readback, not the refusal status, decides whether
            # the refresh can finish. A bounded retry remains allowed when all
            # competing copies were too early; it does not claim success.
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


def acquire_writer_lock(folder):
    """Single keeper for this persistent volume; hold fd until process exit."""
    lock = os.open(folder / "keeper.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock
    except OSError:
        os.close(lock)
        raise BudgetError("another keeper owns this persistent directory") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--rounds", type=int, help="stop after so many")
    parser.add_argument("--initial-reserved-today", type=int, help="owner-reconciled conservative carry-in for existing wallet without journal")
    parser.add_argument("--initial-reserved-day", help="UTC YYYY-MM-DD for the independently reviewed carry-in")
    args = parser.parse_args()
    # Keep the same persistent directory locked for the process lifetime.
    # Do not deploy multiple independent volumes against one fee-payer.
    if not args.data.is_dir():
        parser.error("persistent data directory required")
    try:
        lock = acquire_writer_lock(args.data)
    except (BudgetError, OSError) as error:
        parser.error(str(error))
    if (args.initial_reserved_today is None) != (args.initial_reserved_day is None):
        parser.error("migration amount and UTC day must be supplied together")
    existing = (args.data / "wallet.json").exists()
    journal = args.data / "fees.sqlite3"
    if args.initial_reserved_day is not None and existing and journal.exists():
        # The host starts the same command again after a crash. If the journal began with exactly this carry-in, nothing is left to apply.
        fees = Fees(journal, GENESIS + ":" + str(wallet(args.data).pubkey()), MOST_A_DAY)
        if fees.carried(args.initial_reserved_day, args.initial_reserved_today):
            args.initial_reserved_today = args.initial_reserved_day = None
        fees.close()
    if args.initial_reserved_day is not None and args.initial_reserved_day != Fees.today():
        parser.error("migration UTC day changed: owner reconciliation required")
    if journal.exists() and not existing:
        parser.error("fee journal exists but wallet is missing; owner recovery required")
    if journal.exists() and args.initial_reserved_today is not None:
        parser.error("migration carry-in is only for an existing wallet without a journal")
    if args.initial_reserved_today is not None and (not existing or not 0 <= args.initial_reserved_today <= MOST_A_DAY):
        parser.error("migration carry-in requires an existing wallet and conservative amount within cap")
    if existing and not journal.exists() and args.initial_reserved_today is None:
        parser.error("existing wallet has no fee journal; stop old keeper and reconcile prior fees before migration")
    link = Link(wallet(args.data))
    if link.rpc("getGenesisHash") != GENESIS:
        raise SystemExit("this is not Devnet")
    fees = Fees(journal, GENESIS + ":" + str(link.payer.pubkey()), MOST_A_DAY, initialize=not existing or args.initial_reserved_today is not None, carry_in=args.initial_reserved_today if args.initial_reserved_today is not None else 0, carry_day=args.initial_reserved_day)
    operator, say = Operator(link, json.loads((HERE / "market.json").read_text()), fees), lambda **what: print(json.dumps(what), flush=True)
    say(wallet=str(link.payer.pubkey()), market=operator.names["market"])
    state = {"wallet": str(link.payer.pubkey()), "tick": time.time(), "rounds": 0, "open_after": 0, "errors": 0}
    serve(state, int(os.environ.get("PORT", "8080")))
    operator.check()
    told, wait = 0, EVERY
    while args.rounds is None or state["rounds"] + state["errors"] < args.rounds:
        begun, state["tick"] = time.monotonic(), time.time()
        try:
            before, after, why = operator.round()
            state.update(rounds=state["rounds"] + 1, open_after=state["open_after"] + (after is None), last={"before": before, "after": after, "why": why}, spent_today=operator.spent, settled_today=operator.fees.totals()[0], pending_reserved=operator.fees.totals()[1])
            wait = EVERY if why is None and after is None else 60
        except (OSError, Refused, ValueError, KeyError, struct.error) as error:
            state.update(errors=state["errors"] + 1, last_error=f"{type(error).__name__}: {str(error)[:200]}", spent_today=operator.spent, settled_today=operator.fees.totals()[0], pending_reserved=operator.fees.totals()[1])
            wait = min(300, 2 * wait)
        if time.monotonic() - told > 300 or state["rounds"] <= 3 or wait > EVERY:
            told = time.monotonic()
            say(**state)
        time.sleep(max(0, begun + wait - time.monotonic()))


if __name__ == "__main__":
    main()
