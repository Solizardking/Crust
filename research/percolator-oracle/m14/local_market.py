"""Start a loopback Agave market preloaded from the exact M13 fixture."""

import argparse
import base64
import json
from pathlib import Path
import re
import struct
import sys
import subprocess
import tempfile
import time

from solders.account import Account
from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.transaction import Transaction

from native.agave_replay import ready_blockhash, rpc, simulate, verify_image
from replay import check
from replay_market import (
    CRANKER, FEED_ACCOUNT, MARKET, MINT, PORTFOLIO, RECEIVER, ROOT as M13, WRAPPER,
    load_snapshot, profile, setup_market,
)

def account_file(root, key, account):
    data = base64.b64encode(account.data).decode()
    path = root / f"{key}.json"
    path.write_text(json.dumps({"pubkey": str(key), "account": {
        "lamports": account.lamports, "owner": str(account.owner),
        "executable": account.executable, "rentEpoch": account.rent_epoch,
        "data": [data, "base64"], "space": len(account.data),
    }}))
    return ["--account", str(key), str(path)]


def wait_for_rpc(child, port, log):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        check(child.poll() is None, f"validator exited; see {log}")
        try:
            if rpc(port, "getHealth") == "ok":
                return
        except (OSError, RuntimeError):
            time.sleep(0.25)
    raise RuntimeError(f"local RPC did not become healthy; see {log}")


def rpc_account(port, key):
    value = rpc(port, "getAccountInfo", str(key), {
        "encoding": "base64", "commitment": "finalized",
    })["value"]
    check(bool(value), f"missing account {key}")
    return value, base64.b64decode(value["data"][0], validate=True)


def market_descriptor(port, setup):
    return {
        "cluster": "localnet", "rpc_url": f"http://127.0.0.1:{port}",
        "percolator_program_id": str(WRAPPER), "market_group_address": str(MARKET),
        "asset_index": 0, "market_generation": 1, "portfolio_address": str(PORTFOLIO),
        "sol_usd_fixture_address": str(FEED_ACCOUNT),
        "wrapper_elf_sha256": setup["elf_sha256"],
        "genesis_market_profile": setup["profile"],
    }


def verify_market(args, root, setup, update, publish_time, log):
    port = args.rpc_port
    chain_version = rpc(port, "getVersion")
    check(chain_version["solana-core"] == "4.5.2", "expected Agave 4.5.2 RPC")
    deployment_slot = verify_image(port, WRAPPER, setup["elf"])
    visible_slot = max(deployment_slot, setup["profile"]["last_good_slot"])
    slot, blockhash = ready_blockhash(port, visible_slot, timeout=25)
    vm = setup["vm"]
    for key, original in ((MARKET, vm.get_account(MARKET)),
                          (PORTFOLIO, vm.get_account(PORTFOLIO)),
                          (MINT, vm.get_account(MINT)), (FEED_ACCOUNT, update)):
        value, data = rpc_account(port, key)
        check(value["owner"] == str(original.owner) and data == original.data, f"wrong genesis account {key}")

    metas = [
        AccountMeta(CRANKER, True, True), AccountMeta(MARKET, False, True),
        AccountMeta(PORTFOLIO, False, True), AccountMeta(FEED_ACCOUNT, False, False),
    ]
    ix = Instruction(WRAPPER, bytes.fromhex(setup["abi"]["crank"]), metas)
    message = Message.new_with_blockhash(
        [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000), ix],
        CRANKER, Hash.from_string(blockhash),
    )
    tx = base64.b64encode(bytes(Transaction.new_unsigned(message))).decode()
    result = simulate(port, tx, slot, "local-market-crank", None, log, [str(MARKET)])
    post = result["accounts"][0]
    check(post["owner"] == str(WRAPPER), "wrong simulated market owner")
    post_data = base64.b64decode(post["data"][0], validate=True)
    price = struct.unpack_from("<q", update.data, 73)[0] // 100
    # The request may run in a later finalized bank than the blockhash slot.
    # The configured market slot and the crank slot are both read from the actual replay.
    path = root / "simulated-market.bin"
    path.write_bytes(post_data)
    state = json.loads(subprocess.check_output([args.probe, "profile", path]))
    check(state["last_good_slot"] >= slot, "oracle slot did not advance")
    state = profile(args.probe, Account(post["lamports"], post_data, WRAPPER, False, 0),
                    price, publish_time, state["last_good_slot"])
    _, live = rpc_account(port, MARKET)
    check(live == vm.get_account(MARKET).data, "simulation unexpectedly persisted state")
    return {
        **market_descriptor(port, setup),
        "status": "agave_rpc_verified", "genesis_hash": rpc(port, "getGenesisHash"),
        "agave": chain_version, "simulated_crank_profile": state,
        "simulated_crank_cu": result["unitsConsumed"],
        "simulated_update_persisted": False, "source": "local fixture with rebased timestamps",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validator", type=Path)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rpc-port", type=int, default=18999)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-only", action="store_true", help="stop after the smoke check")
    mode.add_argument("--prepare-only", action="store_true", help="write fixtures without starting Agave")
    args = parser.parse_args()
    for name in ("validator", "elf", "probe", "output"):
        value = getattr(args, name)
        if value is not None:
            setattr(args, name, value.expanduser().resolve())
    check(1024 <= args.rpc_port <= 65533, "invalid RPC port")
    if not args.prepare_only:
        if args.validator is None:
            parser.error("--validator is required unless --prepare-only is used")
        version = subprocess.check_output([args.validator, "--version"], text=True, timeout=10)
        check(re.match(r"solana-test-validator 4\.5\.2\s", version), "expected Agave 4.5.2 executable")
    setup = setup_market(args.elf, args.probe)
    args.output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="local-market-", dir=args.output))
    log = root / "validator.log"
    snapshots = setup["vm"]
    extra = []
    for key in (MARKET, PORTFOLIO, MINT):
        extra += account_file(root, key, snapshots.get_account(key))
    receipt = root / "market.json"
    descriptor = {**market_descriptor(args.rpc_port, setup), "status": "fixtures_prepared",
                  "genesis_account_files": [f"{key}.json" for key in (MARKET, PORTFOLIO, MINT)]}
    receipt.write_text(json.dumps(descriptor, indent=2) + "\n")
    print(f"Market descriptor: {receipt}", file=sys.stderr)
    if args.prepare_only:
        print(receipt.read_text(), end="")
        return
    _, observed, _, _ = load_snapshot(M13 / "sol_receiver_update.json")
    publish_time = int(time.time()) - 2
    data = bytearray(observed)
    # The archived update is over the live age limit. Rebase this local fixture only.
    struct.pack_into("<qq", data, 93, publish_time, publish_time - 1)
    update = Account(10**7, bytes(data), RECEIVER, False, 0)
    extra += account_file(root, FEED_ACCOUNT, update)
    with log.open("w") as out:
        child = subprocess.Popen([
            str(args.validator), "--ledger", str(root / "ledger"),
            "--bind-address", "127.0.0.1", "--rpc-port", str(args.rpc_port),
            "--faucet-port", str(args.rpc_port + 2), "--dynamic-port-range", "21000-21100",
            "--mint", str(CRANKER), "--bpf-program", str(WRAPPER), str(args.elf), *extra,
        ], cwd=root, stdout=out, stderr=subprocess.STDOUT)
        try:
            wait_for_rpc(child, args.rpc_port, log)
            report = verify_market(args, root, setup, update, publish_time, log)
            receipt.write_text(json.dumps(report, indent=2) + "\n")
            print(receipt.read_text(), end="", flush=True)
            if not args.check_only:
                check(child.wait() == 0, f"validator exited; see {log}")
        except KeyboardInterrupt:
            pass
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    main()
