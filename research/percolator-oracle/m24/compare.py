"""Compares model.py with the exact Percolator ELF in LiteSVM: whole market account, errors, and nothing else changed.

    python compare.py PATH/TO/percolator_prog.so [agave-receipt.json]

With a receipt it also repeats the transactions of that Agave run at the same slots and times.
"""
import base64
import hashlib
import json
from pathlib import Path
import random
import struct
import sys
import zlib

import solders
from solders.account import Account
from solders.clock import Clock
from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.instruction import AccountMeta, Instruction
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2]), str(HERE.parent / "m12"), str(HERE.parent / "m13")]
import model                                                                                                               # noqa: E402
from model import gate                                                                                                     # noqa: E402
from replay import FEE_PAYER_ACCOUNT                                                                                       # noqa: E402  (M12)
from replay_market import FEED_ACCOUNT, MARKET, MINT, PORTFOLIO, RECEIVER, WRAPPER, load_snapshot, M12                      # noqa: E402

PORTFOLIO_BYTES, CRANKER, ADMIN = 9563, Pubkey(bytes([75]) * 32), Pubkey(bytes([33]) * 32)
CRANK = {name: bytes.fromhex(model.LAYOUT[name]) for name in ("crank", "crank_far_slot", "crank_other_asset", "crank_no_price")}
STRANGER = Pubkey.from_string("rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def known_elf(path):
    elf = Path(path).read_bytes()
    if len(elf) != model.ELF_BYTES or sha(elf) not in model.ELFS:
        raise SystemExit(f"not a Percolator build this milestone knows: {sha(elf)}")
    return elf


def metas(payer, feed, *more):
    return [AccountMeta(payer, True, True), AccountMeta(MARKET, False, True), AccountMeta(PORTFOLIO, False, True),
            *(AccountMeta(key, False, False) for key in (feed, *more) if key is not None)]


def budget():
    return [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000)]


def send(vm, payer, data, accounts):
    vm.expire_blockhash()
    message = Message.new_with_blockhash([*budget(), Instruction(WRAPPER, data, accounts)], payer, vm.latest_blockhash())
    return vm.send_transaction(Transaction.new_unsigned(message))


def error(result):
    """None, the wrapper's own number, or the runtime's name for the error."""
    if not isinstance(result, FailedTransactionMetadata):
        return None
    text = str(result.err())
    return int(text.split("InstructionErrorCustom(")[1].split(")")[0]) if "InstructionErrorCustom(" in text else text.split("Fieldless(")[1].split(")")[0]


def set_clock(vm, slot, now):
    vm.set_clock(Clock(slot, now, 0, 0, now))


def fresh_market(elf):
    """Our market as M14 set it up, from the same two recorded instructions and the same recorded price account."""
    abi = json.loads((M12 / "wrapper_abi.json").read_text())
    first, observed, _, _ = load_snapshot(M12 / "sol_receiver_snapshot.json")
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(WRAPPER, elf)
    for key in (ADMIN, CRANKER):
        vm.set_account(key, FEE_PAYER_ACCOUNT)
    vm.set_account(MARKET, Account(10**9, bytes(abi["market_bytes"]), WRAPPER, False, 0))
    vm.set_account(PORTFOLIO, Account(10**9, bytes(PORTFOLIO_BYTES), WRAPPER, False, 0))
    token = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
    vm.set_account(MINT, Account(10**7, struct.pack("<I32sQBBI32s", 0, bytes(32), 0, 6, 1, 0, bytes(32)), token, False, 0))
    vm.set_account(FEED_ACCOUNT, Account(10**7, observed, RECEIVER, False, 0))
    set_clock(vm, 1, first["block_time"])
    admin, market = AccountMeta(ADMIN, True, True), AccountMeta(MARKET, False, True)
    for data, rest in ((bytes.fromhex(abi["init_hex"]), [AccountMeta(MINT, False, False)]), (bytes.fromhex(abi["configure_hex"]), [AccountMeta(FEED_ACCOUNT, False, False)]),
                       (b"\1", [AccountMeta(PORTFOLIO, False, True)])):
        if error(send(vm, ADMIN, data, [admin, market, *rest])) is not None:
            raise RuntimeError("the market could not be set up")
    recorded = json.loads((HERE.parent / "m14" / "market.json").read_text())["genesis_data_sha256"]
    if any(sha(vm.get_account(key).data) != recorded[str(key)] for key in (MARKET, PORTFOLIO, MINT)):
        raise RuntimeError("this is not the market of M14")
    return vm


def state(vm, *more):
    return {key: vm.get_account(key) for key in (MARKET, PORTFOLIO, MINT, *more)}


def step(vm, data, owner, slot, now, name="crank", address=FEED_ACCOUNT):
    """One crank in LiteSVM next to the model. Returns (error, compute units) and raises on any difference."""
    vm.set_account(address, Account(10**7, data, Pubkey.from_string(owner), False, 0))
    vm.set_account(CRANKER, FEE_PAYER_ACCOUNT)
    set_clock(vm, slot, now)
    before = state(vm, address)
    result = send(vm, CRANKER, CRANK[name], metas(CRANKER, address))
    after, failed = state(vm, address), error(result)
    expected, market, portfolio = model.crank(before[MARKET].data, before[PORTFOLIO].data, data, owner, slot, now)
    if failed != expected or after[MARKET].data != market or after[PORTFOLIO].data != portfolio:
        raise AssertionError((failed, expected, slot, now, model.changes(market, after[MARKET].data), after[PORTFOLIO].data == portfolio))
    if any(after[key] != before[key] for key in before if key not in (MARKET, PORTFOLIO)) or any(
            (after[key].lamports, after[key].owner) != (before[key].lamports, WRAPPER) for key in (MARKET, PORTFOLIO)):
        raise AssertionError("another account changed")
    if vm.get_account(CRANKER).lamports != FEE_PAYER_ACCOUNT.lamports - 5000:
        raise AssertionError("the fee is not one signature")
    return failed, (result.meta() if failed is not None else result).compute_units_consumed()


def beside_gate(old, new, data, owner, now, failed):
    """How this crank compares with the Crust gate of M22 for the same account, clock and last publish time."""
    last = model.get(old, "profile.oracle_leg_publish_times")
    code, answer = gate.expected(gate.Call(data=data, owner=owner, now=now, last=last))
    took = failed is None and model.get(new, "profile.oracle_leg_publish_times") > last
    if code == 0:
        kept = struct.pack("<QQ", model.get(new, "profile.oracle_leg_prices_e6"), model.get(new, "profile.oracle_leg_publish_times"))
        if not took or kept != answer:
            raise AssertionError("the gate accepts a price that the wrapper does not record")
        return "both take the price"
    return f"only the wrapper takes the price (gate: {code})" if took else "neither takes a new price"


def random_runs(elf, runs, length, seed=24):
    rng, counts, accepted, beside = random.Random(seed), {}, {"new price": 0, "same price again": 0, "own average": 0}, {}
    for _ in range(runs):
        vm, slot, now = fresh_market(elf), 1, 1_798_559_638
        last = None
        for _ in range(length):
            passed = rng.choice([0, 1, 1, 2, 3, 4, 5, 9, 59, 60, 61, 62, 200])
            slot, now = slot + passed, now + rng.choice([0, passed // 2, passed, 1])
            fields = {"price": rng.choice([rng.randint(5_000_000_000, 7_000_000_000), rng.randint(1, 2**63 - 1), rng.randint(50, 200), 10**14, 10**14 + 100]), "conf": 0,
                      "publish_time": now - rng.choice([0, 1, 2, 5, 29, 30, 31, -1])}
            fields["conf"] = max(0, min(2**64 - 1, rng.choice([0, fields["price"] * 50 // 10_000 + rng.randint(-1, 1)])))
            if rng.random() < .1:
                fields["exponent"] = rng.choice([-19, -18, -9, -7, -6, -5, 0, 3, 18, 19])
            data, owner = bytearray(gate.encode(**fields)), str(RECEIVER)
            kind = rng.random()
            if kind < .2 and last:
                data = bytearray(last)                                          # the same account again
                if rng.random() < .3:
                    struct.pack_into("<q", data, 73, rng.randint(5_000_000_000, 7_000_000_000))
                    struct.pack_into("<Q", data, 81, 0)
            elif kind < .32:
                at = rng.choice([0, 7, 40, 41, 72, 132, 133])
                data[at] ^= rng.randint(1, 255)
            elif kind < .36:
                data = data[:rng.choice([0, 40, 133])] if rng.random() < .7 else data + bytes(rng.randint(1, 9))
            elif kind < .4:
                owner = str(STRANGER)
            old = vm.get_account(MARKET).data
            failed, _ = step(vm, bytes(data), owner, slot, now, rng.choice(["crank", "crank", "crank_far_slot"]))
            counts[str(failed)] = counts.get(str(failed), 0) + 1
            pair = beside_gate(old, vm.get_account(MARKET).data, bytes(data), owner, now, failed)
            beside[pair] = beside.get(pair, 0) + 1
            if failed is None:
                new = vm.get_account(MARKET).data
                moved = model.get(new, "profile.oracle_leg_publish_times") > model.get(old, "profile.oracle_leg_publish_times")
                average = not moved and slot - model.get(new, "profile.last_good_oracle_slot") > 60
                accepted["new price" if moved else "own average" if average else "same price again"] += 1
                if moved:
                    last = bytes(data)
    return {"runs": runs, "cranks": runs * length, "results": dict(sorted(counts.items())), "accepted": accepted, "beside_the_m22_gate": dict(sorted(beside.items()))}


def repeat(elf, receipt):
    """The transactions of an Agave run once more, at the slots and times that Agave gave them."""
    vm = fresh_market(elf)
    feeds = {name: Account(10**7, bytes.fromhex(feed["data"]), Pubkey.from_string(feed["owner"]), False, 0) for name, feed in receipt["price_accounts"].items()}
    for name, account in feeds.items():
        vm.set_account(Pubkey.from_string(receipt["price_accounts"][name]["address"]), account)
    for number, tx in enumerate(receipt["transactions"]):
        vm.set_account(CRANKER, FEE_PAYER_ACCOUNT)
        set_clock(vm, tx["slot"], tx["unix_time"])
        addresses = [Pubkey.from_string(receipt["price_accounts"][name]["address"]) for name in tx["prices"]]
        ix = Instruction(WRAPPER, CRANK[tx["instruction"]], metas(CRANKER, *(addresses or [None])))
        vm.expire_blockhash()
        result = vm.send_transaction(Transaction.new_unsigned(Message.new_with_blockhash([*budget(), *[ix] * tx["cranks"]], CRANKER, vm.latest_blockhash())))
        failed = error(result)
        seen = [failed, (result.meta() if failed is not None else result).compute_units_consumed(), sha(vm.get_account(MARKET).data), sha(vm.get_account(PORTFOLIO).data)]
        if seen != [tx["error"], tx["units"], tx["market_sha256"], tx["portfolio_sha256"]]:
            raise AssertionError((number, tx["name"], seen, tx))
    return len(receipt["transactions"])


def main():
    elf = known_elf(sys.argv[1])
    report = {"schema": "crust/percolator-oracle-m24-model/v1", "runtime": f"Solders LiteSVM {solders.__version__}", "elf_sha256": sha(elf), "random": random_runs(elf, 600, 60)}
    vm = fresh_market(elf)
    report["starting_accounts"] = {name: base64.b64encode(zlib.compress(vm.get_account(key).data, 9)).decode() for name, key in (("market", MARKET), ("portfolio", PORTFOLIO))}
    if len(sys.argv) > 2:
        report["agave_transactions_repeated"] = repeat(elf, json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
