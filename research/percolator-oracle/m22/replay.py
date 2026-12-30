"""Runs the compiled gate on LiteSVM and compares every answer with ``reference.expected``.

Accounts are seeded by the test, so this shows how the gate treats bytes and says nothing about who wrote them.
"""
import base64
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import re
import sys

import solders
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_gate import compile_gate                                                       # noqa: E402
from reference import ADDRESS, Call, RECEIVER, cases, decode, expected, random_calls         # noqa: E402

ROOT = Path(__file__).resolve().parent
PROGRAM, PAYER, RECORD = (Pubkey(bytes([n]) * 32) for n in (31, 33, 35))
RANDOM = 4000


def run(vm, call):
    """((error code or 0, return data or None), compute units). Checks that no account changed."""
    source = Pubkey.from_string(call.key)
    clock = vm.get_clock()
    clock.unix_timestamp = call.now
    vm.set_clock(clock)
    vm.set_account(source, Account(10**9, call.data, Pubkey.from_string(call.owner), call.executable))
    vm.set_account(RECORD, Account(10**9, call.record_bytes(), PROGRAM if call.record_owned else PAYER))
    metas = {"source": AccountMeta(source, False, call.writable), "record": AccountMeta(RECORD, False, call.record_writable)}
    before = vm.get_account(source), vm.get_account(RECORD)
    ix = Instruction(PROGRAM, call.instruction, [metas[name] for name in call.accounts.split(", ") if name])
    result = vm.send_transaction(Transaction.new_unsigned(Message.new_with_blockhash([ix], PAYER, vm.latest_blockhash())))
    vm.expire_blockhash()
    assert (vm.get_account(source), vm.get_account(RECORD)) == before, "an account changed"
    if isinstance(result, FailedTransactionMetadata):
        found = re.search(r"Custom\((\d+)\)", str(result.err()))
        assert found, str(result.err())
        return (int(found[1]), None), result.meta().compute_units_consumed()
    answer = result.return_data()
    assert answer.program_id == PROGRAM
    return (0, bytes(answer.data)), result.compute_units_consumed()


def machine(elf):
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(PROGRAM, elf)
    vm.set_account(PAYER, Account(10**12, b"", Pubkey.default()))
    return vm


def captured():
    """The historical account from M18, unchanged, at the time of its block and at each age near the limit."""
    held = json.loads((ROOT.parent / "m18" / "core-account.json").read_text())["result"]["value"]
    data = base64.b64decode(held["data"][0], validate=True)
    published = decode(data)["publish_time"]
    for age in (-1, 0, json.loads((ROOT.parent / "m18" / "core-block-time.json").read_text())["result"] - published, 30, 31):
        yield f"M18 account at age {age}", Call(data=data, now=published + age, last=published - 1, owner=held["owner"])


def main():
    elf = compile_gate()
    assert elf == compile_gate()
    vm, rows, counts, units = machine(elf), [], Counter(), []
    for title, call in (*cases(), *captured()):
        if call.executable:                       # LiteSVM holds an executable account only if it is a program; prove.py covers the flag
            rows.append({"case": title, "code": None, "not_run": "LiteSVM refuses to hold such an account"})
            continue
        want, (got, used) = expected(call), run(vm, call)
        assert got == want, (title, got, want)
        rows.append({"case": title, "code": got[0], "return_data": got[1] and got[1].hex(), "compute_units": used})
    for call in random_calls(random.Random("crust percolator m22"), RANDOM):
        want, (got, used) = expected(call), run(vm, call)
        assert got == want, (call, got, want)
        counts[str(got[0])] += 1
        units.append(used)
    print(json.dumps({
        "schema": "crust/percolator-m22-replay/v1", "elf_bytes": len(elf), "elf_sha256": hashlib.sha256(elf).hexdigest(),
        "source_sha256": hashlib.sha256((ROOT / "receiver_policy.crust").read_bytes()).hexdigest(), "runtime": "solders " + solders.__version__,
        "cases": rows, "random_calls": RANDOM, "random_answers": dict(sorted(counts.items())), "random_most_compute_units": max(units), "differences": 0,
        "accounts_changed": 0, "accounts_seeded_by_the_test": True, "clock_failure_reached": False, "provider_authenticated": False,
        "market_integration": False, "settlement_eligible": False}, indent=2))


if __name__ == "__main__":
    main()
