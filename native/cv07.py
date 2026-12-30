"""One ordered AMM corpus for pinned Lean, unsigned LiteSVM and loopback Agave."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from solders.account import Account
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_status import TransactionErrorInstructionError, InstructionErrorCustom
from solders.transaction_metadata import FailedTransactionMetadata

from native import draft_amm_reference as ref
from native.agave_suite import ROOT, build, pack
from native.cv06 import PAYER, digest, machine, require

DIR = ROOT / "research/cv07"
PIN = "f8f5536eefaa9049270470d62343a93093b1fd6f31eeb3740bd4e97accbf831a"
STATE = (ref.POOL_HEADER, 500000, 750000)
POOL = Pubkey.from_bytes(hashlib.sha256(b"cv07-pool").digest())
COMMON = 10000
TOTAL = COMMON + 1000


def corpus():
    for i in range(TOTAL):
        side = (i // 2) % 2
        qty = (1 + i // 4)*1000 if i < COMMON else 1001 + i - COMMON + (i - COMMON)//999
        tag = ref.SWAP_X_FOR_Y if side == 0 else ref.SWAP_Y_FOR_X
        minimum = ref.quote_only(STATE, tag, qty) + i % 2 if i < COMMON else 0
        yield (i, *STATE[1:], side, qty, minimum)


def encode(row):
    return (" ".join(map(str, row)) + "\n").encode()


def lean(rows):
    require(digest((DIR/"Poc/Amm.lean").read_bytes()) == PIN, "Lean source drift")
    exe = os.environ.get("LEAN_BIN", "lean")
    version = subprocess.check_output([exe, "--version"], text=True, cwd=ROOT)
    require("version 4.36.0," in version, version)
    flags = [exe, "-DwarningAsError=true"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"Poc/Amm.olean"
        out.parent.mkdir()
        subprocess.run([*flags, "-o", out, "Poc/Amm.lean"], cwd=DIR, check=True)
        data = subprocess.check_output([*flags, "--run", "Replay.lean"], cwd=DIR,
            env=dict(os.environ, LEAN_PATH=tmp), input=b"".join(map(encode, rows)))
    return [tuple(map(int, line.split())) for line in data.splitlines()]


def instruction(pid, row):
    _, _, _, side, qty, minimum = row
    tag = ref.SWAP_X_FOR_Y if side == 0 else ref.SWAP_Y_FOR_X
    args = tag, qty, minimum
    ix = Instruction(pid, pack(*args), [AccountMeta(POOL, False, True)])
    try:
        return ix, 0, pack(*ref.process(STATE, args))
    except ref.Reject as err:
        require(err.code == 6000, err.code)
        return ix, err.code, pack(*STATE)


def lite(pid, image, rows):
    vm = machine()
    vm.add_program(pid, image)
    initial = Account(10000000, pack(*STATE), pid)
    for row in rows:
        vm.set_account(POOL, initial)
        ix, code, want = instruction(pid, row)
        msg = Message.new_with_blockhash([ix], PAYER, vm.latest_blockhash())
        result = vm.send_transaction(Transaction.new_unsigned(msg))
        failed = isinstance(result, FailedTransactionMetadata)
        require(failed == bool(code), row)
        if failed:
            require(result.err() == TransactionErrorInstructionError(0, InstructionErrorCustom(code)), row)
        after = vm.get_account(POOL)
        require(after == Account(10000000, want, pid), row)
        yield code, after.data


def commitment(rows, outcomes):
    h = hashlib.sha256()
    for row, (code, state) in zip(rows, outcomes, strict=True):
        # Failed Agave simulations do not provide post-state. Commit only the error.
        h.update(encode(row) + pack(code) + (b"" if code else state))
    return h.hexdigest()


def compare(rows, results, observed):
    inputs = b"".join(map(encode, rows))
    require(len(rows) == TOTAL and len(set(r[1:] for r in rows)) == TOTAL, "corpus")
    differences = []
    modeled = []
    for row, output, actual in zip(rows, results, observed, strict=True):
        i, x, y, side, qty, minimum = row
        idx, quote, code, a, b = output
        require(i == idx and code == (6000 if quote < minimum else 0), row)
        net = qty * 997 // 1000
        expected = (y if not side else x)*net//((x if not side else y)+net)
        want = (x+qty, y-expected) if not side else (x-expected, y+qty)
        require(quote == expected and (a, b) == ((x, y) if code else want), row)
        state = pack(STATE[0], a, b)
        modeled.append((code, state))
        if (code, state) != actual:
            require(i >= COMMON, f"unexpected shared-domain divergence {row}")
            require(code == 0 and actual[0] == 0, row)
            differences.append(i)
    require(differences, "rounding controls lost sensitivity")
    return dict(schema="crust/cv07-amm/v1", corpus_sha256=digest(inputs),
                lean_source_sha256=PIN, adapter_sha256=digest((DIR/"Replay.lean").read_bytes()),
                shared_cases=COMMON, shared_rejections=sum(bool(c) for c,_ in observed[:COMMON]),
                shared_commitment=commitment(rows[:COMMON], observed[:COMMON]),
                rounding_probes=TOTAL-COMMON, rounding_differences=len(differences),
                first_difference=rows[differences[0]], lean_commitment=commitment(rows, modeled),
                crust_commitment=commitment(rows, observed))


def agave(port, payer, suite, slot, output):
    from native.agave_replay import ready_blockhash, simulate
    pid, image = suite[0]["amm"]
    pin = json.loads((DIR/"reference.json").read_text())
    rows = list(corpus())
    require(digest(image) == pin["elf_sha256"] and
            digest(b"".join(map(encode, rows))) == pin["corpus_sha256"], "input drift")
    outcomes = []
    peak = 0
    for row in rows:
        i = row[0]
        if i % 1000 == 0:
            print(f"Agave AMM {i}/{TOTAL}", file=sys.stderr, flush=True)
        if i % 50 == 0:
            bank, bh = ready_blockhash(port, slot)
        ix, code, want = instruction(pid, row)
        msg = Message.new_with_blockhash([ix], payer, Hash.from_string(bh))
        tx = base64.b64encode(bytes(Transaction.new_unsigned(msg))).decode()
        err = {"InstructionError": [0, {"Custom": code}]} if code else None
        result = simulate(port, tx, bank, i, err, output, None if code else [str(POOL)])
        data = None
        if not code:
            acc, = result["accounts"]
            data = base64.b64decode(acc["data"][0], validate=True)
            require(acc["owner"] == str(pid) and data == want and acc["lamports"] == 10000000, row)
        outcomes.append((code, data))
        peak = max(peak, result["unitsConsumed"])
    full = commitment(rows, outcomes)
    shared = commitment(rows[:COMMON], outcomes[:COMMON])
    require(full == pin["crust_commitment"] and shared == pin["shared_commitment"], "receipt mismatch")
    return dict(shared_cases=COMMON, probes=TOTAL-COMMON, shared_commitment=shared,
                crust_commitment=full, peak_cu=peak, rejection_state_checked=False)


if __name__ == "__main__":
    pid, image = build()[0]["amm"]
    rows = list(corpus())
    report = compare(rows, lean(rows), list(lite(pid, image, rows)))
    report["elf_sha256"] = digest(image)
    print(json.dumps(report, indent=2, sort_keys=True))
