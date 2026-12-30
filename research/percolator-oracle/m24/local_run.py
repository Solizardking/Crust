"""Commits good and bad price cranks to our Percolator market in a private Agave 4.5.2 validator, then restarts it.

    python local_run.py --validator PATH/TO/solana-test-validator --elf PATH/TO/percolator_prog.so --output NEW/FOLDER

Everything stays on 127.0.0.1. The ledger is new each time, the prices and price accounts are made up, and the one signing
key exists only in this process. It takes about two minutes, because prices have to become old in real time.
"""
import argparse
import base64
import json
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.request

from solders.account import Account
from solders.hash import Hash
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

import compare
from compare import CRANK, MARKET, MINT, PORTFOLIO, RECEIVER, STRANGER, WRAPPER, budget, metas, model, sha
from model import gate
from native.agave_replay import verify_image

METHODS = {"getHealth", "getVersion", "getGenesisHash", "getAccountInfo", "getLatestBlockhash", "getSignatureStatuses", "getTransaction", "getSlot",
           "sendTransaction", "simulateTransaction"}
CLOCK = Pubkey.from_string("SysvarC1ock11111111111111111111111111111111")
FEE = 5000


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


class Local:
    """One validator process and its loopback RPC."""

    def __init__(self, validator, folder, port):
        self.folder, self.port, self.child = folder, port, None
        self.command = [str(validator), "--ledger", str(folder / "ledger"), "--bind-address", "127.0.0.1", "--rpc-port", str(port),
                        "--faucet-port", str(port + 2), "--dynamic-port-range", "21000-21100"]

    def start(self, log, *genesis):
        with (self.folder / log).open("w") as out:
            self.child = subprocess.Popen([*self.command, *genesis], cwd=self.folder, stdout=out, stderr=subprocess.STDOUT)
        until = time.monotonic() + 60
        while True:
            check(self.child.poll() is None, f"the validator stopped, see {self.folder / log}")
            try:
                if self.rpc("getHealth") == "ok":
                    return
            except (OSError, RuntimeError):
                pass
            check(time.monotonic() < until, "the validator did not become healthy")
            time.sleep(.2)

    def stop(self):
        if self.child and self.child.poll() is None:
            self.child.terminate()
            self.child.wait(timeout=40)

    def rpc(self, method, *params):
        check(method in METHODS, "unexpected method")
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}", body, {"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=10) as reply:
            answer = json.load(reply)
        check("error" not in answer, f"{method}: {answer.get('error')}")
        return answer["result"]

    def account(self, key, commitment="confirmed"):
        value = self.rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": commitment})["value"]
        check(value, f"no account {key}")
        return value["owner"], value["lamports"], base64.b64decode(value["data"][0], validate=True)

    def clock(self):
        slot, _, _, _, now = struct.unpack("<QqQQq", self.account(CLOCK)[2])
        return slot, now


def error_of(err):
    """The same form as compare.error: None, the wrapper's number, or the runtime's name."""
    if err is None:
        return None
    what = err["InstructionError"][1]
    return what["Custom"] if isinstance(what, dict) else what


def price_accounts(start):
    """Made-up price accounts. Times are relative to the start, so that they are fresh, old or early for the real clock."""
    good = {"price": 5_949_309_242, "conf": 2_000_000, "publish_time": start + 16}
    out = {"first": gate.encode(**good), "older": gate.encode(**{**good, "publish_time": start + 12, "price": 5_900_000_000}),
           "same time, other price": gate.encode(**{**good, "price": 6_100_000_000}), "ten minutes old": gate.encode(**{**good, "publish_time": start - 600}),
           "second": gate.encode(price=7_500_000_123, conf=3_000_000, publish_time=start + 72), "other feed": gate.encode(**good, feed_id=bytes(31) + b"\1"),
           "partly verified": gate.encode(**good, variant=gate.PARTIAL), "wide confidence": gate.encode(**{**good, "conf": 30_000_000}),
           "price zero": gate.encode(**{**good, "price": 0, "conf": 0}), "other account type": bytes(8) + gate.encode(**good)[8:], "too short": gate.encode(**good)[:133]}
    accounts = {name: (Pubkey(bytes([100 + n]) * 32), str(RECEIVER), data) for n, (name, data) in enumerate(out.items())}
    return {**accounts, "other owner": (Pubkey(bytes([99]) * 32), str(STRANGER), out["first"])}


class Run:
    def __init__(self, local, prices, signer):
        self.local, self.prices, self.signer, self.rows = local, prices, signer, []
        self.watch = [MINT, *(key for key, _, _ in prices.values())]
        self.fixed = {key: local.account(key) for key in self.watch}

    def message(self, instruction, names, cranks):
        keys = [self.prices[name][0] for name in names] or [None]
        ix = Instruction(WRAPPER, CRANK[instruction], metas(self.signer.pubkey(), *keys))
        blockhash = Hash.from_string(self.local.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
        return Transaction([self.signer], Message.new_with_blockhash([*budget(), *[ix] * cranks], self.signer.pubkey(), blockhash), blockhash)

    def crank(self, title, *names, instruction="crank", cranks=1, expect=None):
        """Commits one transaction, also if it fails, and compares the state before and after with the model."""
        before, purse = {key: self.local.account(key) for key in (MARKET, PORTFOLIO)}, self.local.account(self.signer.pubkey())[1]
        tx = self.message(instruction, names, cranks)
        signature = self.local.rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True, "maxRetries": 5})
        until, found = time.monotonic() + 30, None
        while not found:
            check(time.monotonic() < until, f"{title}: not confirmed")
            time.sleep(.1)
            found = self.local.rpc("getTransaction", signature, {"encoding": "base64", "commitment": "confirmed"})
        after = {key: self.local.account(key) for key in (MARKET, PORTFOLIO)}
        failed, slot, now = error_of(found["meta"]["err"]), found["slot"], found["blockTime"]
        market, portfolio, wanted = before[MARKET][2], before[PORTFOLIO][2], expect
        if expect is None:                                                              # the model decides, from the clock that Agave used
            _, owner, data = self.prices[names[0]]
            for _ in range(cranks):
                wanted, market, portfolio = model.crank(market, portfolio, data, owner, slot, now)
                if wanted is not None:
                    market, portfolio = before[MARKET][2], before[PORTFOLIO][2]
                    break
        check((failed, after[MARKET][2], after[PORTFOLIO][2]) == (wanted, market, portfolio), f"{title}: got {failed}, expected {wanted}, "
              f"clock {self.local.clock()} for block {slot, now}, market differs in {model.changes(market, after[MARKET][2])}")
        check(all(after[key][:2] == before[key][:2] == (str(WRAPPER), 10**9) for key in after), f"{title}: owner or balance changed")
        check(found["meta"]["fee"] == FEE and self.local.account(self.signer.pubkey())[1] == purse - FEE, f"{title}: wrong fee")
        check(all(self.local.account(key) == held for key, held in self.fixed.items()), f"{title}: another account changed")
        self.rows.append({"name": title, "prices": list(names), "instruction": instruction, "cranks": cranks, "slot": slot, "unix_time": now, "error": failed,
                          "units": found["meta"]["computeUnitsConsumed"], "fee": FEE, "changed": sorted(model.changes(before[MARKET][2], after[MARKET][2])),
                          "price_e6": model.get(after[MARKET][2], "asset.effective_price"), "publish_time": model.get(after[MARKET][2], "profile.oracle_leg_publish_times"),
                          "market_sha256": sha(after[MARKET][2]), "portfolio_sha256": sha(after[PORTFOLIO][2])})
        self.last = signature
        print(f"{title}: {'accepted' if failed is None else f'refused with {failed}'} in slot {slot}", file=sys.stderr, flush=True)
        return after[MARKET][2]

    def simulate(self, name):
        """The same crank as an unsigned simulation. It must report the same result and leave nothing behind."""
        before, tx = self.local.account(MARKET), self.message("crank", [name], 1)
        unsigned = base64.b64encode(bytes(Transaction.new_unsigned(tx.message))).decode()
        result = self.local.rpc("simulateTransaction", unsigned, {"encoding": "base64", "sigVerify": False, "commitment": "confirmed"})["value"]
        check(result["err"] is None and self.local.account(MARKET) == before, "the simulation failed or left something behind")
        return result["unitsConsumed"]

    def wait(self, seconds=None, slot=0):
        while True:
            at, now = self.local.clock()
            if at > slot and (seconds is None or now >= seconds):
                return
            time.sleep(.2)


def cranks(run, start):
    get = lambda market, name: model.get(market, "profile." + name)
    run.crank("not published yet", "second")
    run.crank("ten minutes old", "ten minutes old")
    for name in ("other feed", "other owner", "partly verified", "price zero", "other account type", "too short"):
        run.crank(name, name)
    run.wait(start + 16)
    simulated = run.simulate("first")
    market = run.crank("first price", "first")
    check(run.rows[-1]["units"] == simulated and get(market, "oracle_leg_prices_e6") == 59_493_092, "the first price was not recorded")
    since = get(market, "last_good_oracle_slot")
    check(since == run.rows[-1]["slot"], "the wrapper did not use the runtime's slot")
    run.crank("same price again", "first")
    run.crank("same price again, caller claims a far slot", "first", instruction="crank_far_slot")
    run.crank("older than the last price", "older")
    run.crank("same time with another price", "same time, other price")
    run.crank("wide confidence", "wide confidence")
    run.crank("ten minutes old, just after a good price", "ten minutes old")
    run.crank("an asset that does not exist", "first", instruction="crank_other_asset", expect=9)
    run.crank("no price account announced", instruction="crank_no_price", expect=9)
    run.crank("price account missing", expect="NotEnoughAccountKeys")
    run.crank("one price account too many", "first", "older", expect=9)
    run.wait(start + 47, since + 60)
    market = run.crank("the first price is now too old", "first")
    check(run.rows[-1]["error"] is None and get(market, "last_good_oracle_slot") == since and get(market, "oracle_leg_prices_e6") == 59_493_092, "an old price counted as new")
    run.crank("other feed, long after the last price", "other feed")
    run.wait(start + 72)
    market = run.crank("second price", "second")
    check(get(market, "oracle_leg_prices_e6") == 75_000_001 and get(market, "last_good_oracle_slot") == run.rows[-1]["slot"], "the second price was not recorded")
    portfolio = run.rows[-1]["portfolio_sha256"]
    for _ in range(12):                                                                     # each crank moves the market's time by at most 4 slots
        behind = run.local.clock()[0] - model.get(market, "asset.slot_last")
        market = run.crank("catch up", "second", cranks=max(1, min(20, behind // model.MAX_STEPS)))
        if run.rows[-1]["portfolio_sha256"] != portfolio:
            return
    raise RuntimeError("the market did not catch up")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--validator", type=Path, required=True)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="a folder that does not exist yet")
    parser.add_argument("--rpc-port", type=int, default=19099)
    args = parser.parse_args()
    validator, elf, port = args.validator.resolve(), compare.known_elf(args.elf), args.rpc_port
    version = subprocess.check_output([validator, "--version"], text=True, timeout=20).strip()
    check(re.match(r"solana-test-validator 4\.5\.2 \(src:cc3309b5;", version), f"expected Agave 4.5.2, found {version}")
    check(1024 <= port <= 65000, "invalid port")
    for used in (port, port + 1, port + 2, 8000):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)                     # closed connections of an earlier run may linger
            probe.bind(("127.0.0.1", used))
    args.output.mkdir(parents=True)
    folder, signer, start = args.output.resolve(), Keypair(), int(time.time())
    vm, prices = compare.fresh_market(elf), price_accounts(start)
    genesis = ["--mint", str(signer.pubkey()), "--bpf-program", str(WRAPPER), str(args.elf.resolve())]
    seeds = {**{key: vm.get_account(key) for key in (MARKET, PORTFOLIO, MINT)}, **{key: Account(10**7, data, Pubkey.from_string(owner), False, 0) for key, owner, data in prices.values()}}
    for key, account in seeds.items():
        path = folder / f"{key}.json"
        path.write_text(json.dumps({"pubkey": str(key), "account": {"lamports": account.lamports, "owner": str(account.owner), "executable": False, "rentEpoch": 0,
                                                                    "data": [base64.b64encode(account.data).decode(), "base64"], "space": len(account.data)}}))
        genesis += ["--account", str(key), str(path)]
    local = Local(validator, folder, port)
    try:
        local.start("first.log", *genesis)
        identity = local.rpc("getGenesisHash")
        check(str(Hash.hash((folder / "ledger" / "genesis.bin").read_bytes())) == identity, "this RPC belongs to another ledger")
        check(local.rpc("getVersion")["solana-core"] == "4.5.2", "wrong RPC version")
        deployed = verify_image(port, WRAPPER, elf)
        check(all(local.account(key) == (str(account.owner), account.lamports, account.data) for key, account in seeds.items()), "wrong starting accounts")
        run = Run(local, prices, signer)
        run.wait(slot=deployed + 1)
        cranks(run, start)
        until = time.monotonic() + 60
        while (local.rpc("getSignatureStatuses", [run.last])["value"][0] or {}).get("confirmationStatus") != "finalized":
            check(time.monotonic() < until, "not finalized")
            time.sleep(.3)
        final = {str(key): local.account(key, "finalized") for key in seeds}
        purse, reached = local.account(signer.pubkey(), "finalized")[1], local.rpc("getSlot", {"commitment": "finalized"})
        check(final[str(MARKET)] == local.account(MARKET), "the finalized market is not the last one")
    finally:
        local.stop()
    try:
        local.start("second.log")
        until = time.monotonic() + 60
        while min(local.rpc("getSlot", {"commitment": level}) for level in ("finalized", "confirmed", "processed")) <= reached:                    # it first answers from a snapshot, while it replays the ledger
            check(time.monotonic() < until, "the ledger was not replayed")
            time.sleep(.2)
        check(local.rpc("getGenesisHash") == identity, "another ledger after the restart")
        verify_image(port, WRAPPER, elf)
        check({str(key): local.account(key, "finalized") for key in seeds} == final and local.account(signer.pubkey(), "finalized")[1] == purse, "the accounts changed in the restart")
        before = local.rpc("getSlot", {"commitment": "finalized"})
        run.crank("a crank after the restart", "second")
        until = time.monotonic() + 60
        while local.rpc("getSlot", {"commitment": "finalized"}) <= before:
            check(time.monotonic() < until, "no new finalized slot after the restart")
            time.sleep(.3)
    finally:
        local.stop()
    report = {"schema": "crust/percolator-oracle-m24-agave/v1", "scope": "isolated loopback validator, made-up prices, no real funds, nothing public", "agave": version,
              "validator_sha256": sha(validator.read_bytes()), "elf_sha256": sha(elf), "genesis_hash": identity, "started": start,
              "price_accounts": {name: {"address": str(key), "owner": owner, "data": data.hex()} for name, (key, owner, data) in prices.items()},
              "accounts_same_after_restart": len(final) + 1, "transactions": run.rows}
    (folder / "agave-receipt.json").write_text(json.dumps(report, indent=1) + "\n")
    print(folder / "agave-receipt.json")


if __name__ == "__main__":
    main()
