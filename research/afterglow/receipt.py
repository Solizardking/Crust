#!/usr/bin/env python3
"""A finality receipt that anyone can check again from the original bytes.

    python3 receipt.py verify receipt.json --evidence DIR --genesis-hash HASH --agave BIN --lean BIN
    python3 receipt.py make SLOT           --evidence DIR --genesis-hash HASH --agave BIN --lean BIN

The genesis hash is the one thing that you have to trust, and it never comes from the receipt. Network
id, keys, stake and ranks are worked out here from the genesis file with that hash, and once more by Agave's crates.
Agave's crates check the BLS signature. The program that was proved in Lean decides on codec, ranks and threshold.
All of them have to agree. Then the whole receipt is made again and has to be the same: nothing in it is believed.

It reads files. No network, no key, no signature is made, nothing is sent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from typing import Any

SCHEMA = "crust/afterglow/finality/v1"
AGAVE = "cc3309b573fc46ea7e5beece3bcfb2b455cf3599"
MAX_GENESIS, MAX_RECEIPT = 16 << 20, 1 << 20
VOTE, STAKE = "Vote111111111111111111111111111111111111111", "Stake11111111111111111111111111111111111111"
KINDS = {"FinalizeFast": 80, "Notarize": 60, "Finalize": 60}
NOT_SHOWN = [
    "that the block is one that a public network finalized: the evidence is from a local node with one validator",
    "the ancestors of the block, and that later blocks descend from it",
    "any account, transaction or price in the block",
    "that the validators' BLS keys were registered with a proof of possession: genesis is trusted for that",
    "epochs whose stake genesis does not fix",
    "a guarantee against 20% or more faulty stake",
]
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class Refusal(ValueError):
    """The evidence was not accepted. The text says why."""


def need(what: str, ok: Any) -> None:
    if not ok:
        raise Refusal(what)


def b58(raw: bytes) -> str:
    n, out = int.from_bytes(raw, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw: bytes) -> Any:
    """JSON without duplicate keys, floats or NaN."""
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        need("a key occurs twice", len({k for k, _ in items}) == len(items))
        return dict(items)

    def no(_: str) -> Any:
        raise Refusal("only whole numbers are allowed")
    try:
        return json.loads(raw.decode("ascii"), object_pairs_hook=pairs, parse_float=no, parse_constant=no)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as why:
        raise Refusal("not JSON") from why


class Reader:
    def __init__(self, raw: bytes) -> None:
        self.raw, self.at = raw, 0

    def take(self, n: int) -> bytes:
        need("the genesis file is cut short", 0 <= n <= len(self.raw) - self.at)
        self.at += n
        return self.raw[self.at - n:self.at]

    def num(self, n: int = 8) -> int:
        return int.from_bytes(self.take(n), "little")

    def flag(self) -> bool:
        value = self.num(1)
        need("a flag that is not 0 or 1", value < 2)
        return bool(value)

    def accounts(self) -> dict[bytes, tuple[bytes, bytes]]:
        found, before = {}, b""
        for _ in range(self.num()):
            key, _lamports = self.take(32), self.num()
            need("accounts are not in order", key > before)
            before = key
            data = self.take(self.num())
            owner = self.take(32)
            self.flag()
            self.num()
            found[key] = b58(owner), data
        return found


def read_genesis(raw: bytes) -> dict[str, Any]:
    """`GenesisConfig` in bincode, read to the last byte."""
    r = Reader(raw)
    r.num()
    accounts = r.accounts()
    for _ in range(r.num()):
        r.take(r.num())
        r.take(32)
    r.accounts()
    r.take(16)
    r.take(12)                      # PoH: target tick duration, then two optional numbers
    for _ in range(2):
        if r.flag():
            r.num()
    r.take(8)
    r.take(33)                      # fee rate governor
    r.take(17)                      # rent
    r.take(48)                      # inflation
    per, offset, warmup, first_epoch, first_slot = r.num(), r.num(), r.flag(), r.num(), r.num()
    r.take(4)
    need("bytes after the end of genesis", r.at == len(raw))
    need("an epoch schedule with warmup is not supported", not warmup and first_epoch == 0 and first_slot == 0 and per > 0)
    return {"accounts": accounts, "slots_per_epoch": per, "last_epoch": offset // per}


def vote_account(data: bytes) -> tuple[bytes, bytes] | None:
    """Node and compressed BLS key of a V4 vote account that has one."""
    if len(data) < 193 or struct.unpack_from("<I", data)[0] != 3 or data[144] != 1:
        return None
    return data[4:36], data[145:193]


def stake_table(accounts: dict[bytes, tuple[str, bytes]]) -> list[dict[str, Any]]:
    """Agave's rank order: stake down, then key bytes up. A key or a node that occurs twice drops out."""
    stake: dict[bytes, int] = {}
    for owner, data in accounts.values():
        if owner == STAKE and len(data) >= 164 and struct.unpack_from("<I", data)[0] == 2:
            voter, amount, activation = data[124:156], *struct.unpack_from("<QQ", data, 156)
            need("stake that is not bootstrap stake is not supported", activation == 2**64 - 1)
            stake[voter] = stake.get(voter, 0) + amount
    rows = []
    for key, (owner, data) in accounts.items():
        if owner == VOTE and stake.get(key) and (found := vote_account(data)):
            rows.append((stake[key], found[1], found[0], key))
    rows = [a for a in rows if sum(a[1] == b[1] for b in rows) == 1 and sum(a[2] == b[2] for b in rows) == 1]
    rows.sort(key=lambda a: (-a[0], a[1]))
    need("no voter with stake and a key", 0 < len(rows) <= 2000 and sum(a[0] for a in rows) < 2**64)
    return [{"vote": b58(v), "node": b58(n), "stake": s, "bls": k.hex()} for s, k, n, v in rows]


def shred_version(genesis_hash: bytes) -> int:
    a = b = 0
    for i in range(0, 32, 2):
        a, b = a ^ genesis_hash[i], b ^ genesis_hash[i + 1]
    return min((a << 8 | b) + 1, 65535)


def message(kind: str, slot: int, block: str, shred: int) -> str:
    middle = b"" if kind == "Finalize" else bytes.fromhex(block)
    return (bytes([2 if kind == "Finalize" else 1]) + struct.pack("<Q", slot) + middle + struct.pack("<H", shred)).hex()


def signers(bitmap: str, ranks: int) -> list[int]:
    """Base 2 only: a finalization certificate has no other."""
    raw = bytes.fromhex(bitmap)
    need("bitmap", len(raw) >= 3 and raw[0] == 0)
    size = raw[1] | raw[2] << 8
    need("bitmap length", size <= ranks and len(raw) == 3 + (size + 7) // 8)
    return [r for r in range(size) if raw[3 + r // 8] >> r % 8 & 1]


def run(program: Path, args: list[str], text: str) -> list[str]:
    done = subprocess.run([str(program), *args], input=text, capture_output=True, text=True, timeout=60, env={}, check=False)
    need(f"{program.name}: {done.stderr.strip()[:200] or done.returncode}", done.returncode == 0)
    return done.stdout.splitlines()


def hexed(value: Any, size: int | None = None) -> bool:
    return (type(value) is str and re.fullmatch(r"(?:[0-9a-f]{2})+", value) is not None
            and len(value) <= 2 * 600 and (size is None or len(value) == 2 * size))


def certificate(line: bytes) -> dict[str, Any]:
    c = strict_json(line)
    part = lambda p: type(p) is dict and set(p) == {"signature", "bitmap"} and hexed(p["signature"], 96) and hexed(p["bitmap"])  # noqa: E731
    need("a certificate of another form", type(c) is dict and set(c) == {"slot", "block_id", "final", "notar"} and type(c["slot"]) is int
         and 0 <= c["slot"] < 2**64 and hexed(c["block_id"], 32) and part(c["final"]) and (c["notar"] is None or part(c["notar"])))
    return c


def make(cert_line: bytes, genesis: bytes, genesis_path: Path, genesis_hash: str, agave: Path, lean: Path) -> dict[str, Any]:
    """The receipt for one certificate, or a refusal."""
    digest = hashlib.sha256(genesis).digest()
    need("the genesis file is not the one you trust", b58(digest) == genesis_hash)
    g, cert = read_genesis(genesis), certificate(cert_line)
    table, shred, slot = stake_table(g["accounts"]), shred_version(digest), cert["slot"]
    epoch = slot // g["slots_per_epoch"]
    need("genesis does not fix the stake of this epoch", epoch <= g["last_epoch"])
    total = sum(row["stake"] for row in table)
    parts = [("FinalizeFast", cert["final"])] if cert["notar"] is None else [("Notarize", cert["notar"]), ("Finalize", cert["final"])]

    # Agave: its own table and network id from the same file, and the signature
    head, answer = (strict_json(x.encode()) for x in run(agave, ["verify", str(genesis_path), genesis_hash], canonical(cert).decode() + "\n"))
    need("Agave's crates read another genesis", head == {"genesis": genesis_hash, "shred_version": shred, "slots_per_epoch": g["slots_per_epoch"],
                                                        "last_epoch_fixed_by_genesis": g["last_epoch"], "table": table})
    need("Agave's crates see another block", (answer["slot"], answer["epoch"], len(answer["verdicts"])) == (slot, epoch, len(parts)))
    out, lines = [], []
    for (kind, part), said in zip(parts, answer["verdicts"]):
        need(f"Agave refuses the {kind} certificate: {said}", said.startswith("ok "))
        who = signers(part["bitmap"], len(table))
        weight = sum(table[r]["stake"] for r in who)
        need("the weight is not Agave's", said == f"ok {weight}")
        need("below the threshold", 100 * weight >= KINDS[kind] * total)
        out.append({"kind": kind, "threshold_percent": KINDS[kind], "signature": part["signature"], "bitmap": part["bitmap"],
                    "message": message(kind, slot, cert["block_id"], shred), "signers": who, "weight": weight})
        lines.append("|".join([",".join(str(r["stake"]) for r in table), str(len(table)), kind, str(slot), cert["block_id"], str(shred), part["bitmap"], "1"]))
    need("the proved Lean program disagrees", run(lean, ["certificates"], "\n".join(lines) + "\n") == [f"ok {c['weight']}|{c['message']}" for c in out])
    return {
        "schema": SCHEMA,
        "protocol": "alpenglow-votor",
        "path": "fast" if cert["notar"] is None else "slow",
        "anchor": {"kind": "genesis-hash", "genesis_hash": genesis_hash, "genesis_sha256": digest.hex(), "genesis_bytes": len(genesis)},
        "cluster": {"shred_version": shred, "slots_per_epoch": g["slots_per_epoch"]},
        "epoch": {"epoch": epoch, "total_stake": total, "validators": len(table), "table_sha256": sha(canonical(table))},
        "block": {"slot": slot, "block_id": cert["block_id"]},
        "certificates": out,
        "certificate_sha256": sha(canonical(cert)),
        "source": {"agave_commit": AGAVE, "agave_version": "4.5.2", "lean_toolchain": "leanprover/lean4:v4.36.0", "lean_function": "CrustAfterglow.admit"},
        "not_shown": NOT_SHOWN,
    }


def first_difference(a: Any, b: Any, at: str = "receipt") -> str | None:
    if type(a) is not type(b):
        return at
    if type(a) is dict:
        if set(a) != set(b):
            return f"{at}: fields {sorted(set(a) ^ set(b))}"
        return next((d for k in a if (d := first_difference(a[k], b[k], f"{at}.{k}"))), None)
    if type(a) is list:
        if len(a) != len(b):
            return at
        return next((d for i, (x, y) in enumerate(zip(a, b)) if (d := first_difference(x, y, f"{at}[{i}]"))), None)
    return None if a == b else at


class Evidence:
    def __init__(self, folder: Path, genesis_hash: str, agave: Path, lean: Path) -> None:
        raw = lzma.LZMADecompressor(memlimit=256 << 20).decompress((folder / "genesis.bin.xz").read_bytes(), MAX_GENESIS + 1)
        need("the genesis file is too large", len(raw) <= MAX_GENESIS)
        self.genesis, self.hash, self.tools = raw, genesis_hash, (agave, lean)
        self.lines: dict[int, bytes] = {}
        for line in (folder / "certificates.jsonl").read_bytes().splitlines():
            slot = certificate(line)["slot"]
            need("two certificates for a slot", slot not in self.lines)
            self.lines[slot] = line

    def receipt(self, slot: int, line: bytes | None = None) -> dict[str, Any]:
        need("no certificate for this slot", line or slot in self.lines)
        with tempfile.NamedTemporaryFile() as file:
            file.write(self.genesis)
            file.flush()
            return make(line or self.lines[slot], self.genesis, Path(file.name), self.hash, *self.tools)

    def verify(self, raw: bytes) -> dict[str, Any]:
        need("the receipt is too large", len(raw) <= MAX_RECEIPT)
        said = strict_json(raw)
        need("unknown schema", type(said) is dict and said.get("schema") == SCHEMA)
        block = said.get("block")
        need("no slot", type(block) is dict and type(block.get("slot")) is int)
        own = self.receipt(block["slot"])
        if where := first_difference(own, said):
            raise Refusal(f"not what the evidence says: {where}")
        return {
            "receipt_sha256": sha(canonical(said)), "slot": block["slot"], "block_id": block["block_id"], "path": said["path"],
            # Each from its own check above. The false ones are not checked by anything here.
            "schema_valid": True, "hash_match": True, "stake_from_genesis": True, "certificate_checked_by_agave": True,
            "admission_checked_by_proved_program": True, "checkpoint_advanced": False, "account_state_verified": False,
            "public_network": False, "voting_authorized": False,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("verb", choices=("verify", "make"))
    parser.add_argument("what", help="the receipt, or a slot")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--genesis-hash", required=True)
    parser.add_argument("--agave", type=Path, required=True)
    parser.add_argument("--lean", type=Path, required=True)
    args = parser.parse_args()
    try:
        evidence = Evidence(args.evidence, args.genesis_hash, args.agave.resolve(), args.lean.resolve())
        found = evidence.verify(Path(args.what).read_bytes()) if args.verb == "verify" else evidence.receipt(int(args.what))
    except Refusal as why:
        print(f"REFUSED: {why}")
        return 1
    print(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
