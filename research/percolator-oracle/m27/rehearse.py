"""Two traders in the patched market on a private Agave cluster with Devnet's features, Pyth's programs, and live signed prices.

    python rehearse.py --tools FOLDER/WITH/solana-test-validator --elf PATCHED-V3.so --output NEW/FOLDER

It is M26's rehearsal with positions. Everything is signed and sent to 127.0.0.1 only; Devnet and mainnet are only read; all keys are
made for this run and deleted at its end. Each call of our program is repeated in LiteSVM from the same accounts, slot and time, and must
give the same error, the same compute units and the same bytes. It takes about four minutes, because it waits for real prices.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m26 = load("m26_rehearse", HERE.parent / "m26" / "rehearse.py")
compare = load("m27_compare", HERE / "compare.py")
positions = compare.positions
from positions import FLAT_ONLY, INVALID, LOCKED, STALE                                                              # noqa: E402
from solders.account import Account                                                                                 # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.litesvm import LiteSVM                                                                                 # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

check, relay, m24, ABI = m26.check, m26.relay, compare.m24, m26.ABI
CRANKS_IN_ONE = 20                                                                   # each needs about 50,000 of the 1,400,000 units


class Link(m26.Rehearsal):
    """M26's cluster as a link for positions.Desk, with the repetition in LiteSVM."""

    def __init__(self, cluster, payer, elf):
        super().__init__(cluster, payer)
        self.elf, self.program = elf, None

    def rent(self, size):
        return self.net.rent(size)

    def data(self, key):
        return self.net.account(key)[2]

    def accounts(self, instructions):
        keys = {meta.pubkey for ix in instructions if ix.program_id == self.program for meta in ix.accounts}
        return {key: self.net.account(key) for key in keys if key not in (self.payer.pubkey(), positions.TOKEN)}

    def step(self, name, instructions, *signers, expect=None):
        ours = self.program is not None and any(ix.program_id == self.program for ix in instructions)
        before = self.accounts(instructions) if ours else {}
        found = super().step(name, instructions, *signers, expect=expect)
        if ours:
            self.repeat(name, instructions, signers, before, self.accounts(instructions), found)
        return found

    def repeat(self, name, instructions, signers, before, after, found):
        vm = LiteSVM().with_sigverify(False)
        vm.add_program(self.program, self.elf)
        vm.airdrop(self.payer.pubkey(), 10**12)
        for key, held in before.items():
            if held:
                vm.set_account(key, Account(held[1], held[2], Pubkey.from_string(held[0]), False, 0))
        m24.set_clock(vm, found["slot"], found["blockTime"])
        blockhash = vm.latest_blockhash()
        result = vm.send_transaction(Transaction([self.payer, *signers], Message.new_with_blockhash(instructions, self.payer.pubkey(), blockhash), blockhash))
        failed = m24.error(result)
        units = (result.meta() if failed is not None else result).compute_units_consumed()
        check((failed, units) == (m26.error_of(found["meta"]["err"]), found["meta"]["computeUnitsConsumed"]), f"{name}: LiteSVM gives {failed}, {units}")
        for key, held in after.items():
            check((vm.get_account(key) and bytes(vm.get_account(key).data)) == (held and held[2]), f"{name}: other bytes in LiteSVM")
        self.rows[-1]["litesvm"] = "same error, units and bytes"

    def wait_for_age(self, published, seconds):
        time.sleep(max(0, published + seconds - time.time()))


def catch_up(link, desk, feed, title):
    """Cranks with the keeper's empty portfolio until the market has the newest price. Returns how many cranks and transactions that took."""
    cranks = sent = 0
    while True:
        slot = link.net.rpc("getSlot", {"commitment": "confirmed"})
        lag = slot - desk.priced_at()
        if sent and desk.price() == link.price()[0]["price"] // 100:
            return cranks, sent
        count = max(1, min(CRANKS_IN_ONE, lag // 4))                       # one crank too many fails the whole transaction
        link.step(f"{title}: {count} cranks in one transaction", [*desk.budget, *[desk.crank_instruction(feed, 2)] * count])
        cranks, sent = cranks + count, sent + 1


def refused(link, desk, when, feed):
    desk.trade(f"{when}: buy more", 1, STALE)
    desk.trade(f"{when}: sell some", -1, STALE)
    desk.reduce(f"{when}: reduce alone", 1, LOCKED)
    desk.crank(f"{when}: crank", feed, expect=STALE)


def story(link, desk, market, mint, keeper):
    net, feed, me = link.net, m26.PRICE_KEY, link.payer.pubkey()
    admin, group = positions.signer(me), positions.writable(market.pubkey())
    new = lambda key, size, owner: positions.create_account(positions.CreateAccountParams(from_pubkey=me, to_pubkey=key.pubkey(), lamports=net.rent(size), space=size, owner=owner))
    link.step("mint", [new(mint, 82, positions.TOKEN), positions.Instruction(positions.TOKEN, bytes([20, 6]) + bytes(me) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("market account", [new(market, ABI["market_bytes"], desk.program)], market)
    desk.call("init market", bytes.fromhex(ABI["init_hex"]), [admin, group, positions.readonly(mint.pubkey())])
    recorded = bytes.fromhex(ABI["configure_hex"])
    configure = lambda name, soft=positions.NEVER, expect=None: desk.call(name, positions.configure(recorded, soft), [admin, group, positions.readonly(feed)], expect=expect)
    configure("set the feed with M24's window of 60 slots", 60, INVALID)
    first = relay.newest(after=link.price()[0]["publish_time"])
    link.deliver("first live price", first)
    configure("set the feed")
    desk.open_accounts(10**9)
    desk.open_keeper(keeper)
    desk.configure_exit()
    first = relay.newest(after=first["publish_time"])                          # opening the accounts took some seconds
    link.deliver("newer live price", first)
    catch_up(link, desk, feed, "before the first trade")
    desk.trade("open 10 units", 10)
    at_open = desk.price()
    link.wait_for_age(first["publish_time"], 33)
    clock = struct.unpack("<QqQQq", net.account(m26.CLOCK)[2])[4]
    check(abs(clock - time.time()) < 15, "the clock of the private cluster is wrong")
    refused(link, desk, "price too old", feed)
    since = lambda: net.rpc("getSlot", {"commitment": "confirmed"}) - struct.unpack_from("<Q", link.data(market.pubkey()), 168)[0]
    while since() < 64:
        time.sleep(1)
    refused(link, desk, "price too old, after 60 slots", feed)
    second = relay.newest(after=first["publish_time"])
    link.deliver("second live price", second)
    desk.trade("new price in its account, not yet in the market: buy more", 1, STALE)
    cranks, sent = catch_up(link, desk, feed, "catch-up")
    check(desk.price() == link.price()[0]["price"] // 100, "the market did not take the second price")
    desk.trade("new price in force: buy more", 1)
    desk.withdraw("withdraw with an open position", 1, 1, FLAT_ONLY)
    desk.trade("close all", -11)
    at_close, age = desk.price(), time.time() - second["publish_time"]
    link.wait_for_age(second["publish_time"], 40)
    paid = 10**9 - max(0, 10 * (at_close - at_open))
    desk.withdraw("price too old again: the flat short side leaves", 1, paid)
    check(desk.held(1) == paid, "the short side was not paid")
    return {"price_at_open_e6": at_open, "price_at_close_e6": at_close, "catch_up_cranks": cranks, "catch_up_transactions": sent, "price_age_after_closing": round(age), "short_side_paid": paid,
            "signed_prices": {"first": first, "second": second}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("tools", "elf", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--rpc-port", type=int, default=19199)
    args = parser.parse_args()
    tools, elf, port = args.tools.resolve(), compare.known(args.elf, "v3"), args.rpc_port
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
    copied = [["--clone-upgradeable-program", str(k)] for k in (m26.RECEIVER_KEY, m26.VERIFIER_KEY, m26.PUSH)] + [["--clone", k] for k in (relay.PRICE, relay.ACCOUNTS["config"], relay.ACCOUNTS["signers"])]
    cluster = m26.Cluster(port)
    try:
        cluster.start([str(tools / "solana-test-validator"), "--ledger", str(folder / "ledger"), "--bind-address", "127.0.0.1", "--rpc-port", str(port), "--faucet-port", str(port + 2),
                       "--dynamic-port-range", "21200-21300", "--mint", str(payer.pubkey()), "--url", m26.DEVNET, "--clone-feature-set", *[p for pair in copied for p in pair]], folder / "validator.log")
        check(cluster.rpc("getGenesisHash") != m26.DEVNET_GENESIS, "this is Devnet itself")
        check(cluster.account(m26.V3_ONLY), "Devnet's rule for new programs is not on")
        done = subprocess.run([str(tools / "solana"), "--url", f"http://127.0.0.1:{port}", "--keypair", str(private / "payer.json"), "program", "deploy", str(args.elf.resolve()),
                               "--program-id", str(private / "program.json"), "--use-rpc"], capture_output=True, text=True, timeout=150)
        check(done.returncode == 0, f"deploy: {done.stderr[-400:]}")
        stored = cluster.account(Pubkey.find_program_address([bytes(program.pubkey())], m26.LOADER)[0])[2]
        check(stored[45:] == elf, "another file on the cluster")
        link, market, mint, keeper = Link(cluster, payer, elf), Keypair(), Keypair(), Keypair()
        desk = positions.Desk(link, program.pubkey(), market.pubkey(), mint.pubkey(), [tuple(Keypair() for _ in range(3)) for _ in range(2)])
        link.program = program.pubkey()
        facts = story(link, desk, market, mint, keeper)
    finally:
        cluster.stop()
        shutil.rmtree(private)
    report = {"schema": "crust/percolator-oracle-m27-rehearsal/v1", "scope": "private loopback cluster with Devnet's features and Pyth programs; live signed prices; test tokens; no public transaction",
              "validator": subprocess.check_output([str(tools / "solana-test-validator"), "--version"], text=True).strip(), "elf": compare.PATCHED["v3"], **facts, "transactions": link.rows}
    (folder / "rehearsal.json").write_text(json.dumps(report, indent=1) + "\n")
    print(folder / "rehearsal.json")


if __name__ == "__main__":
    main()
