#!/usr/bin/env python3
"""Run Rootbit's vault in LiteSVM with instructions from the Crust-generated clients.

    ROOTBIT=/path/to/rootbit-tools python3 -m native.rootbit_vault_runtime --check

1. Rootbit 4.0.0 compiles `vault.root`. The ELF and the manifest must have the pinned hashes.
2. `crust client-gen` generates the clients from that manifest. They must equal
   `fixtures/rootbit-abi-1/v2/clients`.
3. The TypeScript and the Rust client pack every case. Their bytes and metas go to the ELF as they are.
4. The status and all account bytes, owners and lamports after the call must be the ones that
   `outcome` derives from the vault's rules, and for Rootbit's own eight cases the ones that
   Rootbit recorded.

This is a runtime check. The encoding checks are in `fixtures/rootbit-abi-1/v2`. Nothing is signed,
sent or deployed. Needs `solders==0.29.0`, Node 22 and cargo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "fixtures/rootbit-abi-1/v2"
RECEIPT = ROOT / "native/receipts/rootbit-vault-runtime.json"
PROFILE = "protocols/rootbit-abi-1"
ROOTBIT_COMMIT = "20ccc26835db8e7aab70d1988be633579abcb01f"
PINS = {  # files of that Rootbit commit
    PROFILE + "/vault.root": "34c99a4a3de7bc158024ac52708dd385f0c1630ea1f2eebf41e440ceb3ae4a1b",
    PROFILE + "/execute.rs": "3f2a363538763d557a001a6884f05a134109d63ff22c5752641e76bc79fa8041",
    "reports/c03/execution.json": "55312c595e71c5812284d5cab49f2855cf15c9c1fe706a5f984f35f9381847f3",
}
SO_SHA256 = "c359a2dffd7d9d0541b3da95b0de3c9b464ff25cbd4c8459ac48513f11fcc2db"
MANIFEST_SHA256 = "5e0403671df2250ee5ce96f05740bb9e0979e336c6e620519879ed81519c522b"
U64 = 2**64 - 1
LAMPORTS = 10_000_000
UNAUTHORIZED, INSUFFICIENT_FUNDS, INVALID_AMOUNT = 16, 17, 18
# The addresses, stored bump and holder of Rootbit's execute.rs.
PAYER, AUTHORITY, DELEGATE, VAULT, MINT, PROGRAM = (bytes([n]) * 32 for n in range(31, 37))
ACCOUNTS = {"authority": AUTHORITY, "delegate": DELEGATE, "vault": VAULT, "mint": MINT}
HOLDER, STORED_BUMP = b"\x07" * 32, 99
SYSTEM = bytes(32)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, text):
    if not condition:
        raise SystemExit("FAILED: " + text)


def tree_hashes(folder):
    """{relative path: SHA-256} of the files in a generated client folder. Leaves out build output."""
    names = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    return {name: sha(path.read_bytes()) for name, path in sorted(names.items())
            if "target" not in name.split("/") and not name.endswith("Cargo.lock")}


# --- the program and the clients -----------------------------------------------
def compile_vault(rootbit, work):
    """(ELF, {client file: SHA-256}). Checks the pins, the manifest and the generated clients on the way."""
    for name, digest in PINS.items():
        require(sha((rootbit / name).read_bytes()) == digest, f"{name} is not the file at {ROOTBIT_COMMIT}")
    for kind in ("so", "idl"):
        subprocess.run([sys.executable, "-B", str(rootbit / "rootbit.py"), "build", str(rootbit / PROFILE / "vault.root"),
                        "--emit", kind, "-o", str(work / f"vault.{kind}")], check=True, capture_output=True)
    elf, manifest = ((work / f"vault.{kind}").read_bytes() for kind in ("so", "idl"))
    require(sha(elf) == SO_SHA256, "the ELF differs from Rootbit's execution.json")
    require(sha(manifest) == MANIFEST_SHA256 and manifest == (V2 / "manifest.rootbit-abi-1.json").read_bytes(),
            "the manifest differs from the v2 fixture")
    out = work / "clients"
    subprocess.run([sys.executable, "-B", "-m", "crustcli", "client-gen", str(work / "vault.idl"), "--out-dir", str(out)],
                   check=True, capture_output=True, cwd=ROOT)
    made, kept = tree_hashes(out), tree_hashes(V2 / "clients")
    differ = sorted(name for name in made.keys() | kept.keys() if made.get(name) != kept.get(name))
    require(not differ, f"generated clients differ from the v2 fixture: {', '.join(differ)}")
    return elf, made


CLIENTS = {
    "typescript": ["node", "--experimental-strip-types", str(V2 / "examples/ts/peer-replay.ts")],
    "rust": ["cargo", "run", "-q", "--locked", "--manifest-path", str(V2 / "examples/rust/Cargo.toml"),
             "--example", "peer_replay", "--"],
}


def pack(client, cases, work):
    """[(data, metas)] from a generated client. `peer-replay` only passes values through."""
    path = work / "inputs.json"
    path.write_text(json.dumps({
        "profile": "rootbit-abi-1", "manifest": MANIFEST_SHA256,
        "accounts": [{"name": name, "key": key.hex()} for name, key in ACCOUNTS.items()],
        "cases": [{"amount": str(c["amount"]), "bump": c["bump"], "owner": c["owner"].hex()} for c in cases]}))
    done = subprocess.run([*CLIENTS[client], str(path)], capture_output=True, text=True, cwd=ROOT)
    require(done.returncode == 0, f"{client} client: {done.stderr}")
    built = json.loads(done.stdout)
    require(built["errors"] == {"unauthorized": 16, "insufficient_funds": 17, "invalid_amount": 18},
            f"{client} client: error names")
    require(len(built["cases"]) == len(cases), f"{client} client: number of cases")
    return [(bytes.fromhex(c["wire"]), [(bytes.fromhex(key), signer, writable) for _, key, signer, writable in c["metas"]])
            for c in built["cases"]]


# --- cases ----------------------------------------------------------------------
def case(name, balance, amount, owner=HOLDER, bump=13):
    return {"name": name, "balance": balance, "amount": amount, "owner": owner, "bump": bump}


def rootbit_cases():
    """The eight cases of Rootbit's replay.py and execute.rs, in order."""
    other = b"\x08" * 32
    return [case(f"rootbit {i}", *row) for i, row in enumerate((
        (100, 25), (100, 100), (U64, 2**63), (100, 0), (100, 101), (100, 25, other), (100, 0, other), (0, 1, other)))]


def more_cases(n, seed):
    amounts = (0, 1, 255, 256, 2**32, 2**53 - 1, 2**53, 2**53 + 1, 2**63 - 1, 2**63, U64 - 1, U64)
    for amount in amounts:
        for balance in sorted({0, max(0, amount - 1), amount, min(U64, amount + 1), U64}):
            for bump in (0, 255):
                yield case(f"withdraw {amount} of {balance}, bump {bump}", balance, amount, bump=bump)
    for byte in range(32):
        owner = bytearray(HOLDER)
        owner[byte] ^= 1
        yield case(f"owner differs in byte {byte}", 100, 25, bytes(owner))
    rng = random.Random(seed)
    for i in range(n):
        balance = rng.getrandbits(rng.randrange(65))
        amount = rng.choice((0, balance, min(U64, balance + 1), rng.getrandbits(rng.randrange(65)), balance >> 1))
        yield case(f"random {i}", balance, amount, rng.choice((HOLDER, HOLDER, HOLDER, rng.randbytes(32))),
                   rng.randrange(256))


def outcome(c):
    """(status, balance) from the rules in vault.root, in their order."""
    if c["amount"] == 0:
        return INVALID_AMOUNT, c["balance"]
    if c["owner"] != HOLDER:
        return UNAUTHORIZED, c["balance"]
    if c["balance"] < c["amount"]:
        return INSUFFICIENT_FUNDS, c["balance"]
    return 0, c["balance"] - c["amount"]


# --- the runtime ----------------------------------------------------------------
def state(balance):
    return struct.pack("<QB", balance, STORED_BUMP) + HOLDER


class Runtime:
    def __init__(self, elf):
        from solders.litesvm import LiteSVM
        from solders.pubkey import Pubkey
        self.pk = Pubkey.from_bytes
        self.vm = LiteSVM().with_sigverify(False).with_transaction_history(0)
        self.vm.add_program(self.pk(PROGRAM), elf)

    def call(self, balance, data, metas, vault_owner=PROGRAM, vault_data=None):
        """(status, {address: (data, owner, lamports)}). The status is a custom code, or text for another error."""
        from solders.account import Account
        from solders.hash import Hash
        from solders.instruction import AccountMeta, Instruction
        from solders.message import Message
        from solders.transaction import Transaction
        planted = {key: (b"", SYSTEM, LAMPORTS) for key in (PAYER, AUTHORITY, DELEGATE, MINT)}
        planted[VAULT] = (state(balance) if vault_data is None else vault_data, vault_owner, LAMPORTS)
        for key, (contents, owner, lamports) in planted.items():
            self.vm.set_account(self.pk(key), Account(lamports, contents, self.pk(owner), False, 0))
        ix = Instruction(self.pk(PROGRAM), data, [AccountMeta(self.pk(k), s, w) for k, s, w in metas])
        blockhash = self.vm.latest_blockhash()
        assert isinstance(blockhash, Hash)
        result = self.vm.send_transaction(
            Transaction.new_unsigned(Message.new_with_blockhash([ix], self.pk(PAYER), blockhash)))
        status = 0
        if hasattr(result, "err"):
            inner = getattr(result.err(), "err", None)
            status = getattr(inner, "code", None) or str(inner or result.err()).rsplit(".", 1)[-1]
        after = {}
        for key in planted:
            a = self.vm.get_account(self.pk(key))
            after[key] = (bytes(a.data), bytes(a.owner), a.lamports) if a else None
        del after[PAYER]  # pays the transaction fee
        return status, after


def unchanged(balance):
    return {**{k: (b"", SYSTEM, LAMPORTS) for k in (AUTHORITY, DELEGATE, MINT)}, VAULT: (state(balance), PROGRAM, LAMPORTS)}


def compare(vm, cases, packed, expected=outcome):
    """[(case, expected, got)] for each case with another status or another account state."""
    out = []
    for c, (data, metas) in zip(cases, packed, strict=True):
        status, balance = expected(c)
        got = vm.call(c["balance"], data, metas)
        if got != (status, unchanged(balance)):
            out.append((c["name"], [status, balance], [got[0], got[1][VAULT][0].hex()]))
    return out


# --- controls ---------------------------------------------------------------------
def controls(vm, cases, packed):
    """Break the instruction or an expectation. {what: how many cases notice}. Zero is allowed only for the bump."""
    def wire(at):
        def change(data, metas):
            return data[:at] + bytes([data[at] ^ 1]) + data[at + 1:], metas
        return change

    def swap(i, j):
        def change(data, metas):
            metas = list(metas)
            metas[i], metas[j] = metas[j], metas[i]
            return data, metas
        return change

    def flag(i, signer, writable):
        return lambda data, metas: (data, [*metas[:i], (metas[i][0], signer, writable), *metas[i + 1:]])
    changes = {
        "flip a bit of the amount": wire(0),
        "flip a bit of the owner": wire(9),
        "swap the authority and the delegate": swap(0, 1),
        "swap the vault and the mint": swap(2, 3),
        "authority does not sign": flag(0, False, True),
        "delegate does not sign": flag(1, False, False),
        "vault is read-only": flag(2, False, False),
        "one byte short": lambda data, metas: (data[:-1], metas),
        "one byte more": lambda data, metas: (data + b"\0", metas),
        "without the mint": lambda data, metas: (data, metas[:-1]),
    }
    out = {}
    for name, change in changes.items():
        broken = [change(data, list(metas)) for data, metas in packed]
        found = compare(vm, cases, broken)
        require(found, f"nothing noticed this change: {name}")
        out[name] = {"noticed": len(found), "statuses": dict(sorted(Counter(str(got[0]) for _, _, got in found).items()))}
    renumbered = compare(vm, cases, packed, lambda c: (19 if outcome(c)[0] == 17 else outcome(c)[0], outcome(c)[1]))
    require(renumbered, "nothing noticed the renumbered error")
    out["expect 19 for insufficient_funds"] = {"noticed": len(renumbered), "statuses": {"17": len(renumbered)}}
    require(not compare(vm, cases, [wire(8)(*p) for p in packed]), "the program reads the bump")
    return out


def run(rootbit, random_cases=1000, seed=1, clients=tuple(CLIENTS)):
    import solders
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        elf, generated = compile_vault(rootbit, work)
        first = rootbit_cases()
        cases = first + list(more_cases(random_cases, seed))
        packed = {client: pack(client, cases, work) for client in clients}
    recorded = json.loads((rootbit / "reports/c03/execution.json").read_text(encoding="utf-8"))["clients"]
    vm = Runtime(elf)
    results = {}
    for client, instructions in packed.items():
        rows = [[i, *outcome(c)] for i, c in enumerate(first)]
        stream = sha(b"".join(data for data, _ in instructions[:len(first)]))
        for theirs in recorded.values():
            require(theirs == {"index_status_balance": rows, "wire_sha256": stream},
                    f"{client}: bytes or expected results differ from Rootbit's execution.json")
        differ = compare(vm, cases, instructions)
        require(not differ, f"{client}: {len(differ)} differences, first {differ[:1]}")
        results[client] = {"wire_sha256": sha(b"".join(data for data, _ in instructions)),
                           "rootbit_cases_wire_sha256": stream, "differences": 0}
    require(len({json.dumps(r) for r in results.values()}) == 1, "the clients differ")
    return {
        "rootbit": {"commit": ROOTBIT_COMMIT, "files": PINS, "vault.so": SO_SHA256, "manifest": MANIFEST_SHA256},
        "generated_clients": generated,
        "runtime": f"LiteSVM in solders {solders.__version__}",
        "cases": {"rootbit": len(first), "more": len(cases) - len(first), "random_of_these": random_cases, "seed": seed},
        "statuses": dict(sorted(Counter(str(outcome(c)[0]) for c in cases).items())),
        "clients": results,
        "controls": controls(vm, cases[:len(first)] + cases[-200:], packed[clients[0]][:len(first)] + packed[clients[0]][-200:]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rootbit", type=Path, default=os.environ.get("ROOTBIT"),
                        help="rootbit-tools checkout (default: $ROOTBIT)")
    parser.add_argument("--random", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--client", choices=CLIENTS, action="append", help="only this client")
    parser.add_argument("--out", type=Path, help="write the receipt here")
    parser.add_argument("--check", action="store_true", help=f"compare with {RECEIPT.relative_to(ROOT)}")
    args = parser.parse_args()
    if not args.rootbit:
        parser.error("set ROOTBIT or --rootbit to a rootbit-tools checkout")
    receipt = run(Path(args.rootbit).resolve(), args.random, args.seed, tuple(args.client or CLIENTS))
    text = json.dumps(receipt, indent=2) + "\n"
    print(text, end="")
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    if args.check:
        require(text == RECEIPT.read_text(encoding="utf-8"), "the receipt differs")
    print("PASS", file=sys.stderr)


if __name__ == "__main__":
    main()
