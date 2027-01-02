"""The same calls in a real Solana virtual machine and in the proved Lean function.

    python vm.py > NEW.json

The VM is LiteSVM from solders 0.29.0, in this process. It has no network, and its accounts are made up. Every call gives the same file the same input twice: once as a transaction, and
once as the memory that `execute elf` of Bytes.lean reads. The result and the account have to be the same.
"""
import hashlib
import json
import os
import random
import re
import struct
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from solders import __version__
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata

HERE = Path(__file__).resolve().parent
TOP, MOST, PARTS = 2**64 - 1, 10**9, 10**6
SEED, RANDOM = 38, 1500


def numbers():
    """(had, size, from, to). First the edges, and then many others."""
    edge = (0, 1, 2, PARTS - 1, PARTS, PARTS + 1, MOST - 1, MOST, MOST + 1, TOP)
    for size in edge:
        for x, y in ((0, 1), (1, 0), (0, MOST), (MOST, 0), (5, 5), (MOST + 1, 0), (0, MOST + 1), (TOP, TOP)):
            yield 10**12, size, x, y
    rng = random.Random(SEED)
    for _ in range(RANDOM):
        size, x, y = (rng.randrange(10 ** rng.randint(1, 9)) + 1 for _ in range(3))
        move = size * abs(y - x)
        need = move // PARTS if y >= x else (move + PARTS - 1) // PARTS
        had = rng.choice((rng.randrange(10**12), rng.getrandbits(64), need, max(0, need - 1), TOP - need, min(TOP, TOP - need + 1)))
        yield had, size, x, y


SHAPES = ("no account", "two accounts", "the account twice", "not writable", "does not sign", "another owner", "no data", "7 bytes of data", "16 bytes of data", "no input", "24 bytes of input", "31 bytes of input", "40 bytes of input")


def main():
    if __version__ != "0.29.0":
        raise SystemExit(f"needs solders 0.29.0, and this is {__version__}")
    image, vm, payer = (HERE / "settle_price.so").read_bytes(), LiteSVM(), Keypair.from_seed(bytes([1] * 32))
    program, leg, other = Pubkey(bytes([7] * 32)), Keypair.from_seed(bytes([2] * 32)), Keypair.from_seed(bytes([3] * 32))
    vm.airdrop(payer.pubkey(), 10**12)
    vm.add_program(program, image)
    calls = [(None, n) for n in numbers()] + [(s, (100, 2 * PARTS, 3, 8)) for s in SHAPES]
    lines, seen, units = [], [], []
    for shape, n in calls:
        ix = struct.pack("<4Q", *n)
        ix = {"no input": b"", "24 bytes of input": ix[:24], "31 bytes of input": ix[:31], "40 bytes of input": ix + bytes(8)}.get(shape, ix)
        size = {"no data": 0, "7 bytes of data": 7, "16 bytes of data": 16}.get(shape, 8)
        owner = Pubkey(bytes([9] * 32)) if shape == "another owner" else program
        signs, writes = shape != "does not sign", shape != "not writable"
        before = bytes([5]) * size
        for who in (leg, other):
            vm.set_account(who.pubkey(), Account(10**9, before, owner))
        metas = {"no account": [], "two accounts": [leg, other], "the account twice": [leg, leg]}.get(shape, [leg])
        vm.expire_blockhash()
        done = vm.send_transaction(Transaction.new_signed_with_payer([Instruction(program, ix, [AccountMeta(w.pubkey(), signs, writes) for w in metas])],
                                                                     payer.pubkey(), [payer, *(dict.fromkeys(metas) if signs else [])], vm.latest_blockhash()))
        good = isinstance(done, TransactionMetadata)
        code = 0 if good else int(re.search(r"Custom\((\d+)\)", str(done.err()))[1])
        meta = done if good else done.meta()
        after = bytes(vm.get_account(leg.pubkey()).data)
        if not good and after != before:
            raise SystemExit(f"refused and changed: {shape} {n}")
        seen.append(f"{code} {int.from_bytes(after[:8], 'little') if metas else 0}")      # without an account there is no word to compare
        if shape is None:
            units.append(meta.compute_units_consumed())
        words = {0: len(metas)}
        if metas:
            words |= {8: 0xff | signs << 8 | writes << 16, 88: size, 96: int.from_bytes(before[:8], "little"), 10352: len(ix)} if size == 8 else {8: 0x101ff, 88: size, 96: int.from_bytes(before[:8], "little")}
            words |= {48 + 8 * i: w for i, w in enumerate(struct.unpack("<4Q", bytes(owner)))}
        if metas and size == 8:
            tail = ix + bytes(program)
            words |= {10360 + i: int.from_bytes(tail[i:i + 8], "little") for i in range(0, len(tail), 8)}
        lines.append(" ".join(f"{a} {b}" for a, b in words.items()))
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "inputs").write_text("\n".join(lines))
        env = {**os.environ, "LEAN_PATH": folder}
        for name, where in (("Schedules", HERE.parent / "m35"), ("Bytes", HERE)):
            subprocess.run(["lean", "-j", "1", "-M", "3000", "-o", f"{folder}/{name}.olean", f"{name}.lean"], cwd=where, env=env, check=True, capture_output=True)
        said = subprocess.run(["lean", "--run", "Replay.lean", f"{folder}/inputs"], cwd=HERE, env=env, check=True, capture_output=True, text=True).stdout.splitlines()
    wrong = [(c, a, b) for c, a, b in zip(calls, seen, said, strict=True) if a != b]
    if wrong:
        raise SystemExit(f"{len(wrong)} differ, first {wrong[0]}")
    for (shape, n), row in zip(calls, seen):            # and a third way, in Python's whole numbers
        had, size, x, y = n
        v = had + size * (y - x) // PARTS
        good = shape is None and 0 < size <= MOST and x <= MOST and y <= MOST and 0 <= v <= TOP
        if good != row.startswith("0 ") or (good and row != f"0 {v}"):
            raise SystemExit(f"Python says something else: {shape} {n} {row}")
    return {"schema": "crust/percolator-oracle-m38-vm/v1", "vm": "LiteSVM in solders 0.29.0, in this process", "network": "NOT RUN", "elf_sha256": hashlib.sha256(image).hexdigest(),
            "sha256": {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in ("Bytes.lean", "Replay.lean", "vm.py")},
            "calls": len(calls), "different": 0, "results": dict(sorted(Counter(int(s.split()[0]) for s in seen).items())), "calls with a wrong shape": list(SHAPES),
            "compute units": {"lowest": min(units), "highest": max(units)}, "independent": "no. By the author, and the input layout is written down twice by the same hand"}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
