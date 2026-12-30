"""Rehearses the whole Devnet release of our Percolator market on a private cluster that has Devnet's features and Pyth programs.

    python rehearse.py --tools FOLDER/WITH/solana-test-validator --elf V3.so --old-elf V0.so --output NEW/FOLDER

Everything is signed and sent to 127.0.0.1 only. The one thing that is real is the price: signed by Pyth's signers, read from a public
mainnet transaction, and checked again by Pyth's own programs. All keys are made for this run and deleted at its end.
Devnet and mainnet are only read. It takes three to four minutes, because it waits for real prices.
"""
import argparse
import base64
import json
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request

from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.system_program import CreateAccountParams, create_account
from solders.transaction import Transaction

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m24"), str(HERE.parents[2] / "sdk" / "python"), str(HERE.parents[2])]
import model                                                                                                       # noqa: E402  (M24)
import relay                                                                                                       # noqa: E402
from relay import PRICE_KEY, PUSH, RECEIVER, RECEIVER_KEY, VERIFIER_KEY                                             # noqa: E402

DEVNET, DEVNET_GENESIS = "https://api.devnet.solana.com", "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
TOKEN = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
RENT, CLOCK = (Pubkey.from_string(k) for k in ("SysvarRent111111111111111111111111111111111", "SysvarC1ock11111111111111111111111111111111"))
V3_ONLY = "B8JJXCy5amZyWG9r7EnUYLwzXSXTxG7GZ1qZ1qggo83g"               # SIMD-0500: no new programs in sBPF v0, v1 or v2
ABI = json.loads((HERE.parent / "m12" / "wrapper_abi.json").read_text())
CRANK = bytes.fromhex(model.LAYOUT["crank"])
PORTFOLIO_BYTES = 9563
STORED = json.loads((HERE.parent / "m23" / "capture.json").read_text())["write"]


def check(true, why):
    if not true:
        raise RuntimeError(why)


def sha(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def sbpf_version(elf):
    check(elf[:4] == b"\x7fELF" and elf[4] == 2, "not a 64-bit ELF file")
    return struct.unpack_from("<I", elf, 48)[0]


class Cluster:
    """The private cluster. Its RPC is the only place where this file sends a transaction."""

    def __init__(self, port):
        self.port, self.child = port, None

    def rpc(self, method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}", body, {"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as reply:
            answer = json.load(reply)
        check("error" not in answer, f"{method}: {answer.get('error')}")
        return answer["result"]

    def start(self, command, log):
        with log.open("w") as out:
            self.child = subprocess.Popen(command, cwd=log.parent, stdout=out, stderr=subprocess.STDOUT)
        until = time.monotonic() + 90
        while True:
            check(self.child.poll() is None, f"the validator stopped, see {log}")
            try:
                if self.rpc("getHealth") == "ok" and self.rpc("getSlot", {"commitment": "confirmed"}) > 1:
                    return
            except (OSError, RuntimeError):
                pass
            check(time.monotonic() < until, "the validator did not become healthy")
            time.sleep(.3)

    def stop(self):
        if self.child and self.child.poll() is None:
            self.child.terminate()
            self.child.wait(timeout=40)

    def account(self, key):
        value = self.rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": "confirmed"})["value"]
        return value and (value["owner"], value["lamports"], base64.b64decode(value["data"][0]))

    def rent(self, size):
        return self.rpc("getMinimumBalanceForRentExemption", size)

    def blockhash(self):
        return Hash.from_string(self.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])

    def send(self, instructions, signers, blockhash=None):
        blockhash = blockhash or self.blockhash()
        tx = Transaction(signers, Message.new_with_blockhash(instructions, signers[0].pubkey(), blockhash), blockhash)
        return self.rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})

    def result(self, signature):
        until = time.monotonic() + 40
        while True:
            found = self.rpc("getTransaction", signature, {"encoding": "json", "commitment": "confirmed", "maxSupportedTransactionVersion": 0})
            if found:
                return found
            check(time.monotonic() < until, "a transaction was not confirmed")
            time.sleep(.15)


def error_of(err):
    if err is None:
        return None
    what = err["InstructionError"][1]
    return what["Custom"] if isinstance(what, dict) else what


class Rehearsal:
    def __init__(self, cluster, payer):
        self.net, self.payer, self.rows = cluster, payer, []

    def step(self, name, instructions, *signers, expect=None):
        found = self.net.result(self.net.send(instructions, [self.payer, *signers]))
        failed = error_of(found["meta"]["err"])
        self.rows.append({"name": name, "slot": found["slot"], "unix_time": found["blockTime"], "error": failed, "units": found["meta"]["computeUnitsConsumed"], "fee": found["meta"]["fee"]})
        print(f"{name}: {'accepted' if failed is None else f'refused with {failed}'}", file=sys.stderr, flush=True)
        check(failed == expect, f"{name}: got {failed}, expected {expect}: {found['meta']['logMessages'][-4:]}")
        return found

    def upload_and_deploy(self, name, elf, expect):
        """The loader's own instructions, without the command-line tool, because that tool refuses an old file before the cluster sees it."""
        me, buffer, program = self.payer.pubkey(), Keypair(), Keypair()
        size = 37 + len(elf)
        self.step(f"{name}: buffer", [create_account(CreateAccountParams(from_pubkey=me, to_pubkey=buffer.pubkey(), lamports=self.net.rent(size), space=size, owner=LOADER)),
                                      Instruction(LOADER, struct.pack("<I", 0), [AccountMeta(buffer.pubkey(), False, True), AccountMeta(me, False, False)])], buffer)
        parts = {at: elf[at:at + 900] for at in range(0, len(elf), 900)}
        for _ in range(8):
            blockhash = self.net.blockhash()
            for at, part in parts.items():
                self.net.send([Instruction(LOADER, struct.pack("<IIQ", 1, at, len(part)) + part, [AccountMeta(buffer.pubkey(), False, True), AccountMeta(me, True, False)])], [self.payer], blockhash)
            time.sleep(3)
            held = self.net.account(buffer.pubkey())[2][37:]
            parts = {at: part for at, part in parts.items() if held[at:at + len(part)] != part}
            if not parts:
                break
        check(not parts and held == elf, f"{name}: the file was not written")
        data = Pubkey.find_program_address([bytes(program.pubkey())], LOADER)[0]
        self.step(f"{name}: deploy", [create_account(CreateAccountParams(from_pubkey=me, to_pubkey=program.pubkey(), lamports=self.net.rent(36), space=36, owner=LOADER)),
                  Instruction(LOADER, struct.pack("<IQ", 2, len(elf)), [AccountMeta(me, True, True), AccountMeta(data, False, True), AccountMeta(program.pubkey(), False, True), AccountMeta(buffer.pubkey(), False, True),
                                                                        AccountMeta(RENT, False, False), AccountMeta(CLOCK, False, False), AccountMeta(relay.SYSTEM, False, False), AccountMeta(me, True, False)])], program, expect=expect)
        check(self.net.account(program.pubkey()) is None, f"{name}: a refused program is there anyway")

    def deliver(self, name, signed, expect=None, verified=True):
        """One signed message, through Pyth's verifier and push program, into the price account."""
        me, place = self.payer.pubkey(), Keypair()
        self.step(f"{name}: message", relay.store_message(signed, me, place.pubkey(), self.net.rent(relay.message_size(signed))), place)
        self.step(f"{name}: signatures", [set_compute_unit_limit(400_000), relay.verify(me, place.pubkey())], expect=None if verified else expect)
        if verified:
            self.step(f"{name}: price account", [set_compute_unit_limit(400_000), relay.push(signed, me, place.pubkey())], expect=expect)
            self.step(f"{name}: rent back", [relay.close(me, place.pubkey())])

    def price(self):
        owner, _, data = self.net.account(PRICE_KEY)
        check(owner == RECEIVER and data[40] == 1, "the price account is not a fully verified one of the receiver")
        return relay.stored(data)[0], data


def refused_message(signed):
    """The same message with one changed bit in its price tree, so that the signatures no longer fit."""
    data = bytearray(bytes.fromhex(signed["write_encoded_vaa"]))
    data[-1] ^= 1
    return {**signed, "write_encoded_vaa": data.hex()}


def market(run, program, market_key, portfolio_key, mint_key):
    """Our market as on Devnet: new accounts, created and signed for in normal transactions. Nothing is put into the first block."""
    net, me = run.net, run.payer.pubkey()
    admin, group, book = AccountMeta(me, True, True), AccountMeta(market_key.pubkey(), False, True), AccountMeta(portfolio_key.pubkey(), False, True)
    feed = AccountMeta(PRICE_KEY, False, False)
    budget = [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000)]
    new = lambda key, size, owner: create_account(CreateAccountParams(from_pubkey=me, to_pubkey=key.pubkey(), lamports=net.rent(size), space=size, owner=owner))
    call = lambda data, *accounts: [*budget, Instruction(program, data, list(accounts))]
    state = lambda: tuple(net.account(key.pubkey())[2] for key in (market_key, portfolio_key))

    def crank(name, expect=None):
        before, (price, data) = state(), run.price()
        found = run.step(name, call(CRANK, admin, group, book, feed), expect=expect)
        failed, *after = model.crank(*before, data, RECEIVER, found["slot"], found["blockTime"])
        after = before if failed is not None else tuple(after)
        check(error_of(found["meta"]["err"]) == failed and state() == after, f"{name}: another result than the model of M24")
        run.rows[-1].update(model="every byte equal", publish_time=price["publish_time"], price_e6=model.get(after[0], "profile.oracle_leg_prices_e6"))

    run.step("collateral mint", [new(mint_key, 82, TOKEN), Instruction(TOKEN, bytes([20, 6]) + bytes(me) + b"\0", [AccountMeta(mint_key.pubkey(), False, True)])], mint_key)
    run.step("market account", [new(market_key, ABI["market_bytes"], program)], market_key)
    run.step("portfolio account", [new(portfolio_key, PORTFOLIO_BYTES, program)], portfolio_key)
    run.step("init market", call(bytes.fromhex(ABI["init_hex"]), admin, group, AccountMeta(mint_key.pubkey(), False, False)))
    configure = call(bytes.fromhex(ABI["configure_hex"]), admin, group, feed)
    age = time.time() - run.price()[0]["publish_time"]
    check(age > 60, "Devnet's own price is fresh today, so this step does not show the refusal")
    run.step("set the feed, with Devnet's own old price", configure, expect=model.STALE)
    run.rows[-1]["price_age"] = round(age)
    return configure, call(b"\1", admin, group, book), crank


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("tools", "elf", "old-elf", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--rpc-port", type=int, default=19199)
    args = parser.parse_args()
    tools, elf, old, port = args.tools.resolve(), args.elf.read_bytes(), args.old_elf.read_bytes(), args.rpc_port
    check((sbpf_version(old), sbpf_version(elf)) == (0, 3), "expected an sBPF v0 file and an sBPF v3 file")
    for used in (port, port + 1, port + 2, 8000):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(("127.0.0.1", used))
    args.output.mkdir(parents=True)
    folder = args.output.resolve()
    private = folder / "private"
    private.mkdir(mode=0o700)
    payer, program = Keypair(), Keypair()
    for name, key in (("payer", payer), ("program", program)):
        (private / f"{name}.json").touch(mode=0o600)
        (private / f"{name}.json").write_text(json.dumps(list(bytes(key))))
    copied = [["--clone-upgradeable-program", str(k)] for k in (RECEIVER_KEY, VERIFIER_KEY, PUSH)] + [["--clone", k] for k in (relay.PRICE, relay.ACCOUNTS["config"], relay.ACCOUNTS["signers"])]
    cluster = Cluster(port)
    solana = lambda *more: subprocess.run([str(tools / "solana"), "--url", f"http://127.0.0.1:{port}", "--keypair", str(private / "payer.json"), *more], capture_output=True, text=True, timeout=150)
    try:
        cluster.start([str(tools / "solana-test-validator"), "--ledger", str(folder / "ledger"), "--bind-address", "127.0.0.1", "--rpc-port", str(port), "--faucet-port", str(port + 2),
                       "--dynamic-port-range", "21200-21300", "--mint", str(payer.pubkey()), "--url", DEVNET, "--clone-feature-set", *[p for pair in copied for p in pair]], folder / "validator.log")
        check(cluster.rpc("getGenesisHash") != DEVNET_GENESIS, "this is Devnet itself")
        check(cluster.account(V3_ONLY), "Devnet's rule for new programs is not on")
        run = Rehearsal(cluster, payer)
        run.upload_and_deploy("sBPF v0 file of M24", old, "InvalidAccountData")
        purse = cluster.account(payer.pubkey())[1]
        done = solana("program", "deploy", str(args.elf.resolve()), "--program-id", str(private / "program.json"), "--use-rpc")
        check(done.returncode == 0, f"deploy: {done.stderr[-400:]}")
        spent = purse - cluster.account(payer.pubkey())[1]
        data = Pubkey.find_program_address([bytes(program.pubkey())], LOADER)[0]
        stored = cluster.account(data)[2]
        check(stored[45:] == elf and stored[13:45] == bytes(payer.pubkey()), "another file or authority on the cluster")
        check(cluster.account(program.pubkey())[0] == str(LOADER), "the program is not there")
        deploy_fees = spent - cluster.rent(len(stored)) - cluster.rent(36)
        market_key, portfolio_key, mint_key = Keypair(), Keypair(), Keypair()
        cluster.result(cluster.send([set_compute_unit_limit(1000)], [payer]))
        configure, open_portfolio, crank = market(run, program.pubkey(), market_key, portfolio_key, mint_key)
        old_price = run.price()
        run.deliver("the message stored in M23", STORED)
        check(run.price() == old_price, "an older price replaced a newer one")                      # the push program accepts it and does nothing
        first = relay.newest(after=old_price[0]["publish_time"])
        run.deliver("first live price", first)
        check(run.price()[0]["publish_time"] == first["publish_time"], "the live price did not arrive")
        run.step("set the feed, with the live price", configure)
        run.step("open an empty portfolio", open_portfolio)
        crank("crank with the live price")
        run.rows[-1]["seconds_from_publishing"] = round(time.time() - first["publish_time"])
        held = run.price()
        run.deliver("a changed message", refused_message(first), expect=7800, verified=False)                     # InvalidGuardianKeyRecovery
        check(run.price() == held, "a refused message changed the price")
        time.sleep(max(0, first["publish_time"] + 32 - time.time()))
        clock = struct.unpack("<QqQQq", cluster.account(CLOCK)[2])[4]
        check(abs(clock - time.time()) < 15, "the clock of the private cluster is wrong")
        since = lambda: cluster.rpc("getSlot", {"commitment": "confirmed"}) - model.get(cluster.account(market_key.pubkey())[2], "profile.last_good_oracle_slot")
        check(since() < 57, "too late for the first of the two cranks with an old price")
        crank("crank with a price that is too old, inside 60 slots", expect=model.STALE)
        while since() < 64:
            time.sleep(1)
        crank("crank with a price that is too old, after 60 slots")
        check(run.rows[-1]["publish_time"] == first["publish_time"], "an old price was taken as a new one")
        second = relay.newest(after=first["publish_time"])
        run.deliver("second live price", second)
        crank("crank with the second price")
        check(run.rows[-1]["publish_time"] == second["publish_time"] and run.rows[-1]["price_e6"] == run.price()[0]["price"] // 100, "the market did not take the second price")
        closed = solana("program", "close", str(program.pubkey()), "--bypass-warning")
        check(closed.returncode == 0, f"close: {closed.stderr[-400:]}")
        time.sleep(1)
        after = [*[request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000)], Instruction(program.pubkey(), CRANK, [AccountMeta(payer.pubkey(), True, True), AccountMeta(market_key.pubkey(), False, True),
                 AccountMeta(portfolio_key.pubkey(), False, True), AccountMeta(PRICE_KEY, False, False)])]
        run.step("crank after the program was closed", after, expect="UnsupportedProgramId")
    finally:
        cluster.stop()
        shutil.rmtree(private)
    report = {"schema": "crust/percolator-oracle-m26-rehearsal/v1", "scope": "private loopback cluster with Devnet's features and Pyth programs; live signed prices; no public transaction",
              "validator": subprocess.check_output([str(tools / "solana-test-validator"), "--version"], text=True).strip(),
              "elf": {"sha256": sha(elf), "bytes": len(elf), "sbpf": 3}, "refused_elf": {"sha256": sha(old), "bytes": len(old), "sbpf": 0},
              "deploy_fee_lamports": deploy_fees, "accounts_bytes": {"program data": len(stored), "program": 36, "market": ABI["market_bytes"], "portfolio": PORTFOLIO_BYTES, "mint": 82},
              "signed_prices": {"first": first, "second": second}, "transactions": run.rows}
    (folder / "rehearsal.json").write_text(json.dumps(report, indent=1) + "\n")
    print(folder / "rehearsal.json")


if __name__ == "__main__":
    main()
