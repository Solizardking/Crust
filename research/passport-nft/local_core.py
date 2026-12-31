#!/usr/bin/env python3
"""Run the real Metaplex Core program in a local VM and write down every account it makes.

  python3 research/passport-nft/local_core.py CORE.so [--write]

CORE.so is the program that Devnet and Mainnet both run (read 2026-12-31). Its hash is taken without the zeros at the end. The run needs the
`solders` package and Node, uses no network, and signs only with fixed test keys that hold nothing.
The instruction is the one that site/card.js builds, so this also tests the code that people use.
"""
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "evidence/core-local.json"
CORE = Pubkey.from_string("CoREENxT6tW1HoK8ypY1SxRMZTcVPm7R94rH4PZNhX7d")
SHA256 = "af40bd111c783e4c4bf28fa1d36297db012cfcc3838a75a3a5a8361546742eb4"
CARD = "764e8a0faf4479e4d5cc979cd556e3e4fce1220571f75e4f0d09492761e2d44a"
issuer, holder, stranger = (Keypair.from_seed(bytes([i]) * 32) for i in (1, 2, 3))
none, system = AccountMeta(CORE, False, False), AccountMeta(Pubkey.default(), False, False)
borsh = lambda s: len(s.encode()).to_bytes(4, "little") + s.encode()


def main():
    program = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(program.rstrip(b"\0")).hexdigest() != SHA256:
        raise SystemExit("this is not the pinned Core program")
    index = json.loads((ROOT / "site/cards/index.json").read_bytes())
    entry = index["cards"][CARD]
    meta = json.loads((ROOT / f"site/cards/{entry['card']}.json").read_bytes())
    name, uri = meta["name"], index["base"] + entry["card"] + ".json"
    svm = LiteSVM()
    svm.add_program(CORE, program)
    for k in (issuer, holder, stranger):
        svm.airdrop(k.pubkey(), 10**9)
    steps = []

    def note(step, result, asset):
        ok, account = not hasattr(result, "err"), svm.get_account(asset)
        steps.append({"step": step, "accepted": ok, "units": (result if ok else result.meta()).compute_units_consumed(),
                      "owner": str(account.owner) if account else None, "lamports": account.lamports if account else 0,
                      "account": bytes(account.data).hex() if account else None})
        svm.expire_blockhash()

    def send(step, asset, signer, data, accounts, *more):
        ix = Instruction(CORE, data, accounts)
        note(step, svm.send_transaction(Transaction([signer, *more], Message([ix], signer.pubkey()), svm.latest_blockhash())), asset.pubkey())

    # 1. The browser's own transaction, signed here.
    asset = Keypair.from_seed(bytes([9]) * 32)
    built = subprocess.run(["node", str(HERE / "build_tx.mjs"), str(issuer.pubkey()), str(asset.pubkey()), name, uri, str(svm.latest_blockhash())],
                           capture_output=True, text=True, check=True).stdout
    raw = base64.b64decode(built)
    message = Message.from_bytes(raw[129:])
    note("the page mints a card", svm.send_transaction(Transaction.populate(message, [issuer.sign_message(raw[129:]), asset.sign_message(raw[129:])])), asset.pubkey())
    me = lambda k, w=False: AccountMeta(k.pubkey(), True, w)
    a = AccountMeta(asset.pubkey(), False, True)
    update = b"\x0f\1" + borsh("Other name") + b"\0\0"
    transfer = lambda to: [a, none, me(who, True), none, AccountMeta(to.pubkey(), False, False), system, none]
    who = stranger
    send("a stranger tries to take it", asset, stranger, b"\x0e\0", transfer(stranger))
    who = issuer
    send("the issuer gives it to a holder", asset, issuer, b"\x0e\0", transfer(holder))
    who = holder
    send("the holder tries to rename it", asset, holder, update, [a, none, me(holder, True), none, system, none])
    # 2. The lock: name and address can never change after it.
    send("the issuer locks the metadata", asset, issuer, b"\x02" + b"\x0c" + b"\0", [a, none, me(issuer, True), none, system, none])
    send("the issuer tries to rename it after the lock", asset, issuer, update, [a, none, me(issuer, True), none, system, none])
    send("the holder passes it on after the lock", asset, holder, b"\x0e\0", transfer(stranger))
    # 3. A copy by someone else, with the same name and files.
    copy = Keypair.from_seed(bytes([10]) * 32)
    send("a stranger mints a copy", copy, stranger, b"\0\0" + borsh(name) + borsh(uri) + b"\1" + bytes(4),
         [me(copy, True), none, none, me(stranger, True), none, none, system, none], copy)
    send("the stranger renames the copy", copy, stranger, update, [AccountMeta(copy.pubkey(), False, True), none, me(stranger, True), none, system, none])
    data = json.dumps({"schema": "crust/passport-nft-local/v1", "program": str(CORE), "program_sha256": SHA256, "vm": "LiteSVM in solders 0.29.0",
                       "issuer": str(issuer.pubkey()), "holder": str(holder.pubkey()), "stranger": str(stranger.pubkey()), "card": entry["card"], "art": entry["art"], "steps": steps}, indent=1) + "\n"
    for s in steps:
        print("accepted" if s["accepted"] else "refused ", s["units"], len(s["account"]) // 2, s["step"])
    if "--write" in sys.argv:
        OUT.write_text(data)
    elif OUT.read_text() != data:
        raise SystemExit("the recorded run is different")


main()
