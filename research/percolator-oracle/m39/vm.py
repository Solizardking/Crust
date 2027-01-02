"""The same calls in a real Solana virtual machine and in the proved Lean function.

    python vm.py > NEW.json

The VM is LiteSVM from solders 0.29.0, in this process. It has no network, and its accounts are made up. Every call gives the same file the same input twice: once as a transaction, and
once as the memory that `execute elf` of Wide.lean reads. The result and the account have to be the same. Then `reference.py` says what should be there.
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

from reference import DIVISOR, as_signed, settle
from solders import __version__
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata

HERE = Path(__file__).resolve().parent
TOP = 2**64 - 1
SEED, RANDOM = 39, 1500


def numbers():
    """(size, from, to). First the edges, and then many others."""
    edge = (0, 1, 2**32 - 1, 2**32, 2**63 - 1, 2**63, TOP - 1, TOP)
    yield from ((size, x, y) for size in edge for x in edge for y in edge)
    rng = random.Random(SEED)
    for _ in range(RANDOM):
        size, x, y = (rng.getrandbits(rng.randint(1, 64)) for _ in range(3))
        if rng.random() < 0.4:                   # close to a whole number of atoms, where rounding shows
            size = max(size, 10**4)
            atoms = rng.randrange(1, max(2, min(2**59, size * TOP // DIVISOR + 1)))
            move = min(TOP, max(0, atoms * DIVISOR // size + rng.randint(-1, 1)))
            x = rng.randrange(TOP - move + 1)
            x, y = rng.choice(((x, x + move), (x + move, x)))
        yield size, x, y


SHAPES = ("no account", "two accounts", "the account twice", "not writable", "does not sign", "another owner", "no data", "7 bytes of data", "16 bytes of data", "no input", "16 bytes of input", "23 bytes of input", "32 bytes of input")


def main():
    if __version__ != "0.29.0":
        raise SystemExit(f"needs solders 0.29.0, and this is {__version__}")
    image, vm, payer = (HERE / "settle_wide.so").read_bytes(), LiteSVM(), Keypair.from_seed(bytes([1] * 32))
    program, leg, other = Pubkey(bytes([7] * 32)), Keypair.from_seed(bytes([2] * 32)), Keypair.from_seed(bytes([3] * 32))
    vm.airdrop(payer.pubkey(), 10**12)
    vm.add_program(program, image)
    calls = [(None, n) for n in numbers()] + [(s, (2**40, 3, 10**12)) for s in SHAPES]
    lines, seen, units = [], [], []
    for shape, n in calls:
        ix = struct.pack("<3Q", *n)
        ix = {"no input": b"", "16 bytes of input": ix[:16], "23 bytes of input": ix[:23], "32 bytes of input": ix + bytes(8)}.get(shape, ix)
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
        for name, where in (("Schedules", HERE.parent / "m35"), ("Widths", HERE.parent / "m36"), ("Wide", HERE)):
            subprocess.run(["lean", "-j", "1", "-M", "3000", "-o", f"{folder}/{name}.olean", f"{name}.lean"], cwd=where, env=env, check=True, capture_output=True)
        said = subprocess.run(["lean", "--run", "Replay.lean", f"{folder}/inputs"], cwd=HERE, env=env, check=True, capture_output=True, text=True).stdout.splitlines()
    wrong = [(c, a, b) for c, a, b in zip(calls, seen, said, strict=True) if a != b]
    if wrong:
        raise SystemExit(f"{len(wrong)} differ, first {wrong[0]}")
    gains, losses, whole = 0, 0, 0
    for (shape, n), row in zip(calls, seen):            # and a third way: exact fractions
        code, word = map(int, row.split())
        if shape is not None:
            if code != 1:
                raise SystemExit(f"a wrong shape was taken: {shape}")
            continue
        want = settle(*n)
        if (code, as_signed(word)) != (0, want):
            raise SystemExit(f"the reference says {want}: {n} {row}")
        gains, losses, whole = gains + (want > 0), losses + (want < 0), whole + (n[0] * (n[2] - n[1]) % DIVISOR == 0)
    units.sort()
    return {"schema": "crust/percolator-oracle-m39-vm/v1", "vm": "LiteSVM in solders 0.29.0, in this process", "network": "NOT RUN", "elf_sha256": hashlib.sha256(image).hexdigest(),
            "sha256": {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in ("Wide.lean", "Replay.lean", "reference.py", "vm.py")},
            "calls": len(calls), "different": 0, "results": dict(sorted(Counter(int(s.split()[0]) for s in seen).items())), "calls with a wrong shape": list(SHAPES),
            "gains": gains, "losses": losses, "nothing was rounded away": whole,
            "compute units": {"lowest": units[0], "a quarter below": units[len(units) // 4], "half below": units[len(units) // 2], "highest": units[-1], "how often": dict(sorted(Counter(units).items()))},
            "independent": "no. The program, the reference and the input layout are by one author"}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
