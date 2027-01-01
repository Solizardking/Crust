"""Run the three frozen ELF images against identical application accounts and inputs."""
import argparse
import csv
import hashlib
import itertools
import json
import math
import struct
from collections import Counter
from pathlib import Path

from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata
from solders.transaction_status import InstructionErrorCustom, TransactionErrorInstructionError

from prepare import CRUST, NAMES, SEEDS, digest, reference

INPUT = struct.Struct("<10Q")
OUTPUT = struct.Struct("<6Q")
SENTINEL = bytes([255]) * OUTPUT.size
LANES = ("reviewed", "baseline", "rootbit")
PAIRS = list(itertools.combinations(range(len(LANES)), 2))
PROGRAM = Pubkey.from_bytes(bytes([42]) * 32)
STATE = Pubkey.from_bytes(bytes([43]) * 32)


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Lane:
    def __init__(self, image, payer):
        self.vm = LiteSVM()
        self.payer = payer
        self.vm.airdrop(payer.pubkey(), 10**12)
        self.vm.add_program(PROGRAM, image)
        self.origin = Account(10_000_000, SENTINEL, PROGRAM)

    def run(self, payload, expected):
        vm = self.vm
        vm.expire_blockhash()
        vm.set_account(STATE, self.origin)
        previous = vm.get_account(self.payer.pubkey())
        ix = Instruction(PROGRAM, payload, [AccountMeta(STATE, False, True)])
        tx = Transaction.new_signed_with_payer([ix], self.payer.pubkey(), [self.payer], vm.latest_blockhash())
        result = vm.send_transaction(tx)
        failed = isinstance(result, FailedTransactionMetadata)
        meta = result.meta() if failed else result
        error = None
        if failed:
            detail = result.err()
            require(isinstance(detail, TransactionErrorInstructionError) and detail.index == 0
                    and isinstance(detail.err, InstructionErrorCustom) and detail.err.code == 1,
                    "unexpected rejection code")
            error = [detail.index, {"Custom": detail.err.code}]
        require(failed == (expected is None), "unexpected accept/refuse")
        want = self.origin if failed else Account(self.origin.lamports, expected, PROGRAM)
        require(vm.get_account(STATE) == want, "application account differs")
        require(meta.fee() == 5000, "unexpected synthetic fee")
        after_fee = Account(previous.lamports - meta.fee(), previous.data, previous.owner,
                            previous.executable, previous.rent_epoch)
        require(vm.get_account(self.payer.pubkey()) == after_fee, "fee payer differs")
        require(not meta.return_data().data and not any(meta.inner_instructions()), "unexpected return data or CPI")
        return meta.compute_units_consumed(), error


def workload(kind, data, label):
    if kind == "accepted":
        with (data / (label + ".csv")).open() as stream:
            for row in csv.reader(stream):
                ix, *fields = map(int, row)
                require(len(fields) == 16, "invalid accepted row")
                words = fields[:10]
                want = OUTPUT.pack(*fields[10:])
                require(tuple(reference(words) or ()) == tuple(fields[10:]), "accepted oracle mismatch")
                yield ix, words, want
    else:
        raw = (data / (label + ".bin")).read_bytes()
        for ix, words in enumerate(INPUT.iter_unpack(raw)):
            require(reference(words) is None, "rejection oracle mismatch")
            yield ix % 2000, words, None


def stats(values):
    s = sorted(values)
    return dict(mean=round(sum(s) / len(s), 4), p50=s[math.ceil(.5 * len(s)) - 1],
                p95=s[math.ceil(.95 * len(s)) - 1], max=s[-1])


def paired(rows):
    result = {}
    for a, b in PAIRS:
        wins = sum(r[a] < r[b] for r in rows)
        ties = sum(r[a] == r[b] for r in rows)
        result[f"{LANES[a]}_vs_{LANES[b]}"] = [wins, ties, len(rows) - wins - ties]
    return result


def summarize(rows):
    return dict(count=len(rows), cu={label: stats(col) for label, col in zip(LANES, zip(*rows))},
                lower_equal_higher=paired(rows))


def equal_work(payloads):
    require(len(payloads) == len(LANES) and len(set(payloads)) == 1, "unequal workload")


def controls(lane, data):
    _, words, expected = next(workload("accepted", data, "published"))
    payload = INPUT.pack(*words)
    for check, message in [
        (lambda: lane.run(payload, bytes([expected[0] ^ 1]) + expected[1:]), "application account differs"),
        (lambda: equal_work([payload, payload, INPUT.pack(words[0], *([0] * 9))]), "unequal workload"),
    ]:
        try:
            check()
        except ValueError as exc:
            require(str(exc) == message, "wrong control failure")
        else:
            raise ValueError("negative control passed unexpectedly")
    return ["altered expected state detected after execution", "changed input rejected before scoring"]


def measure(lanes, kind, data, label):
    rows = {op: [] for op in NAMES}
    errors = {op: Counter() for op in NAMES}
    trace = hashlib.sha256()
    quota = 10000 if kind == "accepted" else 2000
    for index, words, expected in workload(kind, data, label):
        op = words[0]
        require(index == len(rows[op]) < quota, "unexpected index or quota")
        payloads = [INPUT.pack(*words) for lane in lanes]
        equal_work(payloads)
        measured = [lane.run(payload, expected) for lane, payload in zip(lanes, payloads)]
        codes = [code for _, code in measured]
        require(codes[0] == codes[1], "candidate changed Crust error code")
        if expected is None:
            # Solders serializes the instruction index and the complete typed error.
            key = json.dumps(codes, separators=(",", ":"))
            errors[op][key] += 1
        values = tuple(cu for cu, _ in measured)
        rows[op].append(values)
        trace.update(payloads[0] + (expected or SENTINEL) + struct.pack("<3Q", *values))
        trace.update(json.dumps(codes, separators=(",", ":")).encode() + b"\n")
    require(all(len(group) == quota for group in rows.values()), "incomplete lane")
    per_op = {NAMES[op]: summarize(group) for op, group in rows.items()}
    groups = [r for group in rows.values() for r in group]
    return dict(overall=summarize(groups), per_operation=per_op, trace_sha256=trace.hexdigest(),
                refusal_codes_by_op={NAMES[op]: dict(v) for op, v in errors.items() if v})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("label", choices=SEEDS)
    args = parser.parse_args()
    data = args.data
    manifest = json.loads((data / "freeze.json").read_text())
    for name, expected in manifest["sha256"].items():
        require(digest(data / name) == expected, f"frozen file differs: {name}")
    payer = Keypair()
    lanes = [Lane((data / (name + ".so")).read_bytes(), payer) for name in LANES]
    control_lane = Lane((data / "reviewed.so").read_bytes(), payer)
    report = dict(seed=SEEDS[args.label], controls=controls(control_lane, data))
    for kind in ("accepted", "rejected"):
        report[kind] = measure(lanes, kind, data, args.label)
    if args.label == "published":
        prior = json.loads((CRUST / "native/receipts/finance-full-14-op-rematch.json").read_text())
        for kind in ("accepted", "rejected"):
            for name, ref in prior[kind]["per_operation"].items():
                actual = report[kind]["per_operation"][name]
                for lane, old in [("baseline", "crust"), ("rootbit", "rootbit")]:
                    for field in ("mean", "p95", "max"):
                        require(actual["cu"][lane][field] == ref[old][field], "historical CU mismatch")
                require(actual["lower_equal_higher"]["baseline_vs_rootbit"] ==
                        [ref["lower"], ref["tied"], ref["higher"]], "historical pairing mismatch")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
