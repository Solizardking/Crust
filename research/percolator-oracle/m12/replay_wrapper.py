"""Simulate the pinned Percolator wrapper and check the exact returned market state."""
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
from test_qualification import WIRE

ROOT = Path(__file__).resolve().parent
WRAPPER = Pubkey(bytes([71]) * 32)
MARKET = Pubkey(bytes([72]) * 32)
MINT = Pubkey(bytes([73]) * 32)
TOKEN = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
PRO_COMPAT = Pubkey.from_string("rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp")
LAZER = Pubkey.from_string("pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt")


def run(elf_path, host_probe):
    snapshot = json.loads((ROOT / "sol_receiver_snapshot.json").read_text())
    abi = json.loads((ROOT / "wrapper_abi.json").read_text())
    check(json.loads(subprocess.check_output([host_probe, "--encode-fixture"])) == abi,
          "fixture ABI differs from the supplied wrapper host probe")
    original = Pubkey.from_string(snapshot["owner"])
    account_key = Pubkey.from_string(snapshot["address"])
    observed = bytes.fromhex(snapshot["data_hex"])
    check(sha256(observed).hexdigest() == snapshot["data_sha256"], "snapshot hash mismatch")
    now = snapshot["block_time"]
    elf = elf_path.read_bytes()
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(WRAPPER, elf)
    vm.set_account(PAYER, FEE_PAYER_ACCOUNT)
    vm.set_account(MARKET, Account(10**9, bytes(abi["market_bytes"]), WRAPPER, False, 0))
    mint_data = struct.pack("<I32sQBBI32s", 0, bytes(32), 0, 6, 1, 0, bytes(32))
    vm.set_account(MINT, Account(10**7, mint_data, TOKEN, False, 0))
    vm.set_clock(Clock(1, now, 0, 0, now))
    base_metas = [AccountMeta(PAYER, True, True), AccountMeta(MARKET, False, True)]

    def invoke(data, account):
        ix = Instruction(WRAPPER, data, [*base_metas, AccountMeta(account, False, False)])
        return simulate(vm, [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000), ix])

    init = invoke(bytes.fromhex(abi["init_hex"]), MINT)
    check(isinstance(init, SimulatedTransactionInfo), str(init))
    initial = dict(init.post_accounts())[MARKET]
    check(initial.owner == WRAPPER and any(initial.data), "market initialization did not write")
    vm.set_account(MARKET, initial)
    rows = {}
    changed_feed = observed[:41] + bytes(32) + observed[73:]
    partial = observed[:40] + bytes(1) + observed[41:]
    wide = observed[:81] + struct.pack("<Q", 100_000_000) + observed[89:]
    cases = (
        ("captured full update", original, observed, now, None),
        ("stale at age 31s", original, observed, now + 26, "InstructionErrorCustom(27)"),
        ("future publication", original, observed, now - 6, "InstructionErrorCustom(27)"),
        ("wrong feed id", original, changed_feed, now, "InstructionErrorCustom(29)"),
        ("partial verification", original, partial, now, "InstructionErrorCustom(26)"),
        ("confidence too wide", original, wide, now, "InstructionErrorCustom(28)"),
        ("identical bytes under alternate receiver", PRO_COMPAT, observed, now, "IllegalOwner"),
        ("raw signed Lazer envelope", LAZER, WIRE, now, "IllegalOwner"),
    )
    accepted_market = None
    for label, owner, data, clock, expected in cases:
        vm.set_account(account_key, Account(10**7, data, owner, False, 0))
        vm.set_clock(Clock(1, clock, 0, 0, clock))
        result = invoke(bytes.fromhex(abi["configure_hex"]), account_key)
        if expected is None:
            check(isinstance(result, SimulatedTransactionInfo), f"{label}: {result}")
            post = dict(result.post_accounts())[MARKET]
            check(post.owner == WRAPPER and post.data != initial.data, "missing oracle state change")
            with tempfile.TemporaryDirectory(prefix="crust-oracle-") as folder:
                path = Path(folder) / "market.bin"
                path.write_bytes(post.data)
                subprocess.run([host_probe, "--inspect-market", path], check=True, capture_output=True)
            accepted_market = post
            error = None
            info = result.meta()
        else:
            check(isinstance(result, FailedTransactionMetadata), f"{label}: {result}")
            error = str(result.err())
            check(expected in error, f"{label}: {error}")
            info = result.meta()
        check(vm.get_account(MARKET) == initial, "simulation changed the initialized state")
        rows[label] = {"cu": info.compute_units_consumed(), "error": error}
    check(accepted_market is not None, "missing accepted market fixture")
    vm.set_account(MARKET, accepted_market)
    vm.set_account(account_key, Account(10**7, observed, original, False, 0))
    vm.set_clock(Clock(1, now, 0, 0, now))
    repeated = invoke(bytes.fromhex(abi["configure_hex"]), account_key)
    check(isinstance(repeated, FailedTransactionMetadata)
          and "InstructionErrorCustom(19)" in str(repeated.err()), str(repeated))
    check(vm.get_account(MARKET) == accepted_market, "replay changed the accepted state")
    rows["repeated observation sequence"] = {
        "cu": repeated.meta().compute_units_consumed(), "error": str(repeated.err()),
    }
    return {
        "runtime": f"Solders LiteSVM {solders.__version__}",
        "elf_sha256": sha256(elf).hexdigest(),
        "elf_bytes": len(elf),
        "rpc_snapshot_sha256": snapshot["data_sha256"],
        "init_cu": init.meta().compute_units_consumed(),
        "market_post_state_checked": True,
        "cases": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path)
    parser.add_argument("host_probe", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.elf, args.host_probe), indent=2))
