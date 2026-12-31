"""Puts the pool on a test network: program, two test tokens, one pool with tokens in it.

    python setup.py --url http://127.0.0.1:8899 --payer KEY.json --program KEY.json --out amm-pool.json
    python setup.py --url https://api.devnet.solana.com --devnet --payer ... --program ... --out ...

Key files stay where they are and are never printed. It refuses mainnet. It can be run again: a step that is done is left out.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import time
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client                                                                                                       # noqa: E402
from client import SYSTEM, TOKEN, wallet_account                                                                    # noqa: E402
from solders.hash import Hash                                                                                       # noqa: E402
from solders.instruction import AccountMeta, Instruction                                                            # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

DEVNET, LOCAL = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG", re.compile(r"http://(127\.0\.0\.1|localhost):\d+")
ELF = HERE / "artifacts/crust_pool_test.so"
LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
TOKENS = (("tSOL", "Test SOL", 100_000 * 10**6), ("tUSD", "Test USD", 6_000_000 * 10**6))                          # 6 decimals; this is what the pool starts with


class Link:
    def __init__(self, url, payer):
        self.url, self.payer = url, payer

    def rpc(self, method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        with urllib.request.urlopen(urllib.request.Request(self.url, body, {"content-type": "application/json", "user-agent": "python"}), timeout=20) as reply:
            answer = json.load(reply)
        if "error" in answer:
            raise SystemExit(f"{method}: {json.dumps(answer['error'])[:1500]}")
        return answer["result"]

    def data(self, key):
        value = self.rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": "confirmed"})["value"]
        return value and base64.b64decode(value["data"][0])

    def send(self, name, instructions, *signers):
        latest = Hash.from_string(self.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
        done = Transaction([self.payer, *signers], Message(instructions, self.payer.pubkey()), latest)
        signature = self.rpc("sendTransaction", base64.b64encode(bytes(done)).decode(), {"encoding": "base64", "preflightCommitment": "confirmed"})
        for _ in range(60):
            status = self.rpc("getSignatureStatuses", [signature])["value"][0]
            if status and status.get("confirmationStatus") in ("confirmed", "finalized"):
                if status["err"]:
                    raise SystemExit(f"{name}: {status['err']}")
                print(json.dumps({"step": name, "signature": signature}), flush=True)
                return signature
            time.sleep(1)
        raise SystemExit(f"{name}: not confirmed. Look before you run this again: {signature}")


def deployed(link, program):
    account = link.data(program)
    return account and link.data(Pubkey.from_bytes(account[4:36]))


def deploy(link, args, program):
    want = ELF.read_bytes()
    if not deployed(link, program):
        # With a key file of our own for the upload, a broken upload can go on, and the tool prints no recovery words.
        upload = args.program.with_name(args.program.stem + "-upload.json")
        if not upload.exists():
            upload.touch(0o600)
            upload.write_text(json.dumps(list(bytes(Keypair()))))
        subprocess.run([args.solana, "program", "deploy", str(ELF), "--url", args.url, "--keypair", str(args.payer), "--program-id", str(args.program), "--buffer", str(upload), "--max-len", str(len(want) + 1_024), "--use-rpc", "--commitment", "confirmed"], check=True)
    found = deployed(link, program)
    if found[45:45 + len(want)] != want or any(found[45 + len(want):]):
        raise SystemExit("another program is deployed there")
    return hashlib.sha256(want).hexdigest(), Pubkey.from_bytes(found[13:45]) if found[12] else None


def new_mint(link, name, amount, program, mint):
    owner = link.payer.pubkey()
    if link.data(mint.pubkey()):
        return
    rent = link.rpc("getMinimumBalanceForRentExemption", 82)
    account = wallet_account(owner, mint.pubkey())
    link.send(f"{name}: make the token, fill the first account, give the mint to the program", [
        Instruction(SYSTEM, struct.pack("<IQQ", 0, rent, 82) + bytes(TOKEN), [AccountMeta(owner, True, True), AccountMeta(mint.pubkey(), True, True)]),
        Instruction(TOKEN, b"\x14\6" + bytes(owner) + b"\0", [AccountMeta(mint.pubkey(), False, True)]),
        client.open_account(owner, owner, mint.pubkey()),
        Instruction(TOKEN, struct.pack("<BQ", 7, amount), [AccountMeta(mint.pubkey(), False, True), AccountMeta(account, False, True), AccountMeta(owner, True, False)]),
        Instruction(TOKEN, b"\6\0\1" + bytes(client.test_authority(program)), [AccountMeta(mint.pubkey(), False, True), AccountMeta(owner, True, False)])], mint)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("payer", "program", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--devnet", action="store_true", help="the owner allowed this deployment on Devnet")
    parser.add_argument("--solana", default="solana")
    args = parser.parse_args()
    if not LOCAL.fullmatch(args.url) and not (args.devnet and args.url == "https://api.devnet.solana.com"):
        raise SystemExit("only a node on this machine, or Devnet with --devnet")
    load = lambda path: Keypair.from_bytes(bytes(json.loads(path.read_text())))
    link, program = Link(args.url, load(args.payer)), load(args.program).pubkey()
    genesis = link.rpc("getGenesisHash")
    if args.devnet != (genesis == DEVNET):
        raise SystemExit("this is another network")
    sha256, authority = deploy(link, args, program)
    print(json.dumps({"program": str(program), "sha256": sha256, "may_replace_it": str(authority)}), flush=True)

    # The two token addresses come from the program's key file, so that a second run finds them again.
    seed = bytes(load(args.program))[:32]
    mints = {name: Keypair.from_seed(hashlib.sha256(b"crust-pool test token " + name.encode() + seed).digest()) for name, _, _ in TOKENS}
    for name, _, amount in TOKENS:
        new_mint(link, name, amount, program, mints[name])
    owner, pool = link.payer.pubkey(), client.Pool(program, *(mint.pubkey() for mint in mints.values()))
    if not link.data(pool.key):
        link.send("make the pool", [pool.create(owner)])
    if client.reserves(link.data(pool.key)) == (0, 0):
        amounts = {mints[name].pubkey(): amount for name, _, amount in TOKENS}
        link.send("fill the pool", [client.open_account(owner, owner, pool.shares), pool.add(owner, amounts[pool.x], amounts[pool.y])])
    names = {str(mints[symbol].pubkey()): {"symbol": symbol, "name": name} for symbol, name, _ in TOKENS}
    token = lambda mint: {"mint": str(mint), "decimals": 6, **names[str(mint)]}
    args.out.write_text(json.dumps({
        "schema": "crust/amm-pool/v1", "network": "devnet" if args.devnet else "local", "genesis": genesis, "program": str(program), "elf_sha256": sha256, "elf_bytes": len(ELF.read_bytes()), "upgrade_authority": authority and str(authority),
        "pool": str(pool.key), "x": token(pool.x), "y": token(pool.y), "vault_x": str(pool.vault_x), "vault_y": str(pool.vault_y), "shares": str(pool.shares), "test_authority": str(client.test_authority(program))}, indent=1) + "\n")
    print(json.dumps({"pool": str(pool.key), "reserves": client.reserves(link.data(pool.key))}))


if __name__ == "__main__":
    main()
