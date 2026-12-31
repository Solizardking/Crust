#!/usr/bin/env python3
"""Run a private Agave 4.5.2 node on this machine three times over one ledger, with token transactions, and keep what its Geyser plugin was told.

    python research/crust-index-handoff/capture.py --validator solana-test-validator --plugin libcrust_geyser_source.so --work NEW_DIR --out CAPTURE_DIR

Loopback only. The keys come from public labels, so everybody has them: they are worth nothing and must never be used on a public cluster.
The node makes its own identity in the work folder; that folder is not part of the capture.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import signal
import struct
import subprocess
import time
import urllib.request

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.transaction import VersionedTransaction

RUNS = ("first", "second", "third")
RPC = "http://127.0.0.1:18899"
SYSTEM, RENT = Pubkey.default(), Pubkey.from_string("SysvarRent111111111111111111111111111111111")
TOKEN, TOKEN_2022 = (Pubkey.from_string(k) for k in ("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"))
ASSOCIATED = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
FROZEN = re.compile(r"bank frozen: (\d+) hash: (\w+) signature_count: (\d+) last_blockhash: (\w+) capitalization: (\d+), accounts_lt_hash checksum: (\w+)")


def key(label: str) -> Keypair:
    return Keypair.from_seed(hashlib.sha256(f"crust public test key, worth nothing: {label}".encode()).digest())


PAYER, OTHER = key("payer"), key("other")


def rpc(method: str, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(RPC, body, {"Content-Type": "application/json"}), timeout=10) as answer:
        said = json.load(answer)
    if "error" in said:
        raise RuntimeError(said["error"])
    return said["result"]


def send(*instructions: Instruction, signers=(), fails: bool = False) -> None:
    signers = [PAYER, *signers]
    blockhash = Hash.from_string(rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
    tx = VersionedTransaction(MessageV0.try_compile(PAYER.pubkey(), list(instructions), [], blockhash), signers)
    name = rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})
    for _ in range(200):
        status = rpc("getSignatureStatuses", [name])["value"][0]
        if status and status["confirmationStatus"] in ("confirmed", "finalized"):
            if (status["err"] is not None) != fails:
                raise RuntimeError(f"{name}: {status['err']}")
            return
        time.sleep(0.05)
    raise RuntimeError(f"{name} did not land")


def token(program: Pubkey, data: bytes, *accounts) -> Instruction:
    """Accounts are (key, signs, is written)."""
    return Instruction(program, data, [AccountMeta(*a) for a in accounts])


def create(new: Keypair, size: int, program: Pubkey) -> Instruction:
    rent = rpc("getMinimumBalanceForRentExemption", size)
    return token(SYSTEM, struct.pack("<IQQ", 0, rent, size) + bytes(program), (PAYER.pubkey(), True, True), (new.pubkey(), True, True))


def associated(owner: Pubkey, mint: Pubkey, program: Pubkey) -> tuple[Pubkey, Instruction]:
    at, _ = Pubkey.find_program_address([bytes(owner), bytes(program), bytes(mint)], ASSOCIATED)
    return at, token(ASSOCIATED, b"\1", (PAYER.pubkey(), True, True), (at, False, True), (owner, False, False), (mint, False, False), (SYSTEM, False, False),
                     (program, False, False))


def lifecycle(program: Pubkey, label: str) -> None:
    """A mint and two accounts: opened, filled, moved, lent, frozen, burnt and one of them closed. One transfer fails."""
    me, other, mint = PAYER.pubkey(), OTHER.pubkey(), key(f"{label} mint")
    m = mint.pubkey()
    send(create(mint, 82, program), token(program, bytes([20, 6]) + bytes(me) + b"\1" + bytes(me), (m, False, True)), signers=[mint])
    a, open_a = associated(me, m, program)
    b, open_b = associated(other, m, program)
    send(open_a, open_b)
    amount = lambda n, v: bytes([n]) + struct.pack("<Q", v)                                         # noqa: E731
    send(token(program, amount(7, 1_000_000), (m, False, True), (a, False, True), (me, True, False)))
    # Three writes of one account in one transaction, and two transactions as close together as they get
    send(*(token(program, amount(3, v), (a, False, True), (b, False, True), (me, True, False)) for v in (1000, 2000, 3000)))
    send(token(program, amount(3, 10**12), (a, False, True), (b, False, True), (me, True, False)), fails=True)
    send(token(program, amount(4, 500), (a, False, True), (other, False, False), (me, True, False)))
    send(token(program, b"\5", (a, False, True), (me, True, False)))
    send(token(program, b"\12", (b, False, True), (m, False, False), (me, True, False)))
    send(token(program, b"\13", (b, False, True), (m, False, False), (me, True, False)))
    send(token(program, amount(8, 6000), (b, False, True), (m, False, True), (OTHER.pubkey(), True, False)), signers=[OTHER])
    send(token(program, b"\11", (b, False, True), (me, False, True), (OTHER.pubkey(), True, False)), signers=[OTHER])


def second_run(program: Pubkey, label: str) -> None:
    """After a restart: the closed account is opened again if need be, and gets something."""
    me, m = PAYER.pubkey(), key(f"{label} mint").pubkey()
    a, _ = associated(me, m, program)
    b, open_b = associated(OTHER.pubkey(), m, program)
    opened = rpc("getAccountInfo", str(b), {"encoding": "base64", "commitment": "confirmed"})["value"] is not None
    send(*[] if opened else [open_b], token(program, b"\3" + struct.pack("<Q", 77), (a, False, True), (b, False, True), (me, True, False)))


def snapshot(ledger: Path) -> None:
    """Wait until the node has written a snapshot, which it does every 100 slots."""
    for _ in range(900):
        if any(ledger.glob("snapshot-*.tar.zst")):
            return
        time.sleep(0.1)
    raise RuntimeError("no snapshot")


def node(args, name: str, work) -> None:
    config, log, raw = args.work / f"{name}.json", args.work / f"{name}.log", args.work / f"{name}.jsonl"
    config.write_text(json.dumps({"libpath": str(args.plugin), "out": str(raw), "session": name}))
    with log.open("wb") as out:
        process = subprocess.Popen([args.validator, "--ledger", args.work / "ledger", "--mint", str(PAYER.pubkey()), "--geyser-plugin-config", config, "--rpc-port", "18899",
                                    "--faucet-port", "19900", "--bind-address", "127.0.0.1", "--log"], stdout=out, stderr=subprocess.STDOUT)
        try:
            for _ in range(300):
                try:
                    if rpc("getSlot", {"commitment": "finalized"}) > 0:
                        break
                except OSError:
                    pass
                time.sleep(0.1)
            args.genesis = rpc("getGenesisHash")
            work()
            last = rpc("getSlot", {"commitment": "confirmed"})
            while rpc("getSlot", {"commitment": "finalized"}) <= last + 1:
                time.sleep(0.1)
        finally:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(60)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("plugin", "work", "out"):
        parser.add_argument(f"--{name}", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--validator", required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True)
    args.out.mkdir(parents=True, exist_ok=True)
    node(args, "first", lambda: (lifecycle(TOKEN, "legacy"), lifecycle(TOKEN_2022, "2022")))
    node(args, "second", lambda: (second_run(TOKEN, "legacy"), second_run(TOKEN_2022, "2022"), snapshot(args.work / "ledger")))
    node(args, "third", lambda: second_run(TOKEN, "legacy"))
    import zstandard
    files = {}
    for name in RUNS:
        raw = (args.work / f"{name}.jsonl").read_bytes()
        banks = [dict(zip(("slot", "bank_hash", "signatures", "blockhash", "capitalization", "accounts_hash"), row)) for row in FROZEN.findall((args.work / f"{name}.log").read_text())]
        for file, content in ((f"{name}.jsonl", raw), (f"{name}-banks.json", json.dumps(banks, indent=0).encode())):
            (args.out / f"{file}.zst").write_bytes(zstandard.ZstdCompressor(level=19).compress(content))
            files[file] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
    version = subprocess.run([args.validator, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    (args.out / "manifest.json").write_text(json.dumps({
        "schema": "crust/geyser-capture/v1", "source": version, "plugin_sha256": hashlib.sha256(args.plugin.read_bytes()).hexdigest(),
        "validator_sha256": hashlib.sha256(Path(args.validator).read_bytes()).hexdigest(), "network": "one private node on 127.0.0.1", "genesis": args.genesis, "files": files}, indent=1) + "\n")


if __name__ == "__main__":
    main()
