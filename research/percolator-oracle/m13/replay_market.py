"""Configure a local v16 market and advance its native SOL/USD feed via a crank."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import solders
from solders.account import Account
from solders.clock import Clock
from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.instruction import AccountMeta, Instruction
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction_metadata import FailedTransactionMetadata, SimulatedTransactionInfo

from replay import FEE_PAYER_ACCOUNT, PAYER, check, simulate
from replay_wrapper import MARKET, MINT, PRO_COMPAT, TOKEN, WRAPPER

ROOT = Path(__file__).resolve().parent
M12 = ROOT.parent / "m12"
PORTFOLIO = Pubkey(bytes([74]) * 32)
CRANKER = Pubkey(bytes([75]) * 32)
RECEIVER = Pubkey.from_string("rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ")
FEED_ID = "ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d"
FEED_ACCOUNT = Pubkey.from_string("7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE")


def load_snapshot(path):
    meta = json.loads(path.read_text())
    data = bytes.fromhex(meta["data_hex"])
    check(sha256(data).hexdigest() == meta["data_sha256"], "snapshot hash mismatch")
    check(meta["owner"] == str(RECEIVER) and meta["address"] == str(FEED_ACCOUNT)
          and meta["executable"] is False and meta["commitment"] == "finalized",
          "snapshot identity mismatch")
    price, confidence, exponent, published = struct.unpack_from("<qQiq", data, 73)
    check(data[41:73].hex() == FEED_ID and exponent == -8 and price > 0 and confidence * 10_000 <= price * 50
          and 0 <= meta["block_time"] - published <= 30, "snapshot outside replay policy")
    return meta, data, price // 100, published


def profile(probe, account, price, published, slot):
    with tempfile.TemporaryDirectory(prefix="crust-market-") as folder:
        path = Path(folder) / "market.bin"
        path.write_bytes(account.data)
        state = json.loads(subprocess.check_output([probe, "profile", path]))
    check(state == {
        "mode": 1, "leg_count": 1, "feed_id": FEED_ID,
        "price_e6": price, "target_e6": price,
        "publish_time": published, "target_publish_time": published, "last_good_slot": slot,
    }, f"unexpected market profile: {state}")
    return state


def setup_market(elf_path, probe):
    abi = json.loads((M12 / "wrapper_abi.json").read_text())
    new_abi = json.loads(subprocess.check_output([probe, "abi"]))
    first, first_data, first_price, first_publish = load_snapshot(M12 / "sol_receiver_snapshot.json")
    image = elf_path.read_bytes()
    pinned = json.loads((M12 / "wrapper_receipt.json").read_text())["elf_sha256"]
    check(sha256(image).hexdigest() == pinned, "ELF differs from the M12 receipt")
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(WRAPPER, image)
    vm.set_account(PAYER, FEE_PAYER_ACCOUNT)
    vm.set_account(CRANKER, FEE_PAYER_ACCOUNT)
    for key, size in ((MARKET, abi["market_bytes"]), (PORTFOLIO, new_abi["portfolio_bytes"])):
        vm.set_account(key, Account(10**9, bytes(size), WRAPPER, False, 0))
    mint = struct.pack("<I32sQBBI32s", 0, bytes(32), 0, 6, 1, 0, bytes(32))
    vm.set_account(MINT, Account(10**7, mint, TOKEN, False, 0))
    market = AccountMeta(MARKET, False, True)
    portfolio = AccountMeta(PORTFOLIO, False, True)
    feed = AccountMeta(FEED_ACCOUNT, False, False)
    admin = AccountMeta(PAYER, True, True)
    budget = [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000)]

    def clock(slot, timestamp):
        vm.set_clock(Clock(slot, timestamp, 0, 0, timestamp))

    def run_ix(data_hex, metas, payer=PAYER):
        ix = Instruction(WRAPPER, bytes.fromhex(data_hex), metas)
        return simulate(vm, [*budget, ix], payer=payer)

    def advance(result, accounts):
        check(isinstance(result, SimulatedTransactionInfo), str(result))
        post = dict(result.post_accounts())
        for key in accounts:
            check(post[key].owner == WRAPPER, f"unexpected owner for {key}")
            vm.set_account(key, post[key])
        return result.meta().compute_units_consumed()

    clock(1, first["block_time"])
    vm.set_account(FEED_ACCOUNT, Account(10**7, first_data, RECEIVER, False, 0))
    init = advance(run_ix(abi["init_hex"], [admin, market, AccountMeta(MINT, False, False)]),
                   [MARKET])
    configure = advance(run_ix(abi["configure_hex"], [admin, market, feed]), [MARKET])
    configured = profile(probe, vm.get_account(MARKET), first_price, first_publish, 1)
    init_portfolio = advance(run_ix(new_abi["init_portfolio"], [admin, market, portfolio]),
                             [MARKET, PORTFOLIO])

    return {
        "vm": vm, "elf": image, "elf_sha256": pinned, "abi": new_abi,
        "source": first, "profile": configured,
        "cu": {"init_market": init, "configure": configure, "init_portfolio": init_portfolio},
    }


def run(elf_path, probe):
    setup = setup_market(elf_path, probe)
    vm, first = setup["vm"], setup["source"]
    newer, newer_data, newer_price, newer_publish = load_snapshot(ROOT / "sol_receiver_update.json")
    check(first["context"]["slot"] < newer["context"]["slot"] and setup["profile"]["publish_time"] < newer_publish
          and setup["profile"]["price_e6"] != newer_price, "second observation must advance the source and price")
    budget = [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000)]

    def crank(owner, data, unix_time, slot=2):
        vm.set_clock(Clock(slot, unix_time, 0, 0, unix_time))
        vm.set_account(FEED_ACCOUNT, Account(10**7, data, owner, False, 0))
        metas = [AccountMeta(CRANKER, True, True), AccountMeta(MARKET, False, True),
                 AccountMeta(PORTFOLIO, False, True), AccountMeta(FEED_ACCOUNT, False, False)]
        ix = Instruction(WRAPPER, bytes.fromhex(setup["abi"]["crank"]), metas)
        return simulate(vm, [*budget, ix], payer=CRANKER)

    starting = (vm.get_account(MARKET), vm.get_account(PORTFOLIO))
    refusals = {}
    for label, owner, when, expected in (
        ("stale update", RECEIVER, newer_publish + 31, "InstructionErrorCustom(27)"),
        ("wrong receiver owner", PRO_COMPAT, newer["block_time"], "IllegalOwner"),
    ):
        result = crank(owner, newer_data, when)
        check(isinstance(result, FailedTransactionMetadata) and expected in str(result.err()),
              f"{label}: {result}")
        check((vm.get_account(MARKET), vm.get_account(PORTFOLIO)) == starting,
              "refusal changed the fixture bank")
        refusals[label] = {"error": str(result.err()), "cu": result.meta().compute_units_consumed()}

    result = crank(RECEIVER, newer_data, newer["block_time"])
    check(isinstance(result, SimulatedTransactionInfo), str(result))
    after = dict(result.post_accounts())
    check(after[MARKET].owner == WRAPPER, "wrong post-market owner")
    updated = profile(probe, after[MARKET], newer_price, newer_publish, 2)
    for key in (MARKET, PORTFOLIO):
        check(after[key].owner == WRAPPER, f"unexpected owner for {key}")
        vm.set_account(key, after[key])
    repeated = crank(RECEIVER, newer_data, newer["block_time"] + 1, slot=3)
    check(isinstance(repeated, SimulatedTransactionInfo), str(repeated))
    repeated_market = dict(repeated.post_accounts())[MARKET]
    profile(probe, repeated_market, newer_price, newer_publish, 2)
    return {
        "schema": "crust/percolator-oracle-market/v1",
        "runtime": f"Solders LiteSVM {solders.__version__}",
        "mode": "unsigned local simulation with fixture bank advancement",
        "wrapper_elf_sha256": setup["elf_sha256"],
        "source_slots": [first["context"]["slot"], newer["context"]["slot"]],
        "source_data_sha256": [first["data_sha256"], newer["data_sha256"]],
        "cu": {**setup["cu"], "permissionless_crank": result.meta().compute_units_consumed()},
        "configured_profile": setup["profile"],
        "updated_profile": updated,
        "duplicate_update": {"advanced_oracle_watermark": False,
                             "cu": repeated.meta().compute_units_consumed()},
        "negative_controls": refusals,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path)
    parser.add_argument("market_probe", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.elf, args.market_probe), indent=2))
