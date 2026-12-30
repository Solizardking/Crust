"""Ordinary scalar instruction comparisons in an isolated local bank fixture.

The candidate executes fixed benign arithmetic programs on fictional account
data. Agave's pinned in-memory diagnostic runs the matching programs. No
network, signature enforcement, live assets, general loader, or voting claim.
"""
import argparse
import json
import struct

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m3.cases import assemble, DATA_AT
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import sbpf
from research.cv16.bank import Bank
from research.cv14.m1.bank import describe


FORMS = (("left", 0x67, 0x6F), ("right", 0x77, 0x7F), ("signed_right", 0xC7, 0xCF))
VALUES = (0, 7, 255, 65535, 1 << 63, (1 << 64)-1)


def oracle(operation, left, right):
    width = 1 << 64
    divisor = 2 ** right
    if operation == "left":
        return left * divisor % width
    if operation == "right":
        return left // divisor
    signed = left - width if left >= width//2 else left
    return (signed // divisor) % width


def run(program):
    payer = name("cv16 fictional shift payer")
    genesis = {payer: Account(20*SOL), ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    programs, cases = {}, []
    for operation, immediate, register in FORMS:
        for form, opcode in (("immediate", immediate), ("register", register)):
            pid = name(f"cv16 scalar {operation} {form}")
            parts = [(0x79, 2, 1, DATA_AT, 0)]
            if form == "register":
                parts += [(0x79, 3, 1, DATA_AT+8, 0)]
                parts += [(opcode, 2, 3, 0, 0)]
            else:
                parts += [(opcode, 2, 0, 0, 15)]
            parts += [(0x7B, 1, 2, DATA_AT, 0), (0xB7, 0, 0, 0, 0), (0x95, 0, 0, 0, 0)]
            elf = assemble(parts)
            programs[pid] = elf
            for left in VALUES:
                right = 15
                key = name(f"cv16 scalar {operation} {form} {left}")
                account = Account(SOL, struct.pack("<QQ", left, right), pid)
                genesis[key] = account
                regions = sbpf.program_input([(key, account, False, True)], b"", pid)
                result, units = sbpf.run(elf, regions)
                expected = struct.pack("<QQ", oracle(operation, left, right), right)
                data = next(bytes(raw) for _, raw, owner in regions if owner == key)
                if result != 0 or data != expected:
                    raise AssertionError("candidate scalar result differs")
                tx = Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))
                cases.append((key, tx, expected, units))
    wire = Chain(genesis, m4.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
    blocks = [[]] + [[(key, tx, ledger.blockhash(n-1))]
                     for n, (key, tx, _, _) in enumerate(cases, 1)]
    request = m4.request(genesis, programs, blocks, wire)
    candidate = Bank(genesis, m4.CONFIG, programs)
    expected_accounts = []
    outcomes = []
    for key, tx, expected, _ in cases:
        outcome = candidate.execute(tx)
        if outcome.status != "processed" or candidate.get(key).data != expected:
            raise AssertionError("candidate ordinary bank state differs")
        outcomes.append(describe(outcome))
        expected_accounts.append({k: candidate.get(k) for k in (key, payer)})
    rows = m4.agave(program, request)
    if len(rows) != len(cases)+2:
        raise AssertionError("reference row count differs")
    for (key, _, expected, units), row, actual, accounts in zip(cases, rows[1:-1], outcomes, expected_accounts, strict=True):
        if row["results"] != [[None, m4.CONFIG.lamports_per_signature, units]]:
            raise AssertionError("ordinary reference status, fee or units differ")
        if m4.outcome(row["results"][0]) != actual:
            raise AssertionError("ordinary bank outcome differs")
        for account_key, account in accounts.items():
            if m4.account(row["accounts"][account_key]) != account:
                raise AssertionError("ordinary represented account differs")
    return {"schema": "crust/cv16/ordinary-shift-bank-reference/v1",
            "reference": "Agave 4.5.2", "ordinary_execution_comparisons": len(cases),
            "shift_forms": 6, "ordinary_represented_account_comparisons": 2*len(cases),
            "status_fee_units_and_data_matched": True,
            "reference_signature_enforcement": False,
            "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(run(p.parse_args().agave), sort_keys=True, indent=2))
