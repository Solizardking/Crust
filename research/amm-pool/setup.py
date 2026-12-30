"""Puts the pool on a test network: program, two test tokens, one pool with tokens in it.

    Use a newly built/reviewed candidate, with its SHA-256 and an explicitly
    pinned private validator genesis. The historical ELF is replay-only.
    Devnet requires an explicit --devnet flag and the exact official URL.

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

DEVNET = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
MAINNET = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"
TESTNET = "4uhcVJyU9pJkvQyS88uRDiswHXSCkY3zQawwpjk2NsNY"
LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost):\d+")
HISTORICAL_SHA256 = "7553956ddc93d4280e35f20d1c60c5b5e6b8b48e6ea35a3355bc9605ae02ab23"
LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
TOKENS = (("tSOL", "Test SOL", 100_000 * 10**6), ("tUSD", "Test USD", 6_000_000 * 10**6))                          # 6 decimals; this is what the pool starts with


def expected_genesis(url, devnet, local_genesis):
    if devnet:
        if url != "https://api.devnet.solana.com" or local_genesis is not None:
            raise ValueError("Devnet requires its official URL and no local genesis")
        return DEVNET
    if not LOCAL.fullmatch(url) or not local_genesis:
        raise ValueError("local mode requires a loopback URL and --local-genesis from your private validator")
    if local_genesis in (MAINNET, TESTNET, DEVNET):
        raise ValueError("a public network cannot be a private local validator")
    Hash.from_string(local_genesis)
    return local_genesis


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("RPC redirects are not allowed")


class Link:
    def __init__(self, url, payer, genesis):
        self.url, self.payer, self.genesis = url, payer, genesis
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def check_network(self):
        if self.rpc("getGenesisHash") != self.genesis:
            raise SystemExit("this is another network")

    def rpc(self, method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        with self.opener.open(urllib.request.Request(self.url, body, {"content-type": "application/json", "user-agent": "python"}), timeout=20) as reply:
            answer = json.load(reply)
        if "error" in answer:
            raise SystemExit(f"{method}: {json.dumps(answer['error'])[:1500]}")
        return answer["result"]

    def data(self, key):
        value = self.rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": "confirmed"})["value"]
        return value and base64.b64decode(value["data"][0])

    def send(self, name, instructions, *signers):
        self.check_network()
        latest = Hash.from_string(self.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
        self.check_network()
        done = Transaction([self.payer, *signers], Message(instructions, self.payer.pubkey()), latest)
        self.check_network()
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
    account = link.rpc("getAccountInfo", str(program), {"encoding": "base64", "commitment": "confirmed"})["value"]
    if account is None:
        return None
    data = base64.b64decode(account["data"][0])
    if account["owner"] != str(LOADER) or not account["executable"] or len(data) != 36 or data[:4] != b"\x02\0\0\0":
        raise SystemExit("invalid existing upgradeable program")
    address = Pubkey.from_bytes(data[4:36])
    expected = Pubkey.find_program_address([bytes(program)], LOADER)[0]
    found = link.rpc("getAccountInfo", str(address), {"encoding": "base64", "commitment": "confirmed"})["value"]
    if address != expected or not found or found["owner"] != str(LOADER) or found["executable"]:
        raise SystemExit("invalid ProgramData account")
    raw = base64.b64decode(found["data"][0])
    if len(raw) < 45 or raw[:4] != b"\x03\0\0\0" or raw[12] not in (0, 1):
        raise SystemExit("invalid ProgramData layout")
    return raw


def deploy(link, args, program):
    want = args.elf.read_bytes()
    if hashlib.sha256(want).hexdigest() != args.elf_sha256 or args.elf_sha256 == HISTORICAL_SHA256:
        raise SystemExit("use a reviewed rebuilt candidate with its exact SHA-256, not the historical test ELF")
    link.check_network()
    if not deployed(link, program):
        # With a key file of our own for the upload, a broken upload can go on, and the tool prints no recovery words.
        upload = args.program.with_name(args.program.stem + "-upload.json")
        if not upload.exists():
            upload.touch(0o600)
            upload.write_text(json.dumps(list(bytes(Keypair()))))
        link.check_network()
        subprocess.run([args.solana, "program", "deploy", str(args.elf), "--url", args.url, "--keypair", str(args.payer), "--program-id", str(args.program), "--buffer", str(upload), "--max-len", str(len(want) + 1_024), "--use-rpc", "--commitment", "confirmed"], check=True)
    link.check_network()
    found = deployed(link, program)
    if not found or found[45:45 + len(want)] != want or any(found[45 + len(want):]):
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
    parser.add_argument("--local-genesis", help="genesis hash pinned from the isolated private test validator")
    parser.add_argument("--elf", required=True, type=Path, help="reviewed candidate ELF")
    parser.add_argument("--elf-sha256", required=True, help="candidate ELF SHA-256 from the independent review")
    parser.add_argument("--solana", default="solana")
    args = parser.parse_args()
    try:
        genesis = expected_genesis(args.url, args.devnet, args.local_genesis)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    if not re.fullmatch(r"[0-9a-f]{64}", args.elf_sha256):
        raise SystemExit("expected lowercase hexadecimal ELF SHA-256")
    load = lambda path: Keypair.from_bytes(bytes(json.loads(path.read_text())))
    link, program = Link(args.url, load(args.payer), genesis), load(args.program).pubkey()
    link.check_network()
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
        "schema": "crust/amm-pool/v1", "network": "devnet" if args.devnet else "local", "genesis": genesis, "program": str(program), "elf_sha256": sha256, "elf_bytes": len(args.elf.read_bytes()), "upgrade_authority": authority and str(authority),
        "writes_enabled": False, "qualification": "pending-independent-requalification",
        "pool": str(pool.key), "x": token(pool.x), "y": token(pool.y), "vault_x": str(pool.vault_x), "vault_y": str(pool.vault_y), "shares": str(pool.shares), "test_authority": str(client.test_authority(program))}, indent=1) + "\n")
    print(json.dumps({"pool": str(pool.key), "reserves": client.reserves(link.data(pool.key))}))


if __name__ == "__main__":
    main()
